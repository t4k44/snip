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


def test_lua_str_escapes():
    from snip.list import _lua_str
    assert _lua_str("plain") == '"plain"'
    assert _lua_str('a"b') == '"a\\"b"'
    assert _lua_str("a\\b") == '"a\\\\b"'
    assert _lua_str("a\nb\rc\td") == '"a\\nb\\rc\\td"'
    # 制御文字は10進エスケープ、空白(0x20)はそのまま
    assert _lua_str("\x01\x1f ") == '"\\001\\031 "'


def test_lua_long_str():
    from snip.list import _lua_long_str
    assert _lua_long_str("body") == "[==[body]==]"
    # 先頭改行は長括弧で無視される分を余分に付ける
    assert _lua_long_str("\nbody") == "[==[\n\nbody]==]"
    # 本文中の閉じ括弧と衝突しないレベルまで = を増やす
    assert _lua_long_str("a]==]b") == "[===[a]==]b]===]"
    assert _lua_long_str("a]==]b]===]c") == "[====[a]==]b]===]c]====]"


def test_warn_duplicates(capsys):
    from snip.list import _warn_duplicates
    _warn_duplicates(["a", "b"], "fish")
    assert capsys.readouterr().err == ""
    _warn_duplicates(["a", "a"], "fish")
    err = capsys.readouterr().err
    assert "fish" in err and "'a'" in err and "2" in err
