import os
import shlex
from pathlib import Path

from pyutils.config import load_config

APP_NAME = "snip"

DEFAULTS = {
    # paths
    "db_file": "snippets.db",

    "nvim_snip_dir":  "nvim/luasnippets",
    "fish_abbr_file": "fish/abbr.fish",
    "skk_abbr_file":  "ibus-skk/abbr.dict",

    # db
    "table": "snippets",
    "tag_table": "tags",

    # apps
    "rofi":        ["rofi", "-dmenu",   "-p", "Snippets"],
    "rofi_strlen": 40,
    # "fzf":         ["fzf",  "--header", "Snippets"],

    "copy_cmd":  ["copyq", "copy"],
    "paste_cmd": ["copyq", "paste"],
}


CONFIG = load_config(APP_NAME, DEFAULTS, section_names=["paths", "db", "apps"])


def _config_dir() -> Path:
    xdg = os.getenv("XDG_CONFIG_HOME", "")
    if xdg and Path(xdg).is_absolute():
        return Path(xdg)
    return Path.home() / ".config"


def _cmd_list(value) -> list:
    """コマンド設定をリストに正規化する。

    pyutils の load_config は "/" を含む文字列を Path 化するため、
    文字列で書かれたコマンドもここで吸収する。
    """
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value]
    if isinstance(value, Path):
        return shlex.split(str(value))
    if isinstance(value, str):
        return shlex.split(value)
    return [str(value)]


CONFIG_DIR     = _config_dir()
TABLE          = CONFIG["TABLE"]
TAG_TABLE      = CONFIG["TAG_TABLE"]

# タグ絞り込み条件 (プレースホルダ ? にタグ名を渡す)。削除済み行は除く。
TAG_FILTER     = f"deleted_at IS NULL AND EXISTS (SELECT 1 FROM json_each({TABLE}.tags) WHERE value = ?)"

CLIP_COPY_CMD  = _cmd_list(CONFIG["COPY_CMD"])
CLIP_PASTE_CMD = _cmd_list(CONFIG["PASTE_CMD"])
ROFI           = _cmd_list(CONFIG["ROFI"])
ROFI_STRLEN    = CONFIG["ROFI_STRLEN"]

DB_PATH        = CONFIG_DIR / APP_NAME
DB_FILE        = DB_PATH    / CONFIG["DB_FILE"]
NVIM_SNIP      = CONFIG_DIR / CONFIG["NVIM_SNIP_DIR"]
FISH_ABBR      = CONFIG_DIR / CONFIG["FISH_ABBR_FILE"]
SKK_ABBR       = CONFIG_DIR / CONFIG["SKK_ABBR_FILE"]
