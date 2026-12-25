# 世界の自動車ニュース

世界10地域の自動車ニュースを、日本語の短い要約で紹介するサイトです。

毎朝の定期タスクが `site/news.json` を更新してPRを作ります。人が確認してmainにマージすると、GitHub Pagesに公開されます。

公開先: https://zcvixs422-arch.github.io/car-news/

## ファイル

| 場所 | 内容 |
|---|---|
| `site/` | 公開するファイル(`index.html` が表示、`news.json` がデータ) |
| `scripts/validate.py` | `news.json` の検査 |
| `tests/` | 検査プログラムのテスト |
| `docs/daily.md` | 毎朝の作業手順と、`news.json` の形式 |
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
5. **自動マージをオフにする**
   Settings → General → Pull Requests の「Allow auto-merge」がオフであることを確かめる。
   同じ場所の「Automatically delete head branches」はオンにすると、マージ後のブランチが残りません。
6. **定期タスクを登録する**
   「`docs/daily.md` の手順に従って更新する」という内容で、毎朝のタスクを登録する。

定期タスクがあなたのアカウントで動く場合、保護を設定していても、検査に合格したPRをマージする権限はあります。マージしないことは `docs/daily.md` で指示しています。

## 毎朝の確認方法

1. Pull requestsタブで「ニュース更新 YYYY-MM-DD」を開く。
2. 検査 `validate` が緑であることを確かめる。
3. 本文の「確認してほしい点」を読む。元記事を開けなかった記事と、未確定の報道は、リンク先も確かめる。
4. Files changedで変更を見る。普段変わるのは `site/news.json` だけです。月の統計を更新した日は、`site/index.html` の見出しと出典も変わります。
5. 問題がなければ「Merge pull request」を押す。数分で公開されます。

直したい点があるときは、マージせずに、Files changedからファイルを編集するか、PRを閉じてください。
マージしなかったPRには、翌朝の分が追加されます。

リンク切れは不合格になりません。検査のログに「警告」として出ます。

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
python3 -m http.server -d site 8000        # http://localhost:8000 で表示
```

Windowsでは `python3` の代わりに `python` を使います。

掲載期間(通常14日、HMI関連60日)は、今日ではなく `news.json` の `updated` の日付から数えます。マージが遅れても公開できるようにするためです。
