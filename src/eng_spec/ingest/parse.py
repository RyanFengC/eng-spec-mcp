"""把 data/raw/*.pdf（公路工程施工規範各篇）切成條文 chunk，輸出到 data/chunks/chunks.jsonl。

用法：uv run python -m eng_spec.ingest.parse

一篇 PDF 裡有好幾章，每章都從「1. 通則」重新編號，所以要先切章、再切條：

    第03210 章      ← 章的開頭（章碼）
    鋼筋            ← 章名
    1.              ← 第一層條號
    通則            ← 條文標題
    1.1 ...

目前版本刻意做得很簡單：
- 條文只切第一層（1. 通則 / 2. 產品 / 3. 施工 / 4. 計量與計價）
- 沒有記錄篇名、章名
- 每頁重複的頁首（03053-6）、頁碼（6-9）和 PDF 重複出現的文字片段都沒有清掉
- 表格當一般文字處理
"""

import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass

import pymupdf

from eng_spec.config import CHUNKS_DIR, RAW_DIR

# 章的開頭單獨一行，例如 "第03210 章"（數字和「章」之間的空白不一定有）。
CHAPTER_HEAD = re.compile(r"^第\s*([0-9A-Z]{5})\s*章$")
# 第一層條號單獨一行，例如 "1." 或 "3"（少數章漏了點），下一行是大節標題。
# 標題必須是下列之一，才算大節開頭：用來排除表格裡單獨一行的數字（例如 100）。
# 「材料」見 02743，「計量及計價」見 05821。
TOP_LEVEL = re.compile(r"^(\d+)\.?$")
TOP_LEVEL_TITLES = {"通則", "產品", "材料", "施工", "計量與計價", "計量及計價"}

# 多層條號，例如 "3.2.4"（單獨一行，標題在下一行）或 "3.7.1   第一次鋸縫"（同一行）。
# 注意：表格裡的小數（例如 "1.5 t/m3"）也會符合，要靠前後條號的順序排除。
SUB_LEVEL = re.compile(r"^(\d+(?:\.\d+)+)(?:\s+(.*))?$")


@dataclass
class Chunk:
    part: str  # 篇名，例如 "混凝土工程"
    chapter: str  # 章碼，例如 "03210"
    chapter_title: str  # 章名，例如 "鋼筋"
    section: str  # 條號，例如 "1"
    parent: str  # 父節條號，例如 "3.2"
    title: str  # 條文標題，例如 "通則"
    text: str  # 條文內容


def pdf_to_lines(pdf_path) -> list[str]:
    """把整份 PDF 的文字攤平成一行一行（去掉前後空白與空行）。"""
    with pymupdf.open(pdf_path) as doc:
        lines = []
        for page in doc:
            for line in page.get_text().splitlines():
                line = line.strip()
                if line:
                    lines.append(line)
    return lines


def split_chapters(lines: list[str]) -> dict[str, list[str]]:
    """依「第xxxxx 章」把一篇切成 {章碼: 該章的行}。第一章之前的行（篇名）丟掉。"""
    chapters: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in lines:
        m = CHAPTER_HEAD.match(line)
        if m:
            current = chapters.setdefault(m.group(1), [])
            continue
        if current is not None:
            current.append(line)
    return chapters


def split_sections(part: str, chapter: str, lines: list[str]) -> list[Chunk]:
    """遇到第一層條號就開一個新 chunk，其餘的行都塞進目前的 chunk。

    第一行是章名，記進每個 chunk 的 chapter_title；第一個條號之前的其他行丟掉。
    """
    chunks: list[Chunk] = []
    current: Chunk | None = None
    body: list[str] = []
    chapter_title = lines[0]

    i = 0
    while i < len(lines):
        m = TOP_LEVEL.match(lines[i])
        if m and i + 1 < len(lines) and lines[i + 1] in TOP_LEVEL_TITLES:
            if current:
                current.text = "\n".join(body)
                chunks.append(current)
            current = Chunk(
                chapter=chapter,
                chapter_title=chapter_title,
                part=part,
                section=m.group(1),
                title=lines[i + 1],
                text="",
                parent="",
            )
            body = []
            i += 2  # 跳過條號行和標題行
            continue
        if current:
            body.append(lines[i])
        i += 1

    if current:
        current.text = "\n".join(body)
        chunks.append(current)
    return chunks


def is_next(prev: str, cand: str) -> bool:
    """cand 能不能接在 prev 後面？例如 "2.1.3" 後面可以接 "2.1.3.1"、"2.1.4"、"2.2"。"""
    nums = [int(x) for x in prev.split(".")]  # "2.1.3" → [2, 1, 3]

    allowed = {".".join(str(x) for x in nums + [1])}  # 往下一層："2.1.3.1"

    for k in range(len(nums), 0, -1):  # k = 3, 2, 1
        head = nums[:k]  # [2,1,3]、[2,1]、[2]
        head[-1] = head[-1] + 1  # 最後一個 +1
        allowed.add(".".join(str(x) for x in head))  # 轉回字串放進去

    return cand in allowed


def split_subsections(top: Chunk) -> list[Chunk]:
    """把第一層 chunk 的內文，依多層條號（3.1、3.1.1…）再切成小節。

    第一層自己也保留一筆（內文是第一個小節之前的文字）。
    """
    lines = top.text.splitlines()
    nodes: list[Chunk] = []
    current = top  # 一開始，「目前的節」就是第一層自己
    body: list[str] = []

    i = 0
    while i < len(lines):
        m = SUB_LEVEL.match(lines[i])
        if m and is_next(current.section, m.group(1)):
            # 1. 收掉目前的節
            current.text = "\n".join(body)
            nodes.append(current)

            # 2. 決定新小節的條號、父節、標題
            section = m.group(1)
            parent = section.rsplit(".", 1)[0]  # "3.1.1" → "3.1"
            if m.group(2):  # 條號和標題在同一行
                title = m.group(2)
                i += 1
            else:  # 條號單獨一行，標題在下一行
                title = lines[i + 1]
                i += 2

            # 3. 開一個新的小節
            current = Chunk(
                part=top.part,
                chapter=top.chapter,
                chapter_title=top.chapter_title,
                section=section,
                parent=parent,
                title=title,
                text="",
            )
            body = []
            continue
        body.append(lines[i])
        i += 1

    # 4. 收掉最後一個節
    current.text = "\n".join(body)
    nodes.append(current)

    return nodes


def main() -> None:
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    out = CHUNKS_DIR / "chunks.jsonl"
    total = 0
    sections: dict[str, list[str]] = defaultdict(list)  # {章碼: [節號, ...]}
    with out.open("w", encoding="utf-8") as f:
        for pdf in sorted(RAW_DIR.glob("*.pdf")):
            part = pdf.stem.split("_", 1)[1]  # "06_混凝土工程" → "混凝土工程"
            chapters = split_chapters(pdf_to_lines(pdf))
            n = 0
            for code, lines in chapters.items():
                for c in split_sections(part, code, lines):
                    for s in split_subsections(c):
                        f.write(json.dumps(asdict(s), ensure_ascii=False) + "\n")
                        n += 1
                    sections[c.chapter].append(c.section)
            print(f"{pdf.name}: {len(chapters)} 章, {n} chunks")
            total += n
    print(f"共 {total} chunks → {out}")
    bad = {code: secs for code, secs in sections.items() if secs != ["1", "2", "3", "4"]}
    if bad:
        for code, secs in bad.items():
            print(f"[警告] {code} 的大節是 {secs}，應該是 1–4")
    else:
        print(f"自我檢查：{len(sections)} 章都有 1–4 節")


if __name__ == "__main__":
    main()
