# snip

[![license: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE.md)
[![tests](https://github.com/t4k44/snip/actions/workflows/tests.yml/badge.svg)](https://github.com/t4k44/snip/actions/workflows/tests.yml)
[![coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/t4k44/snip/main/badges/coverage.json)](https://github.com/t4k44/snip/blob/main/badges/coverage.json)
[![mutation](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/t4k44/snip/main/badges/mutation.json)](https://github.com/t4k44/snip/blob/main/badges/mutation.json)
[![python: 3.14+](https://img.shields.io/badge/python-3.14%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)

[English](README.md) | 日本語

`snip`は、スニペットを管理するためのコマンドラインツールです。`fzf`、`rofi`、`fish`、`nvim`、`skk`と連携してスニペットの追加、編集、検索、展開を効率的に行えます。

## Features

- **スニペットの追加・編集**: コマンドラインから簡単にスニペットを追加・更新できます。
- **FZF連携**: `sk`（skim）を使ってインタラクティブにスニペットを検索し、選択したスニペットをコマンドラインに挿入します。
  - fish用の連携関数は [scripts/snip_fzf.fish](scripts/snip_fzf.fish) を参照（下記「`snip_fzf` (fish連携)」）。
- **Rofi連携**: `rofi`を使ってスニペットを選択し、クリップボード経由でコピー＆ペーストします。
- **fish abbr連携**: fish shellのabbr（略語）としてスニペットを自動生成します。
- **Neovim (LuaSnip)連携**: NeovimのLuaSnip形式でスニペットを自動生成します。
- **SKK連携**: SKKの辞書形式でスニペットを自動生成します。
- **SQLiteデータベース**: スニペットはSQLiteデータベースで管理されます。

## Installation

```bash
uv tool install git+https://github.com/t4k44/snip.git

# or

git clone git@github.com:t4k44/snip.git
cd snip
uv tool install .
```

## Usage

### `snip` (基本コマンド)

```bash
# スニペットの追加 (引数または標準入力)
snip add TRIGGER_NAME "BODY CONTENT" -t TAG1,TAG2 -m "MEMO"
echo "multiline body" | snip add TRIGGER_NAME -t TAG1

# スニペットの編集 (ID指定)
snip edit 123 --body "NEW BODY" --tags NEW_TAG

# 標準入力から body を更新
echo "NEW BODY" | snip edit 123 --body -

# スニペットの削除 (論理削除。snip restore 123 で戻せる)
snip delete 123

# DBの点検 (不正なtags、空のtrigger/body、重複triggerなど)
snip doctor

# 論理削除したスニペットの完全削除 (ID省略で全件、確認あり)
snip purge [123]
```

`add` / `edit` の主なオプション:

- `-t, --tags TAG1,TAG2`: タグ（カンマ区切り）
- `-m, --memo TEXT`: メモ
- `-M, --mode t|fmta|raw`: Neovim (LuaSnip) 用モード（空文字で解除）
- `-a, --abbr / --no-abbr`: fish abbr を有効化
- `-p, --position / --no-position`: fish abbr の anywhere 化
- `-c, --cursor / --no-cursor`: fish abbr のカーソル位置指定
- `-C, --csr-mark MARK`: カーソル位置指定マーク（既定 `%`、空文字で解除）
- `-l, --lang LANG`: プレビュー色付け用の言語（未指定時はタグから推定、空文字で解除）

abbr 系フラグは、指定したものだけが変更され、他は保持されます。

### `list` コマンド

スニペットを一覧表示したり、fish abbrを生成したりします。

```bash
# 指定したタグのチートシートを表示
snip list cheat-sheet MY_TAG    # 短縮形 cs

# fish shell の略語 (abbr) ファイルを生成
snip list fish

# SKK辞書 / Neovim (LuaSnip) 用ファイルを生成
snip list skk
snip list nvim

# nvim用タグ (tagsテーブル) の管理。ここにあるタグだけ <tag>.lua が生成される
snip list tags
snip list tag-add rust
snip list tag-delete rust
```

### `tui` コマンド (fzf/sk等との連携用)

TUIセレクタ（`fzf`や`sk`）から呼び出すための低レベルコマンドです。
参考: `./scripts/snip_fzf.fish`

```bash
# fzfに渡すためのタブ区切り一覧を出力
snip tui list TAG

# 指定IDのスニペットのプレビューを表示
snip tui preview 123

# 指定IDのスニペット本文を取得 (使用回数カウントアップ)
snip tui get 123

# 指定IDのスニペット本文を編集
snip tui edit 123
```

### snip_fzf (fish連携)

scripts/snip_fzf.fishは、snip tui系コマンドとsk (skim) を組み合わせたfish関数です。スニペットの検索・挿入・編集・削除を一つのセレクタ上で行えます。

#### 準備

```fish
mkdir -p ~/.config/fish/functions
cp scripts/{snip_fzf,_debug_log}.fish ~/.config/fish/functions/
```

- `sk` (skim) を使用しています。`fzf`とオプションの互換性が高く、冒頭の `set cmd sk` を置き換えることで動作する見込みです（未検証）。

#### 使い方

```fish
snip_fzf          # タグ fish のスニペットを表示
snip_fzf python   # 引数は snip tui list にそのまま渡される
bind \cs snip_fzf # キーバインド例 (config.fish)
```

| キー | 動作 |
| --- | --- |
| Enter | snip tui get IDで本文を取得し、コマンドラインに挿入（使用回数が加算される） |
| Ctrl-e | snip tui edit IDでTUIエディタを開く。終了後に一覧へ戻る |
| Ctrl-d | snip delete IDで削除。終了後に一覧へ戻る |

右側のプレビューにはsnip tui preview IDの結果（本文・メモ・タグ）が表示されます。


### `gui` コマンド

GUI環境（ウィンドウマネージャ）のキーに割り当てて使う想定です。rofiをポップアップしてスニペットを選択し、クリップボード経由でコピー＆ペーストします。rofiはX11でもWaylandでも使えます。デフォルトのタグは `name` です。

```bash
# タグ name のスニペットでrofiをポップアップ（デフォルト）
snip gui

# タグを指定する場合
snip gui pop TAG
```

キーバインド例:

```ini
# Hyprland
bind = $mod, S, exec, ~/.local/bin/snip gui
```

```lua
-- Hyprland
hl.bind(mod .. " + S", hl.dsp.exec_cmd("~/.local/bin/snip gui"))
```

```ini
# sway (and i3)
bindsym $mod+s exec ~/.local/bin/snip gui
```

## Development

### ファイル構成

- `src/snip/main.py`: CLIのエントリポイント（Typer）。
- `src/snip/models.py`: `AbbrFlag` などの共通定数。
- `src/snip/editor.py`: `snip tui edit` 用の Textual エディタ。
- `src/snip/snippets.py`: `add`, `edit`, `delete` コマンドの実装。
- `src/snip/list.py`: `list cs`, `list fish`, `list skk`, `list nvim`, nvim用タグ管理コマンドの実装。
- `src/snip/tui.py`: `fzf`連携用のサブコマンド群。
- `src/snip/gui.py`: `rofi`連携用のサブコマンド。
- `src/snip/utils.py`: 共通のユーティリティ関数。
- `src/snip/constants.py`: パスやDB構成の定義。

### Testing

`pytest` を使用してテストを実行します。

```bash
# 全てのテストを実行
uv run pytest

# カバレッジを表示
uv run pytest --cov=src --cov-report=term-missing

# lint check
uv run ruff check --fix
```

テスト環境ではインメモリDBを使用し、実際のファイルやデータベースを書き換えることなく動作を確認できます。

### バッジの更新

coverage / mutation バッジは、ローカルで計測して `badges/*.json` をコミットする方式です（CI では回しません）。

```bash
# 両方更新（mutation は数分かかります）
uv run python scripts/update_badges.py

# 片方だけ
uv run python scripts/update_badges.py --only coverage
uv run python scripts/update_badges.py --only mutation
```

## License

[MIT License](LICENSE.md)
