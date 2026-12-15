# snip

[![license: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE.md)
[![tests](https://github.com/t4k44/snip/actions/workflows/tests.yml/badge.svg)](https://github.com/t4k44/snip/actions/workflows/tests.yml)
[![coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/t4k44/snip/main/badges/coverage.json)](https://github.com/t4k44/snip/blob/main/badges/coverage.json)
[![mutation](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/t4k44/snip/main/badges/mutation.json)](https://github.com/t4k44/snip/blob/main/badges/mutation.json)
[![python: 3.14+](https://img.shields.io/badge/python-3.14%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)

English | [日本語](README.ja.md)

`snip` is a command-line tool for managing snippets in a single SQLite database. It integrates with `fzf`, `rofi`, `fish`, `nvim`, and `skk` to add, edit, search, and expand snippets efficiently.

## Features

- **Add and edit snippets**: Add and update snippets easily from the command line.
- **fzf integration**: Search snippets interactively with `sk` (skim) and insert the selected snippet into your command line.
  - See [scripts/snip_fzf.fish](scripts/snip_fzf.fish) for the fish integration function (see "`snip_fzf` (fish integration)" below).
- **rofi integration**: Select a snippet with `rofi` and copy & paste it via the clipboard.
- **fish abbr integration**: Generate snippets as fish shell abbreviations (abbr).
- **Neovim (LuaSnip) integration**: Generate snippets in Neovim's LuaSnip format.
- **SKK integration**: Generate snippets in SKK dictionary format.
- **SQLite database**: Snippets are stored in an SQLite database.

## Installation

```bash
uv tool install git+https://github.com/t4k44/snip.git

# or

git clone git@github.com:t4k44/snip.git
cd snip
uv tool install .
```

## Usage

### `snip` (basic commands)

```bash
# Add a snippet (from arguments or standard input)
snip add TRIGGER_NAME "BODY CONTENT" -t TAG1,TAG2 -m "MEMO"
echo "multiline body" | snip add TRIGGER_NAME -t TAG1

# Edit a snippet (by ID)
snip edit 123 --body "NEW BODY" --tags NEW_TAG

# Update the body from standard input
echo "NEW BODY" | snip edit 123 --body -

# Delete a snippet (logical delete; restore with snip restore 123)
snip delete 123

# Check the DB (invalid tags, empty trigger/body, duplicate triggers, etc.)
snip doctor

# Permanently delete logically deleted snippets (all if ID omitted, with confirmation)
snip purge [123]
```

Main options for `add` / `edit`:

- `-t, --tags TAG1,TAG2`: Tags (comma-separated)
- `-m, --memo TEXT`: Memo
- `-M, --mode t|fmta|raw`: Mode for Neovim (LuaSnip) (empty string to clear)
- `-a, --abbr / --no-abbr`: Enable the fish abbr
- `-p, --position / --no-position`: Make the fish abbr work anywhere on the command line
- `-c, --cursor / --no-cursor`: Set the cursor position for the fish abbr
- `-C, --csr-mark MARK`: Cursor position mark (default `%`, empty string to clear)
- `-l, --lang LANG`: Language for syntax highlighting in previews (inferred from tags if omitted, empty string to clear)

For the abbr flags, only the ones you specify are changed; the rest are kept as they are.

### `list` command

List snippets and generate files for other tools.

```bash
# Show a cheat sheet for the given tag
snip list cheat-sheet MY_TAG    # short form: cs

# Generate the fish shell abbreviation (abbr) file
snip list fish

# Generate files for SKK / Neovim (LuaSnip)
snip list skk
snip list nvim

# Manage nvim tags (tags table). Only tags listed here get a <tag>.lua file
snip list tags
snip list tag-add rust
snip list tag-delete rust
```

### `tui` command (for fzf/sk integration)

Low-level commands meant to be called from a TUI selector (`fzf` or `sk`).
See also: `./scripts/snip_fzf.fish`

```bash
# Output a tab-separated list to feed to fzf
snip tui list TAG

# Show a preview of the snippet with the given ID
snip tui preview 123

# Get the body of the snippet with the given ID (increments the use count)
snip tui get 123

# Edit the body of the snippet with the given ID
snip tui edit 123
```

### snip_fzf (fish integration)

scripts/snip_fzf.fish is a fish function that combines the `snip tui` commands with sk (skim). You can search, insert, edit, and delete snippets from a single selector.

#### Setup

```fish
mkdir -p ~/.config/fish/functions
cp scripts/{snip_fzf,_debug_log}.fish ~/.config/fish/functions/
```

- It uses `sk` (skim). Since its options are highly compatible with `fzf`, replacing `set cmd sk` at the top should make it work with fzf as well (untested).

#### Usage

```fish
snip_fzf          # Show snippets with the "fish" tag
snip_fzf python   # Arguments are passed through to snip tui list
bind \cs snip_fzf # Example key binding (config.fish)
```

| Key | Action |
| --- | --- |
| Enter | Get the body with snip tui get ID and insert it into the command line (use count is incremented) |
| Ctrl-e | Open the TUI editor with snip tui edit ID. Returns to the list when done |
| Ctrl-d | Delete with snip delete ID. Returns to the list when done |

The preview on the right shows the output of snip tui preview ID (body, memo, and tags).

### `gui` command

Meant to be bound to a key in a GUI environment (window manager): it pops up rofi so you can select a snippet, then copy & pastes it via the clipboard. The default tag is `name`.

```bash
# Pop up rofi with snippets tagged "name" (default)
snip gui

# Specify a tag
snip gui pop TAG
```

Example key bindings:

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

### File layout

- `src/snip/main.py`: CLI entry point (Typer).
- `src/snip/models.py`: Shared constants such as `AbbrFlag`.
- `src/snip/editor.py`: Textual editor for `snip tui edit`.
- `src/snip/snippets.py`: Implementation of the `add`, `edit`, and `delete` commands.
- `src/snip/list.py`: Implementation of `list cs`, `list fish`, `list skk`, `list nvim`, and the nvim tag management commands.
- `src/snip/tui.py`: Subcommands for fzf integration.
- `src/snip/gui.py`: Subcommands for rofi integration.
- `src/snip/utils.py`: Shared utility functions.
- `src/snip/constants.py`: Path and DB configuration.

### Testing

Tests are run with `pytest`.

```bash
# Run all tests
uv run pytest

# Show coverage
uv run pytest --cov=src --cov-report=term-missing

# lint check
uv run ruff check --fix
```

The test environment uses an in-memory DB, so tests run without modifying real files or databases.

### Updating the badges

The coverage / mutation badges are measured locally and committed as `badges/*.json` (they are not run in CI).

```bash
# Update both (mutation takes a few minutes)
uv run python scripts/update_badges.py

# Update only one
uv run python scripts/update_badges.py --only coverage
uv run python scripts/update_badges.py --only mutation
```

## License

[MIT License](LICENSE.md)
