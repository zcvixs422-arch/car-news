# トピックモーター

世界10地域の自動車ニュースを、日本語の短い要約で紹介するサイトです。

毎朝の定期タスクが `site/news.json` を更新してPRを作り、検査に合格したら自動でマージします。数分でGitHub Pagesに公開されます。デザインや手順の変更は、これまでどおり人が確認してマージします。

公開先: https://zcvixs422-arch.github.io/car-news/

週に1回、車のHMIの動きを比べる「HMI週間まとめ」も公開します: https://zcvixs422-arch.github.io/car-news/hmi/

## ファイル

| 場所 | 内容 |
|---|---|
| `site/` | トップページ(`index.html` が表示、`news.json` がデータ) |
| `content/hmi/` | HMI週間まとめのデータ。1号につき1ファイル |
| `templates/page.html` | HMI週間まとめのページのひな形 |
| `scripts/build.py` | 公開用のファイルを `_site/` に組み立てる |
| `scripts/validate.py` | データの検査 |
| `tests/` | プログラムのテスト |
| `docs/daily.md` | 毎朝の作業手順と、`news.json` の形式 |
| `docs/weekly.md` | HMI週間まとめの作業手順と、データの形式 |
| `.github/workflows/` | PRの検査と、Pagesへの公開 |

## 初期設定

最初に1回だけ、次の順番で行います。

1. **Pagesを有効にする**
   Settings → Pages → Build and deployment の Source で「GitHub Actions」を選ぶ。
2. **最初のPRをマージする**
   PRの検査 `validate` が緑になっていることを確かめてからマージする。
3. **公開を確認する**
   Actionsタブで「公開」が緑になったら、公開先を開く。赤の場合は、1の設定を確かめてから「Re-run all jobs」を押す。
4. **mainを保護する**
   Settings → Rules → Rulesets → New ruleset → New branch ruleset で、次のように設定して Create を押す。
   - Ruleset Name: `main`
   - Enforcement status: Active
   - Bypass list: 空のまま
   - Target branches: Add target → Include default branch
   - Restrict deletions と Block force pushes: オン
   - Require a pull request before merging: オン。Required approvals は **0**
     (1以上にすると、自分のアカウントで作ったPRを自分で承認できず、マージできなくなります)
   - Require status checks to pass: オン。Add checks で `validate` を追加
5. **マージ後のブランチを自動で消す(任意)**
   Settings → General → Pull Requests の「Automatically delete head branches」はオンにすると、マージ後のブランチが残りません。
6. **定期タスクを登録する**
   「`docs/daily.md` の手順に従って更新する」という内容で、毎朝のタスクを登録する。

定期タスクはあなたのアカウントの権限で動きます。マージしてよいのは毎朝の更新のPRだけだと、`docs/daily.md` の手順11で指示しています。

## 公開された内容の確認方法

毎朝の更新は自動で公開されます。内容を見たいときは、次のようにします。

1. Pull requestsタブ → Closed で「ニュース更新 YYYY-MM-DD」を開く。
2. 本文の「確認してほしい点」を読む。元記事を開けなかった記事と、未確定の報道は、リンク先も確かめる。
3. Files changedで変更を見る。普段変わるのは `site/news.json` だけです。月の統計を更新した日は、`site/index.html` の見出しと出典も変わります。

間違いがあったときは、下の「公開を取り消す方法」で消すか、前の内容に戻します。

検査に合格しなかったときなどは、マージされずにPRがOpenのまま残ります。問題がなければ「Merge pull request」を押すと公開されます。押さなかった分は、翌朝の更新にまとめられます。

自動の検査でわかるのは、形式、日付、件数などです。要約が元記事と合っているかまでは確かめられません。

リンク切れは不合格になりません。検査のログに「警告」として出ます。

## 写真

写真は [Wikimedia Commons](https://commons.wikimedia.org/) の、出典を書けば使えるものだけを使います。元記事の画像は使いません。

- 画像はCommonsから直接表示します。このリポジトリには保存しません。
- 撮影者と利用条件を写真の下に必ず出し、Commonsのページへリンクします。
- 「資料写真」と書き、記事の出来事を写した写真だと誤解されないようにします。
- 写真を外すときは、`site/news.json` のその記事から `p`、`pa`、`pc` の3つを消します。

## 検索サイトに登録する

GoogleやBingの検索に載ることが、AIの回答で紹介される前提になります。最初に1回だけ行います。登録しても、必ず載るとは限りません。

1. [Google Search Console](https://search.google.com/search-console) を開き、「URLプレフィックス」に `https://zcvixs422-arch.github.io/car-news/` を入れる。
2. 所有権の確認で「HTMLタグ」を選び、表示されたタグを `site/index.html` の `<head>` の中に加えるPRを作ってマージする。
3. 公開されたら「確認」を押す。
4. 「サイトマップ」に `sitemap.xml` を入れて送信する。
5. [Bing Webmaster Tools](https://www.bing.com/webmasters) では、「Google Search Consoleからインポート」を選ぶ。

## 広告を入れる

広告の枠を3か所に用意しています。`hidden` を付けてあるので、今は画面に出ません。

| 枠 | 場所 |
|---|---|
| `ad-top` | トップページの、主要な3本と一覧の間(`site/index.html`) |
| `ad-bottom` | トップページの、一覧と販売グラフの間(`site/index.html`) |
| `ad-weekly` | HMI週間まとめの、ポイントと比較表の間(`scripts/build.py`) |

入れるときは、枠の中に広告のコードを貼り、`hidden` を消します。「広告」の文字は自動で付きます。
その前に、次の準備をします。

- 広告サービスの審査を受ける。Google AdSenseは参加無料で、18歳以上、独自性のある内容などの条件がある
- 広告とCookieについて説明する、プライバシーポリシーのページを加える
- 独自ドメインを用意する(おすすめ)。AdSenseの `ads.txt` はドメインの一番上に置くもので、今の `github.io/car-news/` の中には置けない
- GitHub Pagesは、オンラインビジネスのための無料の置き場所としては使えない。広告収入が主な目的になる場合は、ほかの公開先に移す

## 公開を取り消す方法

**直前の更新を取り消す(前の内容に戻す)**

1. Pull requestsタブ → Closed で、取り消したいPRを開く。
2. 下のほうにある「Revert」を押し、取り消し用のPRを作る。
3. 検査が緑になったらマージする。数分で前の内容に戻ります。

**1件だけ消す**

`site/news.json` を開いて編集し、その記事の行を消して、新しいブランチとPRを作ってマージします。配列の最後の行を消したときは、その前の行の末尾のカンマも消します。トップ記事を消したときは、別の記事に同じ `k` を付けます。

**サイト全体をすぐに止める**

Settings → Pages の「…」から「Unpublish site」を選びます。もう一度公開するには、Actionsタブの「公開」で「Run workflow」を押します。

## 手元で確認する

Python 3だけで動きます。追加のインストールは不要です。

```sh
python3 -m unittest discover -s tests      # テスト
python3 scripts/validate.py                # 検査
python3 scripts/validate.py --check-links  # 検査とリンク確認
python3 scripts/build.py                   # 公開用のファイルを _site/ に作る
python3 -m http.server -d _site 8000       # http://localhost:8000 で表示
```

Windowsでは `python3` の代わりに `python` を使います。

公開するときに、`scripts/build.py` が記事をページ本体に書き込みます。JavaScriptを動かさないAIや検索サイトにも、記事が読めるようにするためです。`site/index.html` のJavaScriptにある記事のHTMLの形を変えるときは、`scripts/build.py` も同じ形に直してください。

掲載期間(通常14日、HMI関連60日)は、今日ではなく `news.json` の `updated` の日付から数えます。マージが遅れても公開できるようにするためです。
