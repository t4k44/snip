This file is a merged representation of a subset of the codebase, containing specifically included files, combined into a single document by Repomix.

# File Summary

## Purpose
This file contains a packed representation of a subset of the repository's contents that is considered the most important context.
It is designed to be easily consumable by AI systems for analysis, code review,
or other automated processes.

## File Format
The content is organized as follows:
1. This summary section
2. Repository information
3. Directory structure
4. Repository files (if enabled)
5. Multiple file entries, each consisting of:
  a. A header with the file path (## File: path/to/file)
  b. The full contents of the file in a code block

## Usage Guidelines
- This file should be treated as read-only. Any changes should be made to the
  original repository files, not this packed version.
- When processing this file, use the file path to distinguish
  between different files in the repository.
- Be aware that this file may contain sensitive information. Handle it with
  the same level of security as you would the original repository.

## Notes
- Some files may have been excluded based on .gitignore rules and Repomix's configuration
- Binary files are not included in this packed representation. Please refer to the Repository Structure section for a complete list of file paths, including binary files
- Only files matching these patterns are included: tests/**/*.py
- Files matching patterns in .gitignore are excluded
- Files matching default ignore patterns are excluded
- Files are sorted by Git change count (files with more changes are at the bottom)

# Directory Structure
```
tests/
  conftest.py
  test_editor.py
  test_gui.py
  test_list.py
  test_main.py
  test_snippets.py
  test_tui.py
  test_utils.py
```

# Files

## File: tests/test_editor.py
```python
import asyncio

import snip.constants as C
from snip.editor import SnippetApp


def _insert(db, **kw):
    row = {"trigger": "t", "body": "b", "memo": "", "abbr": 0, "tags": ["x"]}
    row.update(kw)
    db[C.TABLE].insert(row, pk="id")
    return list(db[C.TABLE].rows)[-1]["id"]


def test_editor_save(init_db):
    row_id = _insert(init_db)

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test() as pilot:
            await pilot.click("#save-btn")
            await pilot.pause()

    asyncio.run(run())
    row = init_db[C.TABLE].get(row_id)
    assert row["trigger"] == "t"
    assert row["body"] == "b"


def test_editor_keeps_broken_tags(init_db):
    # tags の JSON が壊れていても、保存で静かに消えない
    row_id = _insert(init_db, tags="not-json")

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test() as pilot:
            await pilot.click("#save-btn")
            await pilot.pause()

    asyncio.run(run())
    assert init_db[C.TABLE].get(row_id)["tags"] == "not-json"


def test_editor_save_missing_row_keeps_app_open(init_db):
    row_id = _insert(init_db)

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test() as pilot:
            # 編集中に削除された状況を作る
            init_db[C.TABLE].delete(row_id)
            await pilot.click("#save-btn")
            await pilot.pause()
            # 保存失敗でもアプリは閉じていない
            assert app.is_running

    asyncio.run(run())
```

## File: tests/test_main.py
```python
from typer.testing import CliRunner

from snip import __version__
from snip.main import app

runner = CliRunner()

def test_version():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert f"snip {__version__}" in result.stdout

def test_callback_help():
    result = runner.invoke(app, [])
    assert result.exit_code == 0
    assert "Usage:" in result.stdout
```

## File: tests/conftest.py
```python
from contextlib import contextmanager

import pytest
import sqlite_utils

from snip import constants as C
from snip.utils import ensure_schema


@pytest.fixture
def db():
    """In-memory database fixture."""
    _db = sqlite_utils.Database(":memory:")
    yield _db
    _db.conn.close()

@pytest.fixture(autouse=True)
def mock_get_db(mocker, db):
    """Mock get_db to return the in-memory database."""
    @contextmanager
    def _mocked_get_db():
        yield db

    # Patch in all modules that use get_db
    mocker.patch("snip.utils.get_db", side_effect=_mocked_get_db)
    mocker.patch("snip.snippets.get_db", side_effect=_mocked_get_db)
    mocker.patch("snip.list.get_db", side_effect=_mocked_get_db)
    mocker.patch("snip.tui.get_db", side_effect=_mocked_get_db)
    mocker.patch("snip.gui.get_db", side_effect=_mocked_get_db)
    mocker.patch("snip.editor.get_db", side_effect=_mocked_get_db)
    return _mocked_get_db

@pytest.fixture
def init_db(db):
    """Initialize the database with the real (production) schema."""
    ensure_schema(db)
    return db

@pytest.fixture(autouse=True)
def mock_paths(monkeypatch, tmp_path):
    """Mock file paths to use a temporary directory."""
    paths = {
        "fish_abbr": tmp_path / "fish" / "abbr.fish",
        "nvim_snip": tmp_path / "nvim" / "luasnippets",
        "skk_abbr":  tmp_path / "skk" / "abbr.dict",
    }
    monkeypatch.setattr(C, "FISH_ABBR", paths["fish_abbr"])
    monkeypatch.setattr(C, "NVIM_SNIP", paths["nvim_snip"])
    monkeypatch.setattr(C, "SKK_ABBR",  paths["skk_abbr"])
    # main の callback が実ホームにディレクトリを作らないよう DB_PATH も差し替える
    monkeypatch.setattr(C, "DB_PATH", tmp_path / "snip")
    return paths
```

## File: tests/test_gui.py
```python
from typer.testing import CliRunner

import snip.constants as C
from snip.main import app

runner = CliRunner()

def test_gui_pop(init_db, mocker):
    db = init_db
    db[C.TABLE].insert({
        "trigger": "g1",
        "body": "body1",
        "tags": ["gui"],
        "rate": 0,
        "memo": "",
        "abbr": 0,
        "mode": None,
        "fish_cur_mark": None
    }, pk="id")
    row_id = list(db[C.TABLE].rows)[0]["id"]

    # Mock subprocess.run for rofi choice
    # rofi output should contain the ID at the end
    mock_rofi = mocker.Mock()
    mock_rofi.returncode = 0
    mock_rofi.stdout = f"g1\t / \tbody1\t\t['gui']\t{row_id:04d}"

    mock_run = mocker.patch("subprocess.run", return_value=mock_rofi)

    result = runner.invoke(app, ["gui", "pop", "gui"])
    assert result.exit_code == 0

    # Check rate incremented
    row = db[C.TABLE].get(row_id)
    assert row["rate"] == 1

    # Verify clipboard commands called
    # C.CLIP_COPY_CMD + [body], C.CLIP_PASTE_CMD
    calls = [call.args[0] for call in mock_run.call_args_list]
    assert any(C.CLIP_COPY_CMD[0] in cmd for cmd in calls)
    assert any(C.CLIP_PASTE_CMD[0] in cmd for cmd in calls)

def test_gui_pop_cancelled(init_db, mocker):
    mock_rofi = mocker.Mock(returncode=1, stdout="")
    mocker.patch("subprocess.run", return_value=mock_rofi)
    result = runner.invoke(app, ["gui", "pop", "gui"])
    assert result.exit_code == 0

def test_gui_pop_garbage_output(init_db, mocker):
    for stdout in ("", "garbage", "typed by hand\t9999"):
        mock_rofi = mocker.Mock(returncode=0, stdout=stdout)
        mock_run = mocker.patch("subprocess.run", return_value=mock_rofi)
        result = runner.invoke(app, ["gui", "pop", "gui"])
        assert result.exit_code == 0
        # rofi 以外(コピー/ペースト)は呼ばれない
        assert mock_run.call_count == 1
```

## File: tests/test_snippets.py
```python
import json

from typer.testing import CliRunner

import snip.constants as C
from snip.main import app

runner = CliRunner()

def _insert(db, **kw):
    row = {"trigger": "t", "body": "b", "memo": "m", "abbr": 0, "tags": ["x"]}
    row.update(kw)
    db[C.TABLE].insert(row, pk="id")
    return list(db[C.TABLE].rows)[-1]["id"]

def test_add_snippet_from_stdin(init_db):
    db = init_db
    # body 引数が無いときだけ stdin から読む
    result = runner.invoke(app, ["add", "hello", "--tags", "test"], input="echo hello")
    assert result.exit_code == 0
    assert "DONE" in result.stdout

    rows = list(db[C.TABLE].rows)
    assert len(rows) == 1
    assert rows[0]["trigger"] == "hello"
    assert rows[0]["body"] == "echo hello"
    assert json.loads(rows[0]["tags"]) == ["test"]

def test_add_snippet_body_arg_wins_over_stdin(init_db):
    db = init_db
    result = runner.invoke(app, ["add", "hi", "echo", "hi", "-t", "a,b"], input="ignored")
    assert result.exit_code == 0

    row = list(db[C.TABLE].rows)[0]
    assert row["body"] == "echo hi"
    assert json.loads(row["tags"]) == ["a", "b"]
    assert row["rate"] == 0

def test_add_snippet_abbr_flags(init_db):
    db = init_db
    result = runner.invoke(app, ["add", "g", "git", "-p", "-c"])
    assert result.exit_code == 0
    assert list(db[C.TABLE].rows)[0]["abbr"] == 7  # SIMPLE | POSITION | CURSOR

def test_edit_snippet(init_db):
    db = init_db
    row_id = _insert(db, trigger="old", body="old body", tags=["old"], memo="")

    result = runner.invoke(app, ["edit", str(row_id), "--trigger", "new", "--body", "new body"])
    assert result.exit_code == 0
    assert "UPDATE" in result.stdout

    row = db[C.TABLE].get(row_id)
    assert row["trigger"] == "new"
    assert row["body"] == "new body"

def test_edit_body_from_stdin_dash(init_db):
    db = init_db
    row_id = _insert(db)
    result = runner.invoke(app, ["edit", str(row_id), "--body", "-"], input="piped body\n")
    assert result.exit_code == 0
    assert db[C.TABLE].get(row_id)["body"] == "piped body"

def test_edit_does_not_read_stdin_implicitly(init_db):
    db = init_db
    row_id = _insert(db, body="keep")
    result = runner.invoke(app, ["edit", str(row_id), "--memo", "new"], input="should not be used")
    assert result.exit_code == 0

    row = db[C.TABLE].get(row_id)
    assert row["body"] == "keep"
    assert row["memo"] == "new"

def test_edit_can_clear_memo(init_db):
    db = init_db
    row_id = _insert(db, memo="something")
    result = runner.invoke(app, ["edit", str(row_id), "--memo", ""])
    assert result.exit_code == 0
    assert db[C.TABLE].get(row_id)["memo"] == ""

def test_edit_without_flags_keeps_abbr(init_db):
    db = init_db
    row_id = _insert(db, abbr=5)
    result = runner.invoke(app, ["edit", str(row_id), "--memo", "y"])
    assert result.exit_code == 0
    assert db[C.TABLE].get(row_id)["abbr"] == 5

def test_edit_can_reset_abbr(init_db):
    db = init_db
    row_id = _insert(db, abbr=5)
    result = runner.invoke(app, ["edit", str(row_id), "--no-abbr", "--no-position", "--no-cursor"])
    assert result.exit_code == 0
    assert db[C.TABLE].get(row_id)["abbr"] == 0

def test_edit_missing_id(init_db):
    result = runner.invoke(app, ["edit", "999", "--memo", "x"])
    assert result.exit_code == 1
    assert init_db[C.TABLE].count == 0

def test_delete_snippet(init_db):
    db = init_db
    row_id = _insert(db, trigger="to_delete", body="content")

    result = runner.invoke(app, ["delete", str(row_id)])
    assert result.exit_code == 0
    assert "DELETED" in result.stdout

    # 論理削除なので行は残り、deleted_at が立つ
    assert db[C.TABLE].count == 1
    assert db[C.TABLE].get(row_id)["deleted_at"] is not None

def test_delete_missing_id(init_db):
    result = runner.invoke(app, ["delete", "999"])
    assert result.exit_code == 1


def test_edit_abbr_partial_flags_keep_others(init_db):
    db = init_db
    row_id = _insert(db, abbr=5)  # SIMPLE | CURSOR
    result = runner.invoke(app, ["edit", str(row_id), "--no-cursor"])
    assert result.exit_code == 0
    assert db[C.TABLE].get(row_id)["abbr"] == 1  # SIMPLE は残る

    result = runner.invoke(app, ["edit", str(row_id), "--position"])
    assert result.exit_code == 0
    assert db[C.TABLE].get(row_id)["abbr"] == 3

    result = runner.invoke(app, ["edit", str(row_id), "--cursor"])
    assert result.exit_code == 0
    assert db[C.TABLE].get(row_id)["abbr"] == 7

    result = runner.invoke(app, ["edit", str(row_id), "--no-position"])
    assert result.exit_code == 0
    assert db[C.TABLE].get(row_id)["abbr"] == 5  # CURSOR は残る

    result = runner.invoke(app, ["edit", str(row_id), "--no-abbr"])
    assert result.exit_code == 0
    assert db[C.TABLE].get(row_id)["abbr"] == 0

def test_add_requires_trigger_and_body(init_db):
    assert runner.invoke(app, ["add"], input="").exit_code == 2
    assert runner.invoke(app, ["add", "only-trigger"], input="").exit_code == 2
    assert init_db[C.TABLE].count == 0

def test_add_rejects_unknown_mode(init_db):
    result = runner.invoke(app, ["add", "t", "b", "--mode", "bogus"])
    assert result.exit_code == 2
    assert init_db[C.TABLE].count == 0

def test_add_duplicate_trigger_warns_but_adds(init_db):
    _insert(init_db, trigger="dup")
    result = runner.invoke(app, ["add", "dup", "another"])
    assert result.exit_code == 0
    assert "既に登録されています" in result.output
    assert init_db[C.TABLE].count == 2

def test_restore_deleted(init_db):
    db = init_db
    row_id = _insert(db)
    assert runner.invoke(app, ["delete", str(row_id)]).exit_code == 0
    # 削除済みは edit できない
    assert runner.invoke(app, ["edit", str(row_id), "--memo", "x"]).exit_code == 1
    result = runner.invoke(app, ["restore", str(row_id)])
    assert result.exit_code == 0
    assert db[C.TABLE].get(row_id)["deleted_at"] is None

def test_doctor_reports_problems(init_db):
    db = init_db
    _insert(db, trigger="dup")
    _insert(db, trigger="dup")
    db[C.TABLE].insert({"trigger": "bad", "body": "b", "tags": "not-json"}, pk="id")
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0
    assert "tags が不正です" in result.output
    assert "trigger 'dup' が 2 件あります" in result.output


def test_add_and_edit_lang(init_db):
    result = runner.invoke(app, ["add", "t", "body", "--lang", "python"])
    assert result.exit_code == 0
    row = list(init_db[C.TABLE].rows)[0]
    assert row["lang"] == "python"

    result = runner.invoke(app, ["edit", str(row["id"]), "--lang", ""])
    assert result.exit_code == 0
    assert init_db[C.TABLE].get(row["id"])["lang"] is None

def test_purge(init_db):
    db = init_db
    keep = _insert(db, trigger="keep")
    gone = _insert(db, trigger="gone")
    assert runner.invoke(app, ["delete", str(gone)]).exit_code == 0

    # 削除されていない行は purge できない
    assert runner.invoke(app, ["purge", str(keep), "--yes"]).exit_code == 1
    # 確認で n なら消えない
    result = runner.invoke(app, ["purge"], input="n\n")
    assert result.exit_code != 0
    assert db[C.TABLE].count == 2
    # --yes で削除済みだけ完全削除
    result = runner.invoke(app, ["purge", "--yes"])
    assert result.exit_code == 0
    assert db[C.TABLE].count == 1
    assert list(db[C.TABLE].rows)[0]["trigger"] == "keep"
```

## File: tests/test_tui.py
```python
from typer.testing import CliRunner

import snip.constants as C
from snip.main import app

runner = CliRunner()

def test_tui_raw(init_db):
    db = init_db
    db[C.TABLE].insert({
        "trigger": "t1",
        "body": "b1",
        "tags": ["test"],
        "abbr": 0,
        "rate": 10,
        "memo": "m1",
        "mode": None,
        "fish_cur_mark": None
    }, pk="id")

    result = runner.invoke(app, ["tui", "list", "test"])
    assert result.exit_code == 0
    assert "t1" in result.stdout
    assert "b1" in result.stdout

def test_tui_list_tag_with_quote(init_db):
    result = runner.invoke(app, ["tui", "list", "it's"])
    assert result.exit_code == 0

def test_tui_preview(init_db):
    db = init_db
    db[C.TABLE].insert({
        "trigger": "t1",
        "body": "body_content",
        "tags": ["test"],
        "abbr": 0,
        "memo": "memo_content",
        "rate": 0,
        "mode": None,
        "fish_cur_mark": None
    }, pk="id")
    row_id = list(db[C.TABLE].rows)[0]["id"]

    result = runner.invoke(app, ["tui", "preview", str(row_id)])
    assert result.exit_code == 0
    assert "body_content" in result.stdout
    assert "---" in result.stdout
    assert "memo_content" in result.stdout

def test_tui_preview_missing(init_db):
    result = runner.invoke(app, ["tui", "preview", "999"])
    assert result.exit_code == 0
    assert result.stdout.strip() == ""

def test_tui_get(init_db):
    db = init_db
    db[C.TABLE].insert({
        "trigger": "t1",
        "body": "get_this",
        "tags": ["test"],
        "abbr": 0,
        "rate": 5,
        "memo": "",
        "mode": None,
        "fish_cur_mark": None
    }, pk="id")
    row_id = list(db[C.TABLE].rows)[0]["id"]

    result = runner.invoke(app, ["tui", "get", str(row_id)])
    assert result.exit_code == 0
    assert "get_this" in result.stdout

    # Check rate incremented
    row = db[C.TABLE].get(row_id)
    assert row["rate"] == 6

def test_tui_get_missing(init_db):
    result = runner.invoke(app, ["tui", "get", "999"])
    assert result.exit_code == 1


def test_tui_list_empty_outputs_nothing(init_db):
    result = runner.invoke(app, ["tui", "list", "nothing"])
    assert result.exit_code == 0
    assert result.stdout == ""

def test_tui_list_sanitizes_tabs_and_bad_tags(init_db):
    init_db[C.TABLE].insert(
        {"trigger": "a\tb", "body": "x\ty", "tags": ["test"]}, pk="id")
    result = runner.invoke(app, ["tui", "list", "test"])
    assert result.exit_code == 0
    fields = result.stdout.strip().split("\t")
    assert len(fields) == 5
    assert fields[1] == "a b"


def test_tui_list_lang_column(init_db):
    # 明示した lang が最優先
    init_db[C.TABLE].insert(
        {"trigger": "a", "body": "x", "tags": ["fish", "python"], "lang": "rust"}, pk="id")
    # lang 未指定なら、タグの中の既知の言語タグ(先頭でなくてよい)を採用
    init_db[C.TABLE].insert(
        {"trigger": "b", "body": "y", "tags": ["fish", "python"]}, pk="id")
    # どちらも無ければ txt
    init_db[C.TABLE].insert(
        {"trigger": "c", "body": "z", "tags": ["fish"]}, pk="id")

    result = runner.invoke(app, ["tui", "list", "fish"])
    assert result.exit_code == 0
    langs = {line.split("\t")[1]: line.split("\t")[4]
             for line in result.stdout.strip().splitlines()}
    assert langs == {"a": "rust", "b": "python", "c": "txt"}
```

## File: tests/test_list.py
```python
from typer.testing import CliRunner

import snip.constants as C
from snip.main import app
from snip.models import AbbrFlag

runner = CliRunner()

def test_fish_abbr_output(init_db, mock_paths):
    db = init_db
    # Insert a snippet with abbr flag
    db[C.TABLE].insert({
        "trigger": "g",
        "body": "git status",
        "abbr": AbbrFlag.SIMPLE.value,
        "tags": ["git"],
        "memo": "",
        "mode": None,
        "fish_cur_mark": None
    }, pk="id")

    # Another one with position anywhere
    db[C.TABLE].insert({
        "trigger": "L",
        "body": "| less",
        "abbr": (AbbrFlag.SIMPLE | AbbrFlag.POSITION_ANYWHERE).value,
        "tags": ["sh"],
        "memo": "",
        "mode": None,
        "fish_cur_mark": None
    }, pk="id")

    result = runner.invoke(app, ["list", "fish"])
    assert result.exit_code == 0

    fish_abbr_file = mock_paths["fish_abbr"]
    assert fish_abbr_file.exists()

    content = fish_abbr_file.read_text()
    assert "abbr --add -- g 'git status'" in content
    assert "abbr --add --position anywhere -- L '| less'" in content
    assert content.endswith("\n")

def test_fish_abbr_with_cursor(init_db, mock_paths):
    db = init_db
    db[C.TABLE].insert({
        "trigger": "gcd",
        "body": "git commit -m '%%'",
        "abbr": (AbbrFlag.SIMPLE | AbbrFlag.SET_CURSOR).value,
        "fish_cur_mark": "%%",
        "tags": ["git"],
        "memo": "",
        "mode": None
    }, pk="id")

    db[C.TABLE].insert({
        "trigger": "gc",
        "body": "git commit -m '%'",
        "abbr": (AbbrFlag.SIMPLE | AbbrFlag.SET_CURSOR).value,
        "fish_cur_mark": None,
        "tags": ["git"],
        "memo": "",
        "mode": None
    }, pk="id")

    result = runner.invoke(app, ["list", "fish"])
    assert result.exit_code == 0

    content = mock_paths["fish_abbr"].read_text()
    # Note: shlex.quote will handle '%' appropriately
    assert "abbr --add --set-cursor=%% -- gcd 'git commit -m '" in content
    assert "abbr --add --set-cursor -- gc 'git commit -m '"     in content

def test_cheat_sheet(init_db):
    db = init_db
    db[C.TABLE].insert({
        "trigger": "test_trigger",
        "body": "test_body",
        "tags": ["test_tag"],
        "memo": "test_memo",
        "abbr": 0,
        "mode": None,
        "fish_cur_mark": None
    }, pk="id")

    result = runner.invoke(app, ["list", "cs", "test_tag"])
    assert result.exit_code == 0
    assert "test_trigger" in result.stdout
    assert "test_body" in result.stdout
    assert "test_memo" in result.stdout

def test_cheat_sheet_does_not_interpret_markup(init_db):
    init_db[C.TABLE].insert({"trigger": "t", "body": "echo [bold]x[/bold]", "tags": ["m"]}, pk="id")
    result = runner.invoke(app, ["list", "cs", "m"])
    assert result.exit_code == 0
    assert "[bold]x[/bold]" in result.stdout

def test_fish_abbr_empty(init_db):
    result = runner.invoke(app, ["list", "fish"])
    assert result.exit_code == 0
    assert "登録対象なし" in result.stdout

def test_skk_output(init_db, mock_paths):
    init_db[C.TABLE].insert({"trigger": "mail", "body": "a@b.c%", "tags": ["skk"]}, pk="id")
    result = runner.invoke(app, ["list", "skk"])
    assert result.exit_code == 0
    assert "mail /a@b.c/" in mock_paths["skk_abbr"].read_text()

def test_nvim_t_mode_multiline_and_escape(init_db, mock_paths):
    init_db[C.TABLE].insert({"trigger": "mt", "body": 'a\nb"c', "tags": ["text"], "mode": "t"}, pk="id")
    result = runner.invoke(app, ["list", "nvim"])
    assert result.exit_code == 0

    content = (mock_paths["nvim_snip"] / "text.lua").read_text()
    assert 's("mt", t({"a", "b\\"c"}))' in content

def test_nvim_fmta_nodes_are_unique(init_db, mock_paths):
    init_db[C.TABLE].insert({"trigger": "mf", "body": "x <1> <1> <2>", "tags": ["python"], "mode": "fmta"}, pk="id")
    result = runner.invoke(app, ["list", "nvim"])
    assert result.exit_code == 0

    content = (mock_paths["nvim_snip"] / "python.lua").read_text()
    assert "{ i(1), i(2) }" in content
    assert content.count("i(1)") == 1


def test_fish_abbr_empty_overwrites_stale_file(init_db, mock_paths):
    stale = mock_paths["fish_abbr"]
    stale.parent.mkdir(parents=True, exist_ok=True)
    stale.write_text("abbr --add -- old 'old body'\n")
    result = runner.invoke(app, ["list", "fish"])
    assert result.exit_code == 0
    content = stale.read_text()
    assert "old" not in content
    assert content.startswith("#")

def test_nvim_fmta_keeps_literal_percent(init_db, mock_paths):
    init_db[C.TABLE].insert(
        {"trigger": "pf", "body": 'print("%s" % <1>)', "tags": ["python"], "mode": "fmta"},
        pk="id")
    result = runner.invoke(app, ["list", "nvim"])
    assert result.exit_code == 0
    content = (mock_paths["nvim_snip"] / "python.lua").read_text()
    assert 'print("%s" % <1>)' in content

def test_skk_merges_duplicate_trigger_and_skips_slash(init_db, mock_paths):
    init_db[C.TABLE].insert({"trigger": "mail", "body": "a@b.c", "tags": ["skk"]}, pk="id")
    init_db[C.TABLE].insert({"trigger": "mail", "body": "d@e.f", "tags": ["skk"]}, pk="id")
    init_db[C.TABLE].insert({"trigger": "bad", "body": "a/b", "tags": ["skk"]}, pk="id")
    result = runner.invoke(app, ["list", "skk"])
    assert result.exit_code == 0
    content = mock_paths["skk_abbr"].read_text()
    assert "mail /a@b.c/d@e.f/" in content
    assert "bad" not in content

def test_nvim_tag_add_and_delete(init_db, mock_paths):
    assert runner.invoke(app, ["list", "tag-add", "rust"]).exit_code == 0
    assert runner.invoke(app, ["list", "tag-add", "rust"]).exit_code == 1
    assert runner.invoke(app, ["list", "tag-add", "../evil"]).exit_code == 2

    init_db[C.TABLE].insert(
        {"trigger": "fn", "body": "fn <1>() {}", "tags": ["rust"], "mode": "fmta"}, pk="id")
    assert runner.invoke(app, ["list", "nvim"]).exit_code == 0
    assert (mock_paths["nvim_snip"] / "rust.lua").exists()

    assert runner.invoke(app, ["list", "tag-delete", "rust"]).exit_code == 0
    # ファイルは消さず、次回生成時に警告する
    result = runner.invoke(app, ["list", "nvim"])
    assert result.exit_code == 0
    assert "生成対象外" in result.output
```

## File: tests/test_utils.py
```python
import snip.constants as C
from snip.models import AbbrFlag
from snip.utils import body_remove_input_place, ensure_schema, find_row


def test_body_remove_input_place_no_modification():
    row = {"body": "hello world", "abbr": 0}
    assert body_remove_input_place(row) == "hello world"

def test_body_remove_input_place_mode_fmta():
    row = {"body": "hello <1> <2>", "abbr": 0, "mode": "fmta"}
    assert body_remove_input_place(row) == "hello  "

def test_body_remove_input_place_two_digit_placeholder():
    row = {"body": "a <10> b", "mode": "fmta"}
    assert body_remove_input_place(row) == "a  b"

def test_body_remove_input_place_abbr_cursor():
    row = {
        "body": "git commit -m '%'",
        "abbr": AbbrFlag.SET_CURSOR.value,
        "fish_cur_mark": "%"
    }
    assert body_remove_input_place(row) == "git commit -m ''"

def test_body_remove_input_place_abbr_cursor_default_mark():
    row = {
        "body": "hello % world",
        "abbr": AbbrFlag.SET_CURSOR.value,
        "fish_cur_mark": None
    }
    assert body_remove_input_place(row) == "hello  world"

def test_body_remove_input_place_missing_keys():
    row = {"body": "x %", "abbr": AbbrFlag.SET_CURSOR.value}  # fish_cur_mark キー無し
    assert body_remove_input_place(row) == "x "

def test_body_remove_input_place_both():
    row = {
        "body": "echo <1> %",
        "abbr": AbbrFlag.SET_CURSOR.value,
        "mode": "fmta",
        "fish_cur_mark": "%"
    }
    assert body_remove_input_place(row) == "echo  "

def test_ensure_schema_creates_table(db):
    ensure_schema(db)
    cols = {c.name: c for c in db[C.TABLE].columns}
    assert set(cols) == {"id", "trigger", "body", "memo", "abbr", "tags", "mode", "rate", "fish_cur_mark", "deleted_at", "lang"}
    assert cols["rate"].notnull

    db[C.TABLE].insert({"trigger": "x"})
    row = db[C.TABLE].get(1)
    assert row["rate"] == 0
    assert row["abbr"] == 0
    assert row["tags"] == "[]"
    assert row["body"] == ""

def test_ensure_schema_adds_missing_columns(db):
    db[C.TABLE].insert({"only": 1})
    ensure_schema(db)
    cols = {c.name for c in db[C.TABLE].columns}
    assert "only" in cols
    assert {"id", "trigger", "body", "tags", "rate", "deleted_at"} <= cols
    # 既存行にも既定値が入る
    row = list(db[C.TABLE].rows)[0]
    assert row["rate"] == 0
    assert row["tags"] == "[]"

def test_find_row(init_db):
    init_db[C.TABLE].insert({"trigger": "x"})
    assert find_row(init_db, 1)["trigger"] == "x"
    assert find_row(init_db, 999) is None

def test_ensure_schema_creates_tags_table(db):
    ensure_schema(db)
    assert [c.name for c in db[C.TAG_TABLE].columns] == ["name"]
    assert db[C.TAG_TABLE].pks == ["name"]
    assert {r["name"] for r in db[C.TAG_TABLE].rows} == {"all", "gitcommit", "python", "sh", "sql", "text"}

def test_ensure_schema_adds_tags_to_snippets_only_db(db):
    db[C.TABLE].insert({"trigger": "x"})
    ensure_schema(db)
    assert C.TAG_TABLE in db.table_names()


def test_body_remove_input_place_literal_percent_kept():
    # カーソルマークは最初の1個だけ除去し、リテラルの % は残す
    row = {"body": "date +%Y-%m-%d %", "abbr": 5, "fish_cur_mark": "%"}
    # 最初の % がマークとして除去される(リテラルと共存させたい場合は別マークを設定する)
    assert body_remove_input_place(row) == "date +Y-%m-%d %"

def test_body_remove_input_place_custom_mark_keeps_percent():
    row = {"body": "date +%Y @@", "abbr": 5, "fish_cur_mark": "@@"}
    assert body_remove_input_place(row) == "date +%Y "

def test_body_remove_input_place_raw_and_t_keep_placeholder():
    for mode in ("raw", "t"):
        row = {"body": "x <1> y", "abbr": 0, "mode": mode}
        assert body_remove_input_place(row) == "x <1> y"
```
