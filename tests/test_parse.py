"""parse 的測試不讀 PDF，直接餵假的行，跑得快、也不用先準備 PDF。"""

from eng_spec.ingest.parse import (
    SUB_LEVEL,
    Chunk,
    is_next,
    split_chapters,
    split_sections,
    split_subsections,
)

# 一篇裡有兩章，每章都從 1. 重新編號
LINES = [
    "第六篇",
    "混凝土工程",
    "03052-1",
    "第03052 章",
    "卜特蘭水泥",
    "1.",
    "通則",
    "1.1",
    "本章概要",
    "說明卜特蘭水泥及水硬性混合水泥之材料、運送、儲存及檢驗等相關規定。",
    "2.",
    "產品",
    "第03053 章",
    "水泥混凝土之一般要求",
    "1.",
    "通則",
]


def test_is_next():
    assert is_next("3", "3.1")  # 第一層 → 第一個子節
    assert is_next("2.1.3", "2.1.3.1")  # 往下一層
    assert is_next("2.1.3", "2.1.4")  # 同層下一個
    assert is_next("2.1.3", "2.2")  # 回上一層的下一個
    assert is_next("1.19", "1.20")  # 大數字也要過
    assert not is_next("2.1.3", "2.36")  # 篩號
    assert not is_next("2.1", "1.5")  # 開頭不同
    assert not is_next("2.1.3", "2.1.3")  # 重複
    assert not is_next("2.1.3", "2.1.5")  # 跳號


def make_top(text):
    """建立一個假的第一層 chunk，方便測試。"""
    return Chunk(
        part="混凝土工程",
        chapter="03053",
        chapter_title="水泥混凝土之一般要求",
        section="3",
        parent="",
        title="施工",
        text=text,
    )


def test_split_subsections():
    top = make_top("3.1\n準備工作\n說明文字\n3.1.1\n混凝土拌和設備\n設備要求\n3.1.2   第一次鋸縫\n24 小時內")
    subs = split_subsections(top)

    assert [s.section for s in subs] == ["3", "3.1", "3.1.1", "3.1.2"]
    assert [s.parent for s in subs] == ["", "3", "3.1", "3.1"]
    assert [s.title for s in subs] == ["施工", "準備工作", "混凝土拌和設備", "第一次鋸縫"]
    assert subs[1].text == "說明文字"
    assert subs[3].text == "24 小時內"
    assert all(s.chapter == "03053" for s in subs)

def test_split_subsections_ignores_decimals():
    top = make_top("3.1\n準備工作\n2.36 （No.8）\n100\n3.2\n施工方法")
    subs = split_subsections(top)

    assert [s.section for s in subs] == ["3", "3.1", "3.2"]
    assert "2.36 （No.8）" in subs[1].text

def test_sub_level_own_line():
    m = SUB_LEVEL.match("3.2.4")
    assert m.group(1) == "3.2.4"
    assert m.group(2) is None


def test_sub_level_inline_title():
    m = SUB_LEVEL.match("3.7.1   第一次鋸縫")
    assert m.group(1) == "3.7.1"
    assert m.group(2) == "第一次鋸縫"


def test_sub_level_rejects_top_level():
    assert SUB_LEVEL.match("3") is None
    assert SUB_LEVEL.match("3.") is None


def test_split_chapters():
    chapters = split_chapters(LINES)

    assert list(chapters) == ["03052", "03053"]
    assert "第六篇" not in chapters["03052"]  # 篇名在第一章之前，要丟掉


def test_split_top_level():
    chunks = split_sections("混凝土工程", "03052", split_chapters(LINES)["03052"])

    assert [c.section for c in chunks] == ["1", "2"]
    assert [c.title for c in chunks] == ["通則", "產品"]
    assert "卜特蘭水泥" in chunks[0].text
    assert all(c.chapter == "03052" for c in chunks)


def test_lines_before_first_section_are_dropped():
    chunks = split_sections("混凝土工程", "03052", split_chapters(LINES)["03052"])
    assert chunks[0].text.splitlines()[0] == "1.1"  # 章名「卜特蘭水泥」不能混進條文


def test_chapter_code_with_letter():
    lines = [
        "第02475 章",
        "沉箱",
        "1.",
        "通則",
        "第0247A章",
        "井式基礎",
        "1.",
        "通則",
    ]
    chapters = split_chapters(lines)
    assert list(chapters) == ["02475", "0247A"]


def test_top_level_without_dot():
    lines = ["1.", "通則", "2.", "產品", "3", "施工", "4.", "計量與計價"]
    chunks = split_sections("混凝土工程", "03150", lines)
    assert [c.section for c in chunks] == ["1", "2", "3", "4"]


def test_bare_number_in_table_is_not_a_section():
    lines = ["1.", "通則", "100", "100", "2.", "產品"]
    chunks = split_sections("混凝土工程", "03150", lines)
    assert [c.section for c in chunks] == ["1", "2"]


def test_chunk_has_part_and_chapter_title():
    chunks = split_sections("混凝土工程", "03052", split_chapters(LINES)["03052"])

    assert chunks[0].part == "混凝土工程"
    assert chunks[0].chapter_title == "卜特蘭水泥"
