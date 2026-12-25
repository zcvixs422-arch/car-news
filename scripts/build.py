#!/usr/bin/env python3
"""公開用のファイルを _site/ に組み立てる。Python標準ライブラリだけで動く。

JavaScriptを動かさないAIや検索サイトにも記事が読めるように、
記事をHTMLに書き込み、HMI週間まとめのページとサイトマップを作る。
"""
import argparse
import json
import re
import shutil
import sys
from html import escape
from pathlib import Path
from string import Template

import validate

ROOT = Path(__file__).resolve().parent.parent
SITE_NAME = "トピックモーター"
BASE_URL = "https://zcvixs422-arch.github.io/car-news/"
WEEKLY_NAME = "HMI週間まとめ"


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def json_ld(data):
    """</script> などで抜け出せない形のJSONにする。"""
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def month_day(iso):
    return iso[5:].replace("-", "/")


def japanese_date(iso, year=True):
    y, m, d = map(int, iso.split("-"))
    return (f"{y}年" if year else "") + f"{m}月{d}日"


def as_of(updated):
    """収集日時から画面用の日付を作る。site/index.html のJavaScriptと同じ書き方にする。"""
    return re.sub(r"^\d+年(\d+月\d+日).*$", r"\1 時点", updated)


def period(issue):
    same_year = issue["from"][:4] == issue["to"][:4]
    return f"{japanese_date(issue['from'])}〜{japanese_date(issue['to'], year=not same_year)}"


# ---- トップページ ----
# 以下のHTMLは site/index.html のJavaScriptが作るものと同じ形にする。
# 片方を変えたら、もう片方も変える。

def photo(n):
    if "p" not in n:
        return ""
    src = n["p"] if "k" in n else n["p"].replace("/960px-", "/500px-")
    page = "https://commons.wikimedia.org/wiki/File:" + n["p"].split("/")[-2]
    return (f'<figure><img src="{escape(src)}" alt="{escape(n["pa"])}" width="960" height="640" loading="lazy" '
            f'onerror="this.closest(\'article\').className=\'\';this.closest(\'figure\').remove()"><figcaption>資料写真：{escape(n["pa"])}（<a href="{escape(page)}" '
            f'target="_blank" rel="noopener">{escape(n["pc"])}</a>）</figcaption></figure>')


def card(n):
    hmi = f"　HMI：{escape(n['x'])}" if n.get("x") else ""
    flag = f' <span class="flag">{escape(n["f"])}</span>' if n.get("f") else ""
    css = ' class="ph"' if "p" in n else ""
    return (f'<article{css}>{photo(n)}<div class="tx"><div class="m"><strong>{escape(n["r"])}</strong>　{escape(n["t"])}　'
            f'<time datetime="{escape(n["d"])}">{month_day(n["d"])}</time>{hmi}{flag}</div>'
            f'<h3><a href="{escape(n["u"])}" target="_blank" rel="noopener">{escape(n["h"])}</a></h3>'
            f'<p>{escape(n["s"])}</p><div class="m">{escape(n["n"])}</div></div></article>')


def region_button(region, news):
    count = sum(n["r"] == region for n in news)
    disabled = "" if count else " disabled"
    return (f'<button type="button" data-r="{region}" aria-pressed="false"{disabled}>'
            f"<span>{region}</span><b>{count}</b></button>")


def bar_row(name, value):
    width = min(abs(value) * 1.8, 60)
    negative = value < 0
    left = 62 - width if negative else 62
    return (f'<div class="row"><span>{escape(name)}</span><div class="tr">'
            f'<i class="{"n" if negative else ""}" style="width:{width}%;left:{left}%"></i></div>'
            f'<b>{"+" if value > 0 else "−"}{abs(value):g}%</b></div>')


def date_row(row):
    day, title, note = map(escape, row)
    return f"<li><b>{day}</b><div>{title}<small>{note}</small></div></li>"


def fill(html, old, new):
    if html.count(old) != 1:
        raise ValueError(f"index.html に {old} が1か所だけ必要です")
    return html.replace(old, new)


def build_index(html, data):
    news = data["news"]
    top = sorted((n for n in news if "k" in n), key=lambda n: n["k"])
    rest = sorted((n for n in news if "k" not in n), key=lambda n: n["d"], reverse=True)
    parts = {
        '<span id="upd"></span>': f'<span id="upd">{escape(as_of(data["updated"]))}</span>',
        '<div id="regions" aria-label="地域で絞り込む"></div>':
            '<div id="regions" aria-label="地域で絞り込む">'
            + "".join(region_button(r, news) for r in validate.REGIONS) + "</div>",
        "</small></span><b></b></button>":
            f"</small></span><b>{sum('x' in n for n in news)}</b></button>",
        'aria-label="主要ニュース"></section>':
            'aria-label="主要ニュース">' + "".join(map(card, top)) + "</section>",
        "ニュースを読み込んでいます</p>": f"{len(rest)}件を新しい順に表示</p>",
        '<div id="list"></div>': '<div id="list">' + "".join(map(card, rest)) + "</div>",
        '<div id="bars"></div>': '<div id="bars">' + "".join(bar_row(*b) for b in data["bars"]) + "</div>",
        '<ul id="dates"></ul>': '<ul id="dates">' + "".join(map(date_row, data["dates"])) + "</ul>",
    }
    for old, new in parts.items():
        html = fill(html, old, new)
    collected = validate.parse_updated(data["updated"]).isoformat()
    ld = json_ld({"@context": "https://schema.org", "@type": "CollectionPage",
                  "name": SITE_NAME, "url": BASE_URL, "inLanguage": "ja",
                  "dateModified": collected})
    return fill(html, "</head>", f'<script type="application/ld+json">{ld}</script>\n</head>')


# ---- HMI週間まとめ ----

def refs(numbers):
    return "、".join(f'<a href="#s{n}">{n}</a>' for n in numbers)


def weekly_body(issue):
    points = "".join(f"<article><h3>{escape(p['h'])}</h3><p>{escape(p['s'])}</p><p class=\"m\">出典：{refs(p['refs'])}</p></article>"
                     for p in issue["points"])
    rows = "".join(f"<tr><th scope=\"row\">{escape(t['c'])}</th><td>{escape(t['x'])}</td><td>{escape(t['w'])}</td>"
                   f"<td>{escape(t['p'])}</td><td>{refs(t['refs'])}</td></tr>" for t in issue["table"])
    watch = "".join(f"<li>{escape(w)}</li>" for w in issue["watch"])
    sources = "".join(
        f'<li id="s{i}"><a href="{escape(s["u"])}" target="_blank" rel="noopener">{escape(s["h"])}</a>'
        f'<div class="m">{escape(s["n"])}　<time datetime="{s["d"]}">{japanese_date(s["d"])}</time></div></li>'
        for i, s in enumerate(issue["sources"], 1))
    return (f'<p class="lead">{escape(issue["lead"])}</p>'
            f"<section><h2>今週のポイント</h2>{points}</section>"
            '<div class="ad" id="ad-weekly" hidden></div>'
            '<section><h2>各社の動きを比べる</h2><div class="scroll"><table><thead><tr><th scope="col">企業</th>'
            '<th scope="col">分類</th><th scope="col">内容</th><th scope="col">段階</th><th scope="col">出典</th></tr></thead>'
            f"<tbody>{rows}</tbody></table></div></section>"
            f"<section><h2>これから確かめたいこと</h2><ul>{watch}</ul></section>"
            f"<section><h2>出典</h2><ol>{sources}</ol></section>"
            '<section><p><a href="./">過去のHMI週間まとめ</a></p></section>')


def build_weekly_pages(template, base_css, issues):
    """{ファイル名: HTML} を返す。issues は新しい順。"""
    pages = {}
    for issue in issues:
        url = f"{BASE_URL}hmi/{issue['to']}.html"
        title = f"{issue['title']}｜{WEEKLY_NAME} {japanese_date(issue['to'])}"
        pages[f"{issue['to']}.html"] = template.substitute(
            title=escape(title), description=escape(issue["lead"]), canonical=url, og_type="article",
            base_css=base_css, home="../", heading=escape(issue["title"]),
            subheading=f'<p>{WEEKLY_NAME}　<time datetime="{issue["to"]}">{period(issue)}</time></p>',
            body=weekly_body(issue),
            jsonld=json_ld({"@context": "https://schema.org", "@type": "Article",
                            "headline": issue["title"], "description": issue["lead"],
                            "datePublished": issue["to"], "inLanguage": "ja", "mainEntityOfPage": url,
                            "author": {"@type": "Organization", "name": SITE_NAME, "url": BASE_URL},
                            "citation": [s["u"] for s in issue["sources"]]}))
    description = ("車載画面、HUD、音声操作、物理スイッチ、車載OSなど、車のHMIに関する各社の動きを"
                   "1週間ごとに比べて整理した記録。")
    url = f"{BASE_URL}hmi/"
    items = "".join(f'<article><div class="m">{period(i)}</div><h3><a href="{i["to"]}.html">{escape(i["title"])}</a></h3>'
                    f"<p>{escape(i['lead'])}</p></article>" for i in issues)
    pages["index.html"] = template.substitute(
        title=f"{WEEKLY_NAME}｜{SITE_NAME}", description=description, canonical=url, og_type="website",
        base_css=base_css, home="../", heading=WEEKLY_NAME, subheading=f"<p>{description}</p>",
        body=items,
        jsonld=json_ld({"@context": "https://schema.org", "@type": "CollectionPage",
                        "name": WEEKLY_NAME, "url": url, "inLanguage": "ja"}))
    return pages


def sitemap(collected, issues):
    entries = [(BASE_URL, collected)]
    if issues:
        entries.append((f"{BASE_URL}hmi/", issues[0]["to"]))
    entries += [(f"{BASE_URL}hmi/{i['to']}.html", i["to"]) for i in issues]
    rows = "".join(f"<url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in entries)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{rows}</urlset>\n')


def build(out, root=ROOT):
    root, out = Path(root), Path(out)
    data = read_json(root / "site" / "news.json")
    issues = [read_json(p) for p in sorted((root / "content" / "hmi").glob("*.json"), reverse=True)]
    source = (root / "site" / "index.html").read_text(encoding="utf-8")
    template = Template((root / "templates" / "page.html").read_text(encoding="utf-8"))
    base_css = re.search(r"<style>(.*?)</style>", source, re.S).group(1)

    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(root / "site", out)
    (out / "index.html").write_text(build_index(source, data), encoding="utf-8", newline="\n")
    (out / "hmi").mkdir()
    for name, html in build_weekly_pages(template, base_css, issues).items():
        (out / "hmi" / name).write_text(html, encoding="utf-8", newline="\n")
    collected = validate.parse_updated(data["updated"]).isoformat()
    (out / "sitemap.xml").write_text(sitemap(collected, issues), encoding="utf-8", newline="\n")
    return len(data["news"]), len(issues)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    argparse.ArgumentParser(description="公開用のファイルを _site/ に作ります").parse_args()
    news_count, issue_count = build(ROOT / "_site")
    print(f"_site/ を作りました: 記事{news_count}件、{WEEKLY_NAME}{issue_count}号")
