import json
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from pyutils.db import get_db as get_raw_db
from sqlite_utils.db import NotFoundError

import snip.constants as C
from snip.models import DEFAULT_CURSOR_MARK, PLACEHOLDER_RE, AbbrFlag

DEFAULT_NVIM_TAGS = ["all", "gitcommit", "python", "sh", "sql", "text"]

# 正規スキーマ: 列名 -> (型, 既定値)
SCHEMA = {
    "id":            (int, None),
    "trigger":       (str, ""),
    "body":          (str, ""),
    "memo":          (str, ""),
    "abbr":          (int, 0),
    "tags":          (str, "[]"),
    "mode":          (str, None),
    "rate":          (int, 0),
    "fish_cur_mark": (str, None),
    "deleted_at":    (str, None),
    "lang":          (str, None),
}


@contextmanager
def get_db():
    """DB_PATHを固定してsqlite_utilsの接続を取得するラップ関数"""
    with get_raw_db(C.DB_FILE) as db:
        ensure_schema(db)
        yield db


def ensure_schema(db):
    """テーブルが無ければ正規スキーマで作成し、既存テーブルには不足列を補う"""
    if C.TABLE not in db.table_names():
        db[C.TABLE].create(
            {name: col_type for name, (col_type, _default) in SCHEMA.items()},
            pk="id",
            not_null={"rate"},
            defaults={name: default for name, (_t, default) in SCHEMA.items() if default is not None},
        )
    else:
        existing = {c.name for c in db[C.TABLE].columns}
        for name, (col_type, default) in SCHEMA.items():
            if name not in existing:
                if name == "rate":
                    db[C.TABLE].add_column(name, col_type, not_null_default=0)
                elif default is not None:
                    db[C.TABLE].add_column(name, col_type, not_null_default=default)
                else:
                    db[C.TABLE].add_column(name, col_type)

    if C.TAG_TABLE not in db.table_names():
        db[C.TAG_TABLE].create({"name": str}, pk="name")
        db[C.TAG_TABLE].insert_all({"name": n} for n in DEFAULT_NVIM_TAGS)


def find_row(db, row_id, include_deleted=False):
    """IDで1行取得。存在しない、または削除済みなら None"""
    try:
        row = db[C.TABLE].get(row_id)
    except NotFoundError:
        return None
    if row.get("deleted_at") and not include_deleted:
        return None
    return row


def parse_tags(value, strict=False):
    """tags 列(JSON文字列またはリスト)を文字列リストにする。

    不正な場合は strict なら ValueError、そうでなければ空リスト。
    """
    try:
        if value is None or value == "":
            return []
        tags = json.loads(value) if isinstance(value, str) else value
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            raise ValueError(f"tags is not a list of str: {value!r}")
        return tags
    except (json.JSONDecodeError, TypeError, ValueError):
        if strict:
            raise
        return []


def body_remove_input_place(row):
    """
    bodyのカーソル位置指定用記号を除去する。

    <数字> は fmta のタブストップなので fmta のときだけ除去する。
    カーソルマークは最初に現れる1個だけ除去し、残りはリテラルとして残す。
    """
    body = row.get("body") or ""
    if row.get("mode") == "fmta":
        body = PLACEHOLDER_RE.sub("", body)

    if row.get("abbr") and AbbrFlag.SET_CURSOR in AbbrFlag(row["abbr"]):
        mark = row.get("fish_cur_mark") or DEFAULT_CURSOR_MARK
        body = body.replace(mark, "", 1)

    return body


def increment_rate(db, row_id):
    """使用回数を原子的に加算する"""
    db.execute(
        f"UPDATE {C.TABLE} SET rate = COALESCE(rate, 0) + 1 WHERE id = ?",
        [row_id],
    )
    db.conn.commit()


def warn(message):
    print(f"[WARN] {message}", file=sys.stderr)


def atomic_write(path: Path, text: str):
    """一時ファイルに書いてから rename する(途中失敗で壊れたファイルを残さない)"""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="UTF-8") as f:
            f.write(text)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def resolve_lang(row, known_langs=None):
    """プレビュー用の言語を決める。

    明示された lang 列を最優先し、無ければ tags の中から既知の言語タグ
    (既定は nvim 用タグテーブル相当)を探す。どちらも無ければ "txt"。
    """
    lang = (row.get("lang") or "").strip()
    if not lang:
        known = set(known_langs) if known_langs is not None else set(DEFAULT_NVIM_TAGS)
        known -= {"all", "text", "name"}
        lang = next((t for t in parse_tags(row.get("tags")) if t in known), "txt")
    return "vim" if lang == "nvim" else lang
