import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import validate as v  # noqa: E402

TODAY = date(2027, 1, 5)  # 年をまたぐ日付も確かめられる日


def days_ago(days):
    return (TODAY - timedelta(days=days)).isoformat()


def sample(count=20):
    news = [{"d": days_ago(1), "r": v.REGIONS[i % len(v.REGIONS)],
             "t": v.TOPICS[i % len(v.TOPICS)], "h": f"見出し{i}", "s": "要約です。",
             "u": f"https://example.com/{i}", "n": "媒体"} for i in range(count)]
    for rank in (1, 2, 3):
        news[rank - 1]["k"] = rank
    return {"updated": "2027年1月5日 7時ごろ", "news": news,
            "bars": [["タイ", 17], ["ベトナム", -3.2]],
            "dates": [["1月6日", "CES", ""]]}


class Base(unittest.TestCase):
    def setUp(self):
        self.data = sample()
        self.item = self.data["news"][5]

    def ok(self):
        self.assertEqual(v.validate(self.data, TODAY), [])

    def ng(self, text):
        """想定した違反だけが出ることを確かめる。"""
        errors = v.validate(self.data, TODAY)
        self.assertTrue(errors, "不合格になるはずが合格した")
        for error in errors:
            self.assertIn(text, error)


class Valid(Base):
    def test_sample(self):
        self.ok()

    def test_all_listed_values(self):
        self.data = sample(80)
        for i, x in enumerate(v.HMI_TYPES):
            self.data["news"][10 + i]["x"] = x
        self.item = self.data["news"][5]
        self.item["f"] = "未確定の報道"
        self.ok()

    def test_plain_less_than_sign_is_not_a_tag(self):
        self.item["s"] = "燃費は5 < 6で、3<4でもある。"
        self.ok()


class Fields(Base):
    def test_required(self):
        for key in v.REQUIRED:
            for value in (None, "", "  ", 5):
                with self.subTest(key=key, value=value):
                    self.data = sample()
                    self.data["news"][5][key] = value
                    self.ng(f"必須項目 {key} ")
            with self.subTest(key=key, missing=True):
                self.data = sample()
                del self.data["news"][5][key]
                self.ng(f"必須項目 {key} ")

    def test_unlisted_values(self):
        for key, text in (("r", "地域"), ("t", "話題"), ("x", "HMI分類")):
            with self.subTest(key=key):
                self.data = sample()
                self.data["news"][5][key] = "その他"
                self.ng(text)

    def test_empty_or_wrong_type_x(self):
        for value in ("", None, ["操作系"]):
            with self.subTest(value=value):
                self.item["x"] = value
                self.ng("HMI分類")

    def test_wrong_f(self):
        self.item["f"] = "噂"
        self.ng("未確定の報道")

    def test_unknown_key(self):
        self.item["X"] = "操作系"
        self.ng("知らない項目")

    def test_article_is_not_object(self):
        self.data["news"][5] = "記事"
        self.ng("記事の形式")


class Dates(Base):
    def test_malformed_or_impossible(self):
        for value in ("12/25", "2026-2-3", "20261225", "2026-02-30", "2026-12-25T00:00", "２０２６-12-25"):
            with self.subTest(value=value):
                self.item["d"] = value
                self.ng("正しい日付ではありません")

    def test_future(self):
        self.item["d"] = days_ago(-1)
        self.ng("未来")

    def test_today_is_allowed(self):
        self.item["d"] = days_ago(0)
        self.ok()

    def test_normal_period(self):
        self.item["d"] = days_ago(14)
        self.ok()
        self.item["d"] = days_ago(15)
        self.ng("掲載期間の14日")

    def test_hmi_period(self):
        self.item.update(x="操作系", d=days_ago(60))
        self.ok()
        self.item["d"] = days_ago(61)
        self.ng("掲載期間の60日")

    def test_late_merge_still_passes(self):
        self.item["d"] = days_ago(14)
        self.assertEqual(v.validate(self.data, TODAY + timedelta(days=30)), [])

    def test_after_collected_day(self):
        self.data["updated"] = "2027年1月4日 7時ごろ"
        self.item["d"] = days_ago(0)
        self.ng("収集日 updated より後")

    def test_bad_updated(self):
        for value in (None, "", "今朝", "2027年2月30日"):
            with self.subTest(value=value):
                self.data["updated"] = value
                self.ng("updated")

    def test_future_updated(self):
        self.data["updated"] = "2027年1月6日 7時ごろ"
        self.ng("収集日が未来")


class UrlsAndHeadlines(Base):
    def test_bad_url(self):
        for value in ("http://example.com/", "javascript:alert(1)", "https://", "https://a b", "https://["):
            with self.subTest(value=value):
                self.item["u"] = value
                self.ng("URL u")

    def test_duplicate_headline(self):
        for value in ("見出し6", "見出し 6", "見出し６"):
            with self.subTest(value=value):
                self.item["h"] = value
                self.ng("重複")

    def test_headline_length(self):
        self.item["h"] = "あ" * 60
        self.ok()
        self.item["h"] = "あ" * 61
        self.ng("上限60字")

    def test_summary_length(self):
        self.item["s"] = "あ" * 140
        self.ok()
        self.item["s"] = "あ" * 141
        self.ng("上限140字")

    def test_html(self):
        for value in ("<b>太字</b>", "</p>", "<br/>", "<img src=x", "<!-- x -->"):
            with self.subTest(value=value):
                self.item["s"] = value
                self.ng("HTMLタグ")

    def test_html_outside_news(self):
        self.data["dates"][0][2] = "<i>x</i>"
        self.ng("HTMLタグ")


class Whole(Base):
    def test_top_ranks(self):
        for ranks in ((1, 2), (1, 2, 2), (1, 2, 4), (1, 2, 3, 3), ("1", 2, 3), (True, 2, 3), ()):
            with self.subTest(ranks=ranks):
                self.data = sample()
                for item in self.data["news"]:
                    item.pop("k", None)
                for item, rank in zip(self.data["news"], ranks):
                    item["k"] = rank
                self.ng("トップ記事")

    def test_item_count(self):
        for count, good in ((19, False), (20, True), (80, True), (81, False)):
            with self.subTest(count=count):
                self.data = sample(count)
                self.ok() if good else self.ng(f"記事が{count}件")

    def test_top_level(self):
        self.assertTrue(v.validate([], TODAY))
        self.data["news"] = {}
        self.assertTrue(v.validate(self.data, TODAY))

    def test_bars_and_dates(self):
        for key, value in (("bars", None), ("bars", [["タイ", "17"]]), ("bars", [["タイ"]]),
                           ("dates", None), ("dates", [["1月", "予定"]]), ("dates", [["", "予定", ""]])):
            with self.subTest(key=key, value=value):
                self.data = sample()
                self.data[key] = value
                self.ng(key)


class Command(Base):
    def run_main(self, text, *args):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "news.json"
            path.write_text(text, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = v.main([str(path), *args], today=TODAY)
        return code, out.getvalue()

    def test_pass(self):
        code, out = self.run_main(json.dumps(self.data))
        self.assertEqual(code, 0)
        self.assertIn("合格: 記事20件", out)

    def test_broken_json(self):
        for text in ("", "{", '{"a":1,}', '{"a":NaN}'):
            with self.subTest(text=text):
                code, out = self.run_main(text)
                self.assertEqual(code, 1)
                self.assertIn("JSONとして読めません", out)

    def test_missing_file(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(v.main(["does-not-exist.json"], today=TODAY), 1)

    def test_violation(self):
        data = copy.deepcopy(self.data)
        data["news"][5]["r"] = "南極\n::error::x"
        code, out = self.run_main(json.dumps(data))
        self.assertEqual(code, 1)
        self.assertNotIn("\n::", out)

    def test_broken_link_is_only_a_warning(self):
        error = urllib.error.HTTPError("https://example.com/", 404, "x", {}, None)
        for problem in (error, TimeoutError()):
            with self.subTest(problem=problem), \
                    mock.patch.object(v.urllib.request, "urlopen", side_effect=problem):
                code, out = self.run_main(json.dumps(self.data), "--check-links")
                self.assertEqual(code, 0)
                self.assertIn("警告", out)


if __name__ == "__main__":
    unittest.main()
