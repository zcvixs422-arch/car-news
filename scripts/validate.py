#!/usr/bin/env python3
"""site/news.json と content/hmi/ の検査。Python標準ライブラリだけで動く。

使い方:
    python scripts/validate.py                 # 検査
    python scripts/validate.py --check-links   # 検査とリンク確認(リンク切れは警告のみ)

終了コード: 0 = 合格、1 = 不合格
"""
import argparse
import json
import re
import sys
import unicodedata
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "site" / "news.json"
DEFAULT_WEEKLY = DEFAULT_PATH.parent.parent / "content" / "hmi"
JST = timezone(timedelta(hours=9))

REGIONS = ("日本", "中国", "韓国", "東南アジア", "インド", "北米", "欧州",
           "中南米", "中東・アフリカほか", "オセアニア")
TOPICS = ("販売", "経営・再編", "自動運転・AI", "EV・電池", "新車・技術",
          "政策・規制", "生産・部品")
HMI_TYPES = ("音声・AI", "表示・HUD", "操作系", "ソフト基盤", "市場・調査")
UNCONFIRMED = "未確定の報道"

STAGES = ("提供中", "搭載予定", "展示・実演", "コンセプト", "規格・評価", "調査・市場")

REQUIRED = ("d", "r", "t", "h", "s", "u", "n")
OPTIONAL = ("k", "x", "f", "p", "pa", "pc")
MIN_ITEMS, MAX_ITEMS = 20, 80
MAX_HEADLINE, MAX_SUMMARY = 60, 140
MAX_AGE, MAX_AGE_HMI = 14, 60
MAX_CAPTION, MAX_CREDIT = 40, 80

TAG = re.compile(r"<\s*[/!?]?\s*[A-Za-z]|<!--")
# 写真はWikimedia Commonsの幅960pxの画像だけ。営利利用や加工を禁じるもの(NC、ND)は使わない
PHOTO = re.compile(r"https://(?:thumb|upload)\.wikimedia\.org/wikipedia/commons/thumb/"
                   r"[0-9a-f]/[0-9a-f]{2}/[^/\s?#\"<>]+/960px-[^/\s?#\"<>]+")
CREDIT = re.compile(r"[^／]*[^／\s]／(?:CC0|パブリックドメイン|CC BY(?:-SA)? [1-4]\.[0-9](?: [a-z]{2})?)")
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
UPDATED = re.compile(r"([0-9]{4})年([0-9]{1,2})月([0-9]{1,2})日")


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def parse_date(value):
    """YYYY-MM-DD の実在する日付なら date、それ以外は None。"""
    if not isinstance(value, str) or not ISO_DATE.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def parse_updated(value):
    """「2026年12月25日 12時半ごろ」の日付部分を読む。"""
    match = UPDATED.match(value) if isinstance(value, str) else None
    if not match:
        return None
    try:
        return date(*map(int, match.groups()))
    except ValueError:
        return None


def is_https(value):
    if not isinstance(value, str) or not value.startswith("https://"):
        return False
    if re.search(r"\s", value):
        return False
    try:
        return bool(urlsplit(value).hostname)
    except ValueError:
        return False


def headline_key(value):
    """全角・半角や空白だけが違う見出しも、同じ見出しとして扱う。"""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value)).casefold()


def find_tags(value, where="全体"):
    """入れ子のデータも含め、HTMLタグのある場所を返す。"""
    if isinstance(value, str):
        return [where] if TAG.search(value) else []
    if isinstance(value, dict):
        return [w for k, v in value.items() for w in find_tags(v, f"{where}.{k}")]
    if isinstance(value, list):
        return [w for i, v in enumerate(value, 1) for w in find_tags(v, f"{where}[{i}]")]
    return []


def check_article(item, where, today, collected):
    if not isinstance(item, dict):
        return [f"{where}: 記事の形式が正しくありません"]
    errors = []
    for key in REQUIRED:
        if not is_text(item.get(key)):
            errors.append(f"{where}: 必須項目 {key} が空か、文字ではありません")
    for key in item:
        if key not in REQUIRED + OPTIONAL:
            errors.append(f"{where}: 知らない項目 {key} があります")

    if is_text(item.get("r")) and item["r"] not in REGIONS:
        errors.append(f"{where}: 地域 r「{item['r']}」は一覧にありません")
    if is_text(item.get("t")) and item["t"] not in TOPICS:
        errors.append(f"{where}: 話題 t「{item['t']}」は一覧にありません")
    if "x" in item and item["x"] not in HMI_TYPES:
        errors.append(f"{where}: HMI分類 x「{item['x']}」は一覧にありません")
    if "f" in item and item["f"] != UNCONFIRMED:
        errors.append(f"{where}: f は「{UNCONFIRMED}」だけが使えます")

    if is_text(item.get("d")):
        day = parse_date(item["d"])
        if day is None:
            errors.append(f"{where}: 日付 d「{item['d']}」がYYYY-MM-DD形式の正しい日付ではありません")
        elif day > today:
            errors.append(f"{where}: 日付 d「{item['d']}」が未来です")
        elif collected and day > collected:
            errors.append(f"{where}: 日付 d「{item['d']}」が収集日 updated より後です")
        elif collected:
            limit = MAX_AGE_HMI if "x" in item else MAX_AGE
            age = (collected - day).days
            if age > limit:
                errors.append(f"{where}: 掲載期間の{limit}日を過ぎています(収集日の{age}日前)")

    if is_text(item.get("u")) and not is_https(item["u"]):
        errors.append(f"{where}: URL u が https:// で始まる正しいURLではありません")
    if is_text(item.get("h")) and len(item["h"]) > MAX_HEADLINE:
        errors.append(f"{where}: 見出しが{len(item['h'])}字です(上限{MAX_HEADLINE}字)")
    if is_text(item.get("s")) and len(item["s"]) > MAX_SUMMARY:
        errors.append(f"{where}: 要約が{len(item['s'])}字です(上限{MAX_SUMMARY}字)")
    return errors + check_photo(item, where)


def check_photo(item, where):
    """写真は、画像 p、写っているもの pa、撮影者と利用条件 pc の3つをそろえる。"""
    if not any(key in item for key in ("p", "pa", "pc")):
        return []
    if not all(is_text(item.get(key)) for key in ("p", "pa", "pc")):
        return [f"{where}: 写真の p、pa、pc は3つともそろえてください"]
    errors = []
    if not PHOTO.fullmatch(item["p"]):
        errors.append(f"{where}: 写真 p はWikimedia Commonsの960pxの画像のURLにしてください")
    if not CREDIT.fullmatch(item["pc"]):
        errors.append(f"{where}: 写真 pc は「撮影者／CC BY 4.0」の形で、使える利用条件にしてください")
    for key, limit in (("pa", MAX_CAPTION), ("pc", MAX_CREDIT)):
        if len(item[key]) > limit:
            errors.append(f"{where}: 写真 {key} が{len(item[key])}字です(上限{limit}字)")
    return errors


def check_extras(data):
    """bars と dates は、崩れると画面全体が表示されなくなるため形だけ確かめる。"""
    errors = []
    bars, dates = data.get("bars"), data.get("dates")
    if not isinstance(bars, list) or not all(
            isinstance(b, list) and len(b) == 2 and is_text(b[0])
            and isinstance(b[1], (int, float)) and not isinstance(b[1], bool) for b in bars):
        errors.append('bars: ["国名", 数値] の配列にしてください')
    if not isinstance(dates, list) or not all(
            isinstance(x, list) and len(x) == 3 and all(isinstance(v, str) for v in x)
            and is_text(x[0]) and is_text(x[1]) for x in dates):
        errors.append('dates: ["日付", "予定", "補足"] の配列にしてください')
    return errors


def validate(data, today):
    """違反の一覧を返す。空なら合格。

    掲載期間は updated(収集日)を基準に数える。今日を基準にすると、
    マージが遅れただけで公開できなくなるため。
    """
    if not isinstance(data, dict):
        return ["全体: updated、news、bars、dates を持つ形にしてください"]
    errors = []
    collected = parse_updated(data.get("updated"))
    if collected is None:
        errors.append("updated: 「2026年12月25日 7時ごろ」の形で始めてください")
    elif collected > today:
        errors.append("updated: 収集日が未来です")

    news = data.get("news")
    if not isinstance(news, list):
        errors.append("news: 記事の配列がありません")
        news = []
    elif not MIN_ITEMS <= len(news) <= MAX_ITEMS:
        errors.append(f"news: 記事が{len(news)}件です({MIN_ITEMS}〜{MAX_ITEMS}件にしてください)")

    seen = {}
    for number, item in enumerate(news, 1):
        headline = item.get("h") if isinstance(item, dict) else None
        where = f"記事{number}" + (f"「{headline[:20]}」" if is_text(headline) else "")
        errors += check_article(item, where, today, collected)
        if is_text(headline):
            first = seen.setdefault(headline_key(headline), number)
            if first != number:
                errors.append(f"{where}: 記事{first}と見出しが重複しています")

    ranks = [item["k"] for item in news if isinstance(item, dict) and "k" in item]
    if any(type(k) is not int for k in ranks) or sorted(ranks) != [1, 2, 3]:
        errors.append(f"news: トップ記事 k は1、2、3を1件ずつにしてください(現在: {ranks})")

    errors += check_extras(data)
    errors += [f"{where}: HTMLタグは使えません" for where in find_tags(data)]
    return errors


def check_list(items, name, fields, low, high):
    """文字の項目だけを持つ記録の配列を確かめる。fields は {項目: 上限の字数}。"""
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        return [f"{name}: 配列の形が正しくありません"], []
    errors = []
    if not low <= len(items) <= high:
        errors.append(f"{name}: {len(items)}件です({low}〜{high}件にしてください)")
    for number, item in enumerate(items, 1):
        for key, limit in fields.items():
            if not is_text(item.get(key)):
                errors.append(f"{name}{number}: 必須項目 {key} が空か、文字ではありません")
            elif len(item[key]) > limit:
                errors.append(f"{name}{number}: {key} が{len(item[key])}字です(上限{limit}字)")
    return errors, items


def validate_weekly(data, name, today):
    """HMI週間まとめ1号分の違反を返す。name は拡張子を除いたファイル名。"""
    if not isinstance(data, dict):
        return ["形が正しくありません"]
    errors = []
    start, end = parse_date(data.get("from")), parse_date(data.get("to"))
    if not start or not end:
        errors.append("from と to をYYYY-MM-DD形式の正しい日付にしてください")
    else:
        if (end - start).days != 6:
            errors.append("対象期間 from〜to は7日間にしてください")
        if end > today:
            errors.append("to が未来です")
        if data["to"] != name:
            errors.append("ファイル名を to と同じ日付にしてください")
    for key, limit in (("title", MAX_HEADLINE), ("lead", 200)):
        if not is_text(data.get(key)):
            errors.append(f"必須項目 {key} が空か、文字ではありません")
        elif len(data[key]) > limit:
            errors.append(f"{key} が{len(data[key])}字です(上限{limit}字)")

    found, points = check_list(data.get("points"), "points", {"h": 60, "s": 300}, 2, 6)
    errors += found
    found, table = check_list(data.get("table"), "table", {"c": 40, "x": 20, "w": 80, "p": 20}, 3, 15)
    errors += found
    found, sources = check_list(data.get("sources"), "sources", {"h": 60, "n": 40, "d": 10, "u": 500}, 3, 30)
    errors += found

    watch = data.get("watch")
    if not isinstance(watch, list) or not 1 <= len(watch) <= 6 or not all(is_text(w) and len(w) <= 100 for w in watch):
        errors.append("watch: 100字以内の文を1〜6件にしてください")
    for number, row in enumerate(table, 1):
        if is_text(row.get("x")) and row["x"] not in HMI_TYPES:
            errors.append(f"table{number}: HMI分類 x「{row['x']}」は一覧にありません")
        if is_text(row.get("p")) and row["p"] not in STAGES:
            errors.append(f"table{number}: 段階 p「{row['p']}」は一覧にありません")

    used = set()
    for label, rows in (("points", points), ("table", table)):
        for number, row in enumerate(rows, 1):
            refs = row.get("refs")
            if not isinstance(refs, list) or not refs or not all(
                    type(r) is int and 1 <= r <= len(sources) for r in refs):
                errors.append(f"{label}{number}: refs に出典の番号を入れてください")
            else:
                used.update(refs)
    for number, source in enumerate(sources, 1):
        if is_text(source.get("u")) and not is_https(source["u"]):
            errors.append(f"sources{number}: URL u が https:// で始まる正しいURLではありません")
        if is_text(source.get("d")):
            day = parse_date(source["d"])
            if day is None:
                errors.append(f"sources{number}: 日付 d がYYYY-MM-DD形式の正しい日付ではありません")
            elif end and not 0 <= (end - day).days <= MAX_AGE_HMI:
                errors.append(f"sources{number}: 日付 d は to までの{MAX_AGE_HMI}日以内にしてください")
        if number not in used and not errors:
            errors.append(f"sources{number}: どこからも参照されていません")
    errors += [f"{where}: HTMLタグは使えません" for where in find_tags(data)]
    return errors


def load(path):
    """(データ, 違反) を返す。"""
    def reject(value):
        raise ValueError(f"{value} は使えません")
    try:
        text = Path(path).read_text(encoding="utf-8")
        return json.loads(text, parse_constant=reject), []
    except (OSError, ValueError, RecursionError) as error:
        return None, [f"JSONとして読めません: {error}"]


def check_link(url, timeout=10):
    """問題があれば説明を、なければ None を返す。"""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (link check)"})
    try:
        with urllib.request.urlopen(request, timeout=timeout):
            return None
    except urllib.error.HTTPError as error:
        if error.code in (401, 403, 405, 429):
            return f"自動確認を拒否された可能性があります(HTTP {error.code})"
        return f"HTTP {error.code}"
    except Exception as error:  # 確認できない理由が何であっても警告にとどめる
        return f"接続できません({type(error).__name__})"


def link_warnings(items, check=check_link):
    urls = list(dict.fromkeys(item["u"] for item in items))
    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(check, urls))
    return [f"リンク {url}: {problem}" for url, problem in zip(urls, results) if problem]


def one_line(text):
    """データ中の改行などで、ログやGitHubの表示が崩れないようにする。"""
    return "".join(c if c.isprintable() else " " for c in text)


def main(argv=None, today=None):
    parser = argparse.ArgumentParser(description="news.json を検査します")
    parser.add_argument("path", nargs="?", default=DEFAULT_PATH)
    parser.add_argument("--weekly-dir", default=DEFAULT_WEEKLY, help="HMI週間まとめの場所")
    parser.add_argument("--check-links", action="store_true", help="リンク切れを警告する")
    args = parser.parse_args(argv)
    today = today or datetime.now(JST).date()

    data, errors = load(args.path)
    if not errors:
        errors = validate(data, today)
    issues = []
    for path in sorted(Path(args.weekly_dir).glob("*.json")):
        issue, found = load(path)
        if not found:
            found = validate_weekly(issue, path.stem, today)
        errors += [f"HMI週間まとめ {path.name}: {error}" for error in found]
        issues.append(issue)
    if errors:
        print(f"不合格: {len(errors)}件の違反があります")
        for error in errors:
            print("  - " + one_line(error))
        return 1

    if args.check_links:
        latest = issues[-1]["sources"] if issues else []
        for warning in link_warnings(data["news"] + latest):
            print("警告: " + one_line(warning))
    print(f"合格: 記事{len(data['news'])}件、HMI週間まとめ{len(issues)}号")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main())
