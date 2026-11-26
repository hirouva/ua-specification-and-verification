# 01: パッケージと OxiDD 0.13.0 の導入

**What to build:** リポジトリ直下で、Python 3.11 以上の仮想環境に `oxidd==0.13.0` と pytest を入れ、その版を import できる状態にする。import できないときは、実行したコマンドとエラーを API メモに残して止める。別の BDD ライブラリや、より新しい OxiDD には進まない。

**Blocked by:** None (can start immediately)

**Status:** resolved

- [ ] パッケージ定義がリポジトリ直下にあり、依存は `oxidd==0.13.0` と pytest である
- [ ] 仮想環境でその版の import に成功するか、失敗時のコマンドとエラーが API メモにそのまま残っている
- [ ] 失敗した場合、作業はそこで止まり、別バージョンや別ライブラリを試していない
- [ ] 式の AST、遷移系、前進到達可能性はまだ存在しない
