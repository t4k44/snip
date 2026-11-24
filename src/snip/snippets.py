import json
import sys
from collections import Counter
from datetime import datetime
from typing import Annotated

import typer
from pyutils.logger import setup_logger

import snip.constants as C
from snip.models import AbbrFlag
from snip.utils import find_row, get_db, parse_tags, warn

logger = setup_logger(__name__)
app = typer.Typer()

# add/editで共通するオプションを定義
CommonTags = Annotated[str | None, typer.Option("--tags", "-t", help="tags split ','")]
CommonMemo = Annotated[str | None, typer.Option("--memo", "-m", help="description")]
CommonMode = Annotated[str | None, typer.Option("--mode", "-M",
                                                help="nvim mode  t:ON / fmta:TabStop / raw:raw (空文字で解除)")]
CommonMark = Annotated[str | None, typer.Option("--csr-mark", "--csr_mark", "-C",
                                                help="カーソル位置指定マーク設定 (空文字で解除)")]
CommonLang = Annotated[str | None, typer.Option("--lang", "-l",
                                                help="プレビュー色付け用の言語 (空文字で解除)")]

# フラグ類 (未指定=None, 明示的にOFFも可能)
Abbr = Annotated[bool | None, typer.Option("--abbr/--no-abbr",         "-a", help="fish abbrを有効")]
Pos  = Annotated[bool | None, typer.Option("--position/--no-position", "-p", help="fish abbr Anywhereを有効")]
Csr  = Annotated[bool | None, typer.Option("--cursor/--no-cursor",     "-c", help="fish abbr カーソル位置指定を有効")]

MODES = ("t", "fmta", "raw")


def _split_tags(tags: str | None) -> list[str] | None:
    if tags is None:
        return None
    return [t.strip() for t in tags.split(",") if t.strip()]


def _abbr_value(f_abbr: bool | None, f_position: bool | None, f_cursor: bool | None,
                current: int = 0) -> int | None:
    """フラグ指定を現在のabbr値に反映する。全て未指定なら None(=変更しない)。

    指定されたビットだけを変更し、他は保持する。
    --no-abbr のときだけ全体を 0 にする(position/cursor は abbr 前提のため)。
    """
    if f_abbr is None and f_position is None and f_cursor is None:
        return None
    if f_abbr is False:
        return 0

    value = AbbrFlag(current or 0)
    if f_position is True:  value |= AbbrFlag.POSITION_ANYWHERE
    if f_position is False: value &= ~AbbrFlag.POSITION_ANYWHERE
    if f_cursor is True:    value |= AbbrFlag.SET_CURSOR
    if f_cursor is False:   value &= ~AbbrFlag.SET_CURSOR
    if f_abbr or value & (AbbrFlag.POSITION_ANYWHERE | AbbrFlag.SET_CURSOR):
        value |= AbbrFlag.SIMPLE   # Position/Cursor は abbr 有効が前提
    return int(value)


def _drop_none(params: dict) -> dict:
    return {k: v for k, v in params.items() if v is not None}


def _validate_mode(mode: str | None) -> str | None:
    """mode を検証する。空文字は解除(None)として扱う。"""
    if mode is None or mode == "":
        return None
    if mode not in MODES:
        typer.echo(f"[ERROR] mode は {'/'.join(MODES)} のいずれかです: {mode}", err=True)
        raise typer.Exit(code=2)
    return mode


def _strip_one_newline(text: str) -> str:
    """stdin 由来の末尾改行を1つだけ落とす(本文の空白は保持する)"""
    if text.endswith("\n"):
        text = text[:-1]
        if text.endswith("\r"):
            text = text[:-1]
    return text


def _warn_duplicate_trigger(db, trigger, exclude_id=None):
    rows = db[C.TABLE].rows_where(
        "deleted_at IS NULL AND trigger = ?", [trigger], select="id")
    ids = [r["id"] for r in rows if r["id"] != exclude_id]
    if ids:
        warn(f"trigger '{trigger}' は既に登録されています (id: {', '.join(map(str, ids))})")


@app.command()
@app.command(name="a", hidden=True)
def add(
    trigger:       Annotated[str | None,       typer.Argument(help="abbr trigger")] = None,
    body:          Annotated[list[str] | None, typer.Argument(help="abbr body")] = None,
    tags:          CommonTags = "fish",
    memo:          CommonMemo = "",
    mode:          CommonMode = None,
    f_abbr:        Abbr       = None,
    f_position:    Pos        = None,
    f_cursor:      Csr        = None,
    fish_cur_mark: CommonMark = None,
    lang:          CommonLang = None,
):
    """(a) 新しいスニペットを追加"""
    body_text = " ".join(body) if body else None
    if body_text is None and not sys.stdin.isatty():
        logger.debug("reading body from stdin...")
        body_text = _strip_one_newline(sys.stdin.read())

    if not trigger or not trigger.strip():
        typer.echo("[ERROR] trigger が必要です", err=True)
        raise typer.Exit(code=2)
    if not body_text:
        typer.echo("[ERROR] body が必要です", err=True)
        raise typer.Exit(code=2)

    params = _drop_none({
        "trigger":       trigger,
        "body":          body_text,
        "tags":          _split_tags(tags),
        "memo":          memo,
        "mode":          _validate_mode(mode),
        "abbr":          _abbr_value(f_abbr, f_position, f_cursor),
        "fish_cur_mark": fish_cur_mark or None,
        "lang":          lang or None,
    })
    logger.debug(f"insert keys: {sorted(params)}")

    with get_db() as db:
        _warn_duplicate_trigger(db, trigger)
        table = db[C.TABLE]
        table.insert(params)
        ret = table.get(table.last_pk)
        typer.echo(f"DONE {ret['id']} : {ret['trigger']}")


@app.command()
@app.command(name="e", hidden=True)
def edit(
    id:            int,
    trigger:       Annotated[str | None, typer.Option("--trigger", "-T")] = None,
    body:          Annotated[str | None, typer.Option("--body",    "-b", help="'-' で標準入力から読む")] = None,
    tags:          CommonTags = None,
    memo:          CommonMemo = None,
    mode:          CommonMode = None,
    f_abbr:        Abbr       = None,
    f_position:    Pos        = None,
    f_cursor:      Csr        = None,
    fish_cur_mark: CommonMark = None,
    lang:          CommonLang = None,
):
    """(e) 既存のスニペットを編集"""
    if body == "-":
        body = _strip_one_newline(sys.stdin.read())
    if trigger is not None and not trigger.strip():
        typer.echo("[ERROR] trigger は空にできません", err=True)
        raise typer.Exit(code=2)
    if body is not None and body == "":
        typer.echo("[ERROR] body は空にできません", err=True)
        raise typer.Exit(code=2)

    with get_db() as db:
        current = find_row(db, id)
        if current is None:
            typer.echo(f"[ERROR] id={id} は存在しません", err=True)
            raise typer.Exit(code=1)

        params = _drop_none({
            "trigger":       trigger,
            "body":          body,
            "tags":          _split_tags(tags),
            "memo":          memo,
            "abbr":          _abbr_value(f_abbr, f_position, f_cursor,
                                         current=current.get("abbr") or 0),
        })
        # mode / fish_cur_mark は空文字で解除できるよう、None と区別して扱う
        if mode is not None:
            params["mode"] = _validate_mode(mode)
        if fish_cur_mark is not None:
            params["fish_cur_mark"] = fish_cur_mark or None
        if lang is not None:
            params["lang"] = lang or None
        logger.debug(f"update keys: {sorted(params)}")

        if trigger is not None:
            _warn_duplicate_trigger(db, trigger, exclude_id=id)
        if params:
            db[C.TABLE].update(id, params)
        ret = db[C.TABLE].get(id)
        typer.echo(f"UPDATE {ret['id']} : {ret['trigger']}")


@app.command()
@app.command(name="d", hidden=True)
def delete(id: int):
    """(d) スニペットを削除します(deleted_at を立てる論理削除。restore で戻せます)"""
    with get_db() as db:
        ret = find_row(db, id)
        if ret is None:
            typer.echo(f"[ERROR] id={id} は存在しません", err=True)
            raise typer.Exit(code=1)

        db[C.TABLE].update(id, {"deleted_at": datetime.now().isoformat(timespec="seconds")})
        typer.echo("DELETED:")
        typer.echo(json.dumps(ret, ensure_ascii=False))


@app.command()
def restore(id: int):
    """削除したスニペットを戻す"""
    with get_db() as db:
        ret = find_row(db, id, include_deleted=True)
        if ret is None:
            typer.echo(f"[ERROR] id={id} は存在しません", err=True)
            raise typer.Exit(code=1)
        if not ret.get("deleted_at"):
            typer.echo(f"[ERROR] id={id} は削除されていません", err=True)
            raise typer.Exit(code=1)

        db[C.TABLE].update(id, {"deleted_at": None})
        typer.echo(f"RESTORED {ret['id']} : {ret['trigger']}")


@app.command()
def doctor():
    """DB の点検: 不正な tags、空の trigger/body、重複 trigger、削除済み件数"""
    problems = []
    with get_db() as db:
        rows = list(db[C.TABLE].rows)
        active = [r for r in rows if not r.get("deleted_at")]

        for row in active:
            try:
                parse_tags(row.get("tags"), strict=True)
            except ValueError:
                problems.append(f"id={row['id']}: tags が不正です: {row.get('tags')!r}")
            if not (row.get("trigger") or "").strip():
                problems.append(f"id={row['id']}: trigger が空です")
            if not (row.get("body") or ""):
                problems.append(f"id={row['id']}: body が空です")
            if row.get("mode") and row["mode"] not in MODES:
                problems.append(f"id={row['id']}: mode が不正です: {row['mode']!r}")

        for trigger, count in Counter(r.get("trigger") for r in active).items():
            if trigger and count > 1:
                problems.append(f"trigger '{trigger}' が {count} 件あります")

        deleted = len(rows) - len(active)

    for problem in problems:
        typer.echo(f"[WARN] {problem}")
    typer.echo(f"active: {len(active)}, deleted: {deleted}, problems: {len(problems)}")


@app.command()
def purge(
    id:  Annotated[int | None, typer.Argument(help="完全削除するID (省略時は削除済み全件)")] = None,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="確認なしで実行")] = False,
):
    """論理削除したスニペットを完全に削除する"""
    with get_db() as db:
        if id is not None:
            row = find_row(db, id, include_deleted=True)
            if row is None:
                typer.echo(f"[ERROR] id={id} は存在しません", err=True)
                raise typer.Exit(code=1)
            if not row.get("deleted_at"):
                typer.echo(f"[ERROR] id={id} は削除されていません (先に snip delete してください)", err=True)
                raise typer.Exit(code=1)
            targets = [row]
        else:
            targets = list(db[C.TABLE].rows_where("deleted_at IS NOT NULL", order_by="id"))

        if not targets:
            typer.echo("削除済みのスニペットはありません")
            return

        if not yes:
            names = ", ".join(f"{r['id']}:{r['trigger']}" for r in targets)
            typer.confirm(f"{len(targets)} 件を完全に削除しますか? ({names})", abort=True)

        for row in targets:
            db[C.TABLE].delete(row["id"])
        typer.echo(f"PURGED {len(targets)} 件")
