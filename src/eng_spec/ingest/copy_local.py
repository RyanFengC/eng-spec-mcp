"""把本機的「公路工程施工規範（111.12 版）」各篇 PDF 複製到 data/raw/（不進 git）。

用法：uv run python -m eng_spec.ingest.copy_local <PDF 資料夾>

來源資料夾裡的檔名長這樣：「(11) 第六篇  混凝土工程.pdf」
複製後改成好處理的名稱：「06_混凝土工程.pdf」
書名頁、目錄等非條文的檔案（檔名沒有「第…篇」）會略過。
"""

import re
import shutil
import sys
from pathlib import Path

from eng_spec.config import RAW_DIR

CN_NUM = {
    "一": 1,
    "二": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
    "十一": 11,
}

PART_FILE = re.compile(r"第(?P<num>[一二三四五六七八九十]+)篇\s+(?P<name>\S+)\.pdf$")


def copy_parts(src_dir: Path) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for pdf in sorted(src_dir.glob("*.pdf")):
        m = PART_FILE.search(pdf.name)
        if not m:
            print(f"[skip] {pdf.name}")
            continue
        dest = RAW_DIR / f"{CN_NUM[m['num']]:02d}_{m['name']}.pdf"
        shutil.copy2(pdf, dest)
        print(f"[ok]   {pdf.name} → {dest.name}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("用法：python -m eng_spec.ingest.copy_local <PDF 資料夾>")
    copy_parts(Path(sys.argv[1]))
