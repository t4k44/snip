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


def test_tui_one_line():
    from snip.tui import _one_line
    assert _one_line("a\tb\nc") == "a b c"
    assert _one_line(None) == ""
    assert _one_line("") == ""
