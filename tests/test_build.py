import re
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build  # noqa: E402


class Text(HTMLParser):
    """JavaScriptを動かさない読み手に見える文字だけを集める。"""

    def __init__(self, html):
        super().__init__()
        self.skip, self.text, self.links = 0, "", []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("script", "style")
        if tag == "a":
            self.links.append(dict(attrs).get("href"))

    def handle_endtag(self, tag):
        self.skip -= tag in ("script", "style")

    def handle_data(self, data):
        if not self.skip:
            self.text += data


class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.out = Path(cls.folder.name) / "_site"
        build.build(cls.out)
        build.build(cls.out)  # 2回続けて作っても同じ結果になる
        cls.data = build.read_json(build.ROOT / "site" / "news.json")
        cls.issues = [build.read_json(p) for p in (build.ROOT / "content" / "hmi").glob("*.json")]

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def page(self, name):
        return Text((self.out / name).read_text(encoding="utf-8"))

    def test_all_articles_are_readable_without_javascript(self):
        page = self.page("index.html")
        for n in self.data["news"]:
            for key in ("h", "s", "n"):
                self.assertIn(n[key], page.text)
            self.assertIn(n["u"], page.links)
        self.assertNotIn("読み込んでいます", page.text)

    def test_collected_date_is_shown_without_year_and_time(self):
        self.assertEqual(build.as_of("2027年1月5日 7時ごろ"), "1月5日 時点")
        html = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn(f'<span id="upd">{build.as_of(self.data["updated"])}</span>', html)

    def test_weekly_pages(self):
        listing = self.page("hmi/index.html")
        for issue in self.issues:
            page = self.page(f"hmi/{issue['to']}.html")
            self.assertIn(f"{issue['to']}.html", listing.links)
            for point in issue["points"]:
                self.assertIn(point["s"], page.text)
            for source in issue["sources"]:
                self.assertIn(source["u"], page.links)

    def test_sitemap_lists_every_page(self):
        found = re.findall(r"<loc>(.*?)</loc>", (self.out / "sitemap.xml").read_text(encoding="utf-8"))
        pages = {p.relative_to(self.out).as_posix() for p in self.out.rglob("*.html")}
        self.assertEqual({u[len(build.BASE_URL):] for u in found},
                         {re.sub(r"(^|/)index\.html$", r"\1", p) for p in pages})

    def test_text_is_escaped(self):
        html = build.card({"d": "2027-01-01", "r": "日本", "t": "販売", "h": '"A" & <B', "s": "s",
                           "u": "https://example.com/?a=1&b=2", "n": "n"})
        self.assertIn("&quot;A&quot; &amp; &lt;B", html)
        self.assertIn("a=1&amp;b=2", html)
        self.assertNotIn("</script", build.json_ld({"x": "</script>"}))

    def test_photo_has_credit_and_source(self):
        n = {"d": "2027-01-01", "r": "日本", "t": "販売", "h": "h", "s": "s", "u": "https://example.com/", "n": "n"}
        self.assertNotIn("<figure", build.card(n))
        n.update(p="https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/C.jpg/960px-C.jpg", pa="車", pc="A／CC0")
        html = build.card(n)
        self.assertIn("/500px-C.jpg", html)
        self.assertIn("https://commons.wikimedia.org/wiki/File:C.jpg", html)
        self.assertIn("A／CC0", html)
        self.assertIn("/960px-C.jpg", build.card({**n, "k": 1}))

    def test_changed_index_is_detected(self):
        with self.assertRaises(ValueError):
            build.build_index("<html></html>", self.data)


if __name__ == "__main__":
    unittest.main()
