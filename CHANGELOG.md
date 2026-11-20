## 0.7.0 (2026-11-09)

### Feat

- - 標準入力からの本文更新（`--body -`）に対応

### Refactor

- **core**: Python 3.14への移行およびコードベースのリファクタリング
- - Python 3.14へのバージョンアップと依存関係の整理
- 共通のモデル・定数処理を `models.py` に分離
- データベースの自動スキーマ初期化処理を追加
- スニペット追加・編集・削除のコマンド処理を改善

## 0.6.6 (2026-09-15)

### Fix

- snip_fzf sk vup

## 0.6.5 (2026-05-14)

### Fix

- a body

## 0.6.4 (2026-05-10)

### Feat

- edirot accessor cancel and save
- stdin
- accesser editor

### Fix

- edit デフォルト値での上書きを修正

## 0.6.2 (2026-05-03)

### Feat

- textual

## 0.6.1 (2026-05-02)

### Feat

- tui edit(json)
- list nvim, skk

### Fix

- tui edit tag escape

## 0.6.0 (2026-05-02)

### Feat

- to typer
- add opt a,p,c
- snip-fzf.fish list, get

## 0.5.15 (2026-04-29)

### Feat

- rofiコマンドconfig対応
- config
- project setting
- repomix
- list cheat_sheet
- add rofi_snippets
- copyqからのインポートスクリプトを移動
- argcomplete対応
- fish_cur_markを`snip add`から追加・編集
- fishとfzfの表示対応
- narrow down for fzf and rofi
- fzf, rofi使用時rate増加
- add,editの引数統合、必須引数の指定
- オプション引数に受け付ける値を限定
- argsから必要フィールドを抽出しdbを更新するよう変更
- edit
- opt name to rofi
- output skk abbr dict

### Fix

- remove debug print
- rofiエラー出てた
- fzf用出力エラー対応
- 余計な出力除去
- abbr int to str

### Refactor

- move const
- 引数処理部分を分割
- 一時変数削除

## 0.4.1 (2025-11-15)

### Feat

- change stdout to file write
- direct file output
- add output nvim luasnippet

## 0.3.0 (2025-11-14)

### Feat

- add fish abbr
- add migrate db script
- remove input place from body
- cmd add args trigger and body
- insert_snipを分離
- to constant
- mkdir db save folder
- add rofi snippets
- add return id and trigger
- insert to upsert
- list switch
- add mode
- add db to ignore
- sqlite-utilへの移行
- sqlite-utils使用に変更
- snip_list分離
- version表示
- minimal

### Fix

- fzf argument
- 使用していないtypingを削除
- pin python3.11
- body newline
- list修正
