# -*- coding: utf-8 -*-
"""纯函数单测（audit P3-1）：锁定清洗/归站/标题函数的边界行为。

用标准库 unittest（pytest 在当前环境无网络不可装），运行：
    python -m unittest discover -s repos/core/tests -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import sitekit as K  # noqa: E402
import build_v32 as B  # noqa: E402


class TestYearCentury(unittest.TestCase):
    """year_of / century_of 边界锁定（audit P1-1 双实现收敛后的单一来源）。"""

    def test_year_int(self):
        self.assertEqual(K.year_of({"year": 1850}), 1850)

    def test_year_str_digit(self):
        self.assertEqual(K.year_of({"year": " 1850 "}), 1850)

    def test_year_from_date_label(self):
        # \b 词边界：「约1850」的 1 前无边界（约非\w），实际匹配 1860
        self.assertEqual(K.year_of({"date_label": "约1850–1860"}), 1860)
        self.assertEqual(K.year_of({"date_label": "1860–1870"}), 1860)
        self.assertEqual(K.year_of({"date_label": "约1406–1469"}), 1469)

    def test_year_none(self):
        self.assertIsNone(K.year_of({"date_label": "无年代"}))

    def test_century_boundaries(self):
        cases = [
            (1799, "pre19century"), (1800, "19century"),
            (1899, "19century"), (1900, "20century"),
            (1999, "20century"), (2000, "21century"),
            (2026, "21century"),
        ]
        for y, want in cases:
            self.assertEqual(K.century_of({"year": y}), want, "year=%d" % y)

    def test_century_none_falls_to_20century(self):
        self.assertEqual(K.century_of({}), "20century")

    def test_build_v32_delegates_to_sitekit(self):
        # build_v32.year_of/century_of 必须与 sitekit 单一来源一致
        self.assertEqual(B.year_of({"year": 1850}), K.year_of({"year": 1850}))
        self.assertEqual(B.century_of({"year": 1850}), K.century_of({"year": 1850}))


class TestCleanCreator(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(B.clean_creator(""), "")
        self.assertEqual(B.clean_creator(None), "")

    def test_unknown_returns_constant(self):
        self.assertEqual(B.clean_creator("unknown artist"), B.CREATOR_UNKNOWN)
        self.assertEqual(B.clean_creator("Anonymous"), B.CREATOR_UNKNOWN)

    def test_strip_by_prefix(self):
        self.assertNotIn("by ", B.clean_creator("by Monet").lower()[:3])

    def test_split_at_photographer(self):
        out = B.clean_creator("John Smith Photographer Paris")
        self.assertEqual(out, "John Smith")

    def test_split_at_semicolon(self):
        self.assertEqual(B.clean_creator("Monet; oil on canvas"), "Monet")

    def test_paren_removed(self):
        out = B.clean_creator("Van Gogh (Dutch)")
        self.assertNotIn("(Dutch)", out)


class TestCleanTitle(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(B.clean_title("  Hello   World  "), "Hello World")

    def test_first_line_only(self):
        self.assertEqual(B.clean_title("Title\nSecond line"), "Title")

    def test_mw_parser_output_stripped(self):
        self.assertEqual(B.clean_title("X.mw-parser-output junk"), "X")

    def test_triple_star_to_dot(self):
        self.assertEqual(B.clean_title("a***b"), "a·b")

    def test_limit_truncates_with_ellipsis(self):
        out = B.clean_title("x" * 200, limit=50)
        self.assertLessEqual(len(out), 50)
        self.assertTrue(out.endswith("…"))


class TestSlugify(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(B.slugify("Hello World"), "hello-world")

    def test_html_stripped(self):
        self.assertEqual(B.slugify("<b>Hi</b> There"), "hi-there")

    def test_chinese_kept(self):
        self.assertEqual(B.slugify("浮世绘"), "浮世绘")

    def test_empty_falls_to_section(self):
        self.assertEqual(B.slugify("!!!"), "section")

    def test_limit_60(self):
        self.assertLessEqual(len(B.slugify("x" * 100)), 60)


if __name__ == "__main__":
    unittest.main()
