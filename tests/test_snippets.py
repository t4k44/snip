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


def test_abbr_value_partial_updates():
    from snip.models import AbbrFlag
    from snip.snippets import _abbr_value
    simple = AbbrFlag.SIMPLE.value
    pos = AbbrFlag.POSITION_ANYWHERE.value
    cur = AbbrFlag.SET_CURSOR.value
    assert _abbr_value(None, None, None, current=simple) is None
    assert _abbr_value(False, None, None, current=simple | pos | cur) == 0
    # 指定したビットだけ変わり、他は保持される
    assert _abbr_value(None, True, None, current=simple | cur) == simple | pos | cur
    assert _abbr_value(None, False, None, current=simple | pos) == simple
    assert _abbr_value(None, None, False, current=simple | cur) == simple
    # position/cursor を有効にすると SIMPLE も立つ
    assert _abbr_value(None, None, True) == simple | cur
    assert _abbr_value(None, True, None, current=0) == simple | pos
    # 全て無効化したら SIMPLE は立たない
    assert _abbr_value(None, None, False, current=0) == 0
    assert _abbr_value(True, None, None, current=0) == simple
    # current 省略時は 0 から始まる
    assert _abbr_value(None, None, False) == 0


def test_validate_mode(capsys):
    import pytest
    import typer

    from snip.snippets import _validate_mode
    assert _validate_mode(None) is None
    assert _validate_mode("") is None
    assert _validate_mode("fmta") == "fmta"
    with pytest.raises(typer.Exit) as excinfo:
        _validate_mode("bogus")
    assert excinfo.value.exit_code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "t/fmta/raw" in captured.err
    assert "bogus" in captured.err


def test_strip_one_newline():
    from snip.snippets import _strip_one_newline
    assert _strip_one_newline("abc") == "abc"
    assert _strip_one_newline("abc\n") == "abc"
    assert _strip_one_newline("abc\r\n") == "abc"
    assert _strip_one_newline("abc\n\n") == "abc\n"
    assert _strip_one_newline(" abc \n") == " abc "


def test_warn_duplicate_trigger_message(init_db, capsys):
    from snip.snippets import _warn_duplicate_trigger
    _insert(init_db, trigger="dup")
    _insert(init_db, trigger="dup")
    _warn_duplicate_trigger(init_db, "dup")
    err = capsys.readouterr().err
    assert "'dup'" in err
    assert "1, 2" in err
    # 自分自身は重複に数えない
    _warn_duplicate_trigger(init_db, "dup", exclude_id=1)
    err = capsys.readouterr().err
    assert "id: 2" in err
    _warn_duplicate_trigger(init_db, "unique")
    assert capsys.readouterr().err == ""
