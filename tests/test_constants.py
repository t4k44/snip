from pathlib import Path

import snip.constants as C


def test_config_dir_uses_absolute_xdg(monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", "/tmp/xdg-test")
    assert C._config_dir() == Path("/tmp/xdg-test")


def test_config_dir_falls_back_for_relative_or_empty_xdg(monkeypatch):
    for value in ("relative/path", ""):
        monkeypatch.setenv("XDG_CONFIG_HOME", value)
        assert C._config_dir() == Path.home() / ".config"


def test_config_dir_falls_back_when_xdg_unset(monkeypatch):
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    assert C._config_dir() == Path.home() / ".config"


def test_cmd_list_normalizes_types():
    assert C._cmd_list(["copyq", "copy"]) == ["copyq", "copy"]
    assert C._cmd_list(("rofi", "-dmenu")) == ["rofi", "-dmenu"]
    assert C._cmd_list([1, 2]) == ["1", "2"]
    assert C._cmd_list(Path("/usr/bin/copyq")) == ["/usr/bin/copyq"]
    assert C._cmd_list("copyq copy") == ["copyq", "copy"]
    assert C._cmd_list(42) == ["42"]


def test_important_defaults():
    # 生成先とコマンドの既定値が変わると実ファイルの置き場所がずれる
    assert C.DEFAULTS["db_file"] == "snippets.db"
    assert C.DEFAULTS["nvim_snip_dir"] == "nvim/luasnippets"
    assert C.DEFAULTS["fish_abbr_file"] == "fish/abbr.fish"
    assert C.DEFAULTS["skk_abbr_file"] == "ibus-skk/abbr.dict"
    assert C.DEFAULTS["table"] == "snippets"
    assert C.DEFAULTS["tag_table"] == "tags"
    assert C.DEFAULTS["rofi"] == ["rofi", "-dmenu", "-p", "Snippets"]
    assert C.DEFAULTS["rofi_strlen"] == 40
    assert C.DEFAULTS["copy_cmd"] == ["copyq", "copy"]
    assert C.DEFAULTS["paste_cmd"] == ["copyq", "paste"]
