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


def test_parse_tags_variants():
    from snip.utils import parse_tags
    assert parse_tags(None) == []
    assert parse_tags("") == []
    assert parse_tags('["a", "b"]') == ["a", "b"]
    assert parse_tags(["a"]) == ["a"]
    assert parse_tags("not-json") == []
    assert parse_tags("123") == []
    assert parse_tags('{"a": 1}') == []
    assert parse_tags('["a", 1]') == []
    assert parse_tags(123) == []


def test_parse_tags_strict():
    import pytest

    from snip.utils import parse_tags
    # None / 空文字は strict でも空リスト(未設定として扱う)
    assert parse_tags(None, strict=True) == []
    assert parse_tags("", strict=True) == []
    with pytest.raises(ValueError, match="not a list of str"):
        parse_tags('["a", 1]', strict=True)
    with pytest.raises(ValueError):
        parse_tags("not-json", strict=True)


def test_resolve_lang():
    from snip.utils import resolve_lang
    # 明示 lang 最優先、nvim は vim に読み替える
    assert resolve_lang({"lang": "rust", "tags": '["python"]'}) == "rust"
    assert resolve_lang({"lang": "nvim"}) == "vim"
    assert resolve_lang({"lang": " python "}) == "python"
    # tags の中の既知言語タグ(既定は nvim 用タグ)
    assert resolve_lang({"tags": '["x", "python"]'}) == "python"
    assert resolve_lang({"tags": '["unknown"]'}) == "txt"
    assert resolve_lang({}) == "txt"
    # all/text/name は言語として扱わない
    assert resolve_lang({"tags": '["all", "text", "name"]'}) == "txt"
    # known_langs を渡したらそちらを使う
    assert resolve_lang({"tags": '["rust"]'}, known_langs=["rust"]) == "rust"
    assert resolve_lang({"tags": '["python"]'}, known_langs=["rust"]) == "txt"
    assert resolve_lang(
        {"tags": '["all", "text", "name", "rust"]'},
        known_langs=["all", "text", "name", "rust"],
    ) == "rust"


def test_warn_goes_to_stderr(capsys):
    from snip.utils import warn
    warn("hello")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "[WARN] hello\n"


def test_atomic_write_creates_parents_and_replaces(tmp_path):
    from snip.utils import atomic_write
    path = tmp_path / "a" / "b" / "out.txt"
    atomic_write(path, "こんにちは")
    assert path.read_text(encoding="UTF-8") == "こんにちは"
    atomic_write(path, "上書き")
    assert path.read_text(encoding="UTF-8") == "上書き"
    # 一時ファイルが残っていない
    assert [p.name for p in path.parent.iterdir()] == ["out.txt"]


def test_atomic_write_tmpfile_location_and_encoding(tmp_path, monkeypatch):
    import snip.utils as utils
    seen = {}
    real_replace = utils.os.replace
    real_fdopen = utils.os.fdopen

    def fake_replace(src, dst):
        seen["tmp"] = src
        real_replace(src, dst)

    def fake_fdopen(fd, mode, **kwargs):
        seen["encoding"] = kwargs.get("encoding")
        return real_fdopen(fd, mode, **kwargs)

    monkeypatch.setattr(utils.os, "replace", fake_replace)
    monkeypatch.setattr(utils.os, "fdopen", fake_fdopen)
    path = tmp_path / "out.txt"
    utils.atomic_write(path, "x")
    from pathlib import Path
    tmp = Path(seen["tmp"])
    # rename が同一ファイルシステムで済むよう、宛先と同じディレクトリに作る
    assert tmp.parent == tmp_path
    assert tmp.name.startswith("out.txt.")
    assert tmp.name.endswith(".tmp")
    assert seen["encoding"] == "UTF-8"


def test_atomic_write_failure_leaves_no_tmpfile(tmp_path, monkeypatch):
    import pytest

    import snip.utils as utils

    def failing_replace(src, dst):
        raise RuntimeError("boom")

    monkeypatch.setattr(utils.os, "replace", failing_replace)
    path = tmp_path / "out.txt"
    path.write_text("old", encoding="UTF-8")
    with pytest.raises(RuntimeError, match="boom"):
        utils.atomic_write(path, "new")
    # 元ファイルは無事で、一時ファイルも残らない
    assert path.read_text(encoding="UTF-8") == "old"
    assert [p.name for p in tmp_path.iterdir()] == ["out.txt"]


def test_ensure_schema_migrated_column_types(db):
    db[C.TABLE].insert({"only": 1})
    ensure_schema(db)
    types = {c.name: c.type for c in db[C.TABLE].columns}
    assert types["trigger"] == "TEXT"
    assert types["body"] == "TEXT"
    assert types["abbr"] == "INTEGER"
    assert types["rate"] == "INTEGER"
    assert types["mode"] == "TEXT"
    assert types["lang"] == "TEXT"


def test_body_remove_input_place_empty_body():
    assert body_remove_input_place({}) == ""
    assert body_remove_input_place({"body": None}) == ""
    assert body_remove_input_place({"body": ""}) == ""
