import re
import shlex
from collections import Counter

import typer
from pyutils.logger import setup_logger
from rich.console import Console
from rich.markup import escape
from rich.table import Table

import snip.constants as C
from snip.models import PLACEHOLDER_RE, AbbrFlag
from snip.utils import atomic_write, body_remove_input_place, get_db, warn

app = typer.Typer(help="(l) スニペットの一覧表示、各種アプリケーション用ファイル出力")
logger = setup_logger(__name__)

# nvim のファイル名(<tag>.lua)として安全なタグ名
TAG_NAME_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]*$")


def _warn_duplicates(triggers, context):
    for trigger, count in Counter(triggers).items():
        if count > 1:
            warn(f"{context}: trigger '{trigger}' が {count} 件あります")


@app.command()
@app.command(name="cs", hidden=True)
def cheat_sheet(tag: str):
    """登録済みabbr表示"""
    with get_db() as db:
        table = Table(title=escape(tag))
        table.add_column("abbr")
        table.add_column("cmd")
        table.add_column("memo")

        for row in db[C.TABLE].rows_where(C.TAG_FILTER, [tag], order_by="trigger", select="trigger, body, memo"):
            table.add_row(escape(row["trigger"] or ""), escape(row["body"] or ""), escape(row["memo"] or ""))

    Console().print(table)


@app.command()
def fish():
    """fish用abbr出力"""
    cmds = []
    triggers = []
    with get_db() as db:
        rows = db[C.TABLE].rows_where(
            "deleted_at IS NULL AND abbr & 1 = 1",
            order_by="trigger, id",
            select="id, trigger, body, abbr, mode, fish_cur_mark",
        )
        for row in rows:
            if not (row["trigger"] or "").strip() or not (row["body"] or ""):
                warn(f"fish: id={row['id']} は trigger/body が空のため除外しました")
                continue
            triggers.append(row["trigger"])
            flags = AbbrFlag(row["abbr"])
            parts = ["abbr", "--add"]

            if AbbrFlag.POSITION_ANYWHERE in flags:
                parts += ["--position", "anywhere"]

            if AbbrFlag.SET_CURSOR in flags:
                if row["fish_cur_mark"]:
                    parts += [f"--set-cursor={row['fish_cur_mark']}"]
                else:
                    parts += ["--set-cursor"]

            body = row["body"] or ""
            if row.get("mode") == "fmta":
                body = PLACEHOLDER_RE.sub("", body)
            parts += ["--", row["trigger"], body]
            cmds.append(" ".join(shlex.quote(p) for p in parts))  # 各引数をシェル安全にクォートして連結

    _warn_duplicates(triggers, "fish")
    text = "\n".join(cmds) + "\n" if cmds else "# snip: no abbr registered\n"
    try:
        atomic_write(C.FISH_ABBR, text)
    except OSError as e:
        typer.echo(f"[ERROR] 一括登録失敗: {e}", err=True)
        raise typer.Exit(code=1) from e
    if not cmds:
        print("登録対象なし")


@app.command()
def skk():
    """SKKの辞書形式でスニペットを自動生成"""
    entries = {}   # trigger -> [候補, ...] (同一triggerは1行にまとめる)
    with get_db() as db:
        for row in db[C.TABLE].rows_where(C.TAG_FILTER, ["skk"], order_by="trigger, id"):
            trigger = row["trigger"] or ""
            body = body_remove_input_place(row)
            if not (row.get("abbr") and AbbrFlag.SET_CURSOR in AbbrFlag(row["abbr"])):
                # SKK辞書にカーソルマークは不要なので、abbr無効でも最初の1個は除去する
                body = body.replace(row.get("fish_cur_mark") or "%", "", 1)
            if not trigger.strip() or not body:
                warn(f"skk: id={row['id']} は trigger/body が空のため除外しました")
                continue
            if any(ch in trigger for ch in " /\n") or "/" in body or "\n" in body:
                warn(f"skk: id={row['id']} は '/' や改行を含むため除外しました")
                continue
            entries.setdefault(trigger, []).append(body)

    lines = [f"{trigger} /{'/'.join(bodies)}/\n" for trigger, bodies in entries.items()]
    try:
        atomic_write(
            C.SKK_ABBR,
            ";; okuri-ari entries.\n;; okuri-nasi entries.\n" + "".join(lines),
        )
    except OSError as e:
        typer.echo(f"[ERROR] SKK辞書の書き込み失敗: {e}", err=True)
        raise typer.Exit(code=1) from e


def _lua_str(s: str) -> str:
    """Luaの文字列リテラルに変換"""
    out = []
    for ch in s:
        match ch:
            case "\\": out.append("\\\\")
            case '"':  out.append('\\"')
            case "\n": out.append("\\n")
            case "\r": out.append("\\r")
            case "\t": out.append("\\t")
            case _ if ord(ch) < 0x20:
                out.append(f"\\{ord(ch):03d}")
            case _:
                out.append(ch)
    return '"' + "".join(out) + '"'


def _lua_long_str(body: str) -> str:
    """Luaの長括弧文字列に変換。本文中の閉じ括弧と衝突しないレベルを選ぶ"""
    eq = "=="
    while f"]{eq}]" in body:
        eq += "="
    # 長括弧文字列は直後の改行1つが無視されるため、先頭改行は1つ余分に付ける
    prefix = "\n" if body.startswith("\n") else ""
    return f"[{eq}[{prefix}{body}]{eq}]"


@app.command()
def nvim():
    """NeovimのLuaSnip形式でスニペットを自動生成"""
    C.NVIM_SNIP.mkdir(parents=True, exist_ok=True)
    with get_db() as db:
        tag_names = [t["name"] for t in db[C.TAG_TABLE].rows]

        # 生成対象外の .lua が残っていたら警告する(削除はしない)
        expected = {f"{name}.lua" for name in tag_names}
        for path in sorted(C.NVIM_SNIP.glob("*.lua")):
            if path.name not in expected:
                warn(f"nvim: {path.name} は生成対象外です(古いファイルが残っています)")

        for tag in tag_names:
            if not TAG_NAME_RE.match(tag):
                warn(f"nvim: タグ名 '{tag}' はファイル名に使えないため除外しました")
                continue
            rows = db[C.TABLE].rows_where(
                f"{C.TAG_FILTER} AND mode IS NOT NULL", [tag], order_by="trigger, id")

            snip = []
            triggers = []
            for row in rows:
                if not (row["trigger"] or "").strip() or not (row["body"] or ""):
                    warn(f"nvim({tag}): id={row['id']} は trigger/body が空のため除外しました")
                    continue
                trig = _lua_str(row["trigger"] or "")
                body = row["body"] or ""
                match row["mode"]:
                    case "fmta":
                        # fish abbr 用のカーソルマークだけを除去する(% はリテラルとして残す)
                        if row.get("abbr") and AbbrFlag.SET_CURSOR in AbbrFlag(row["abbr"]):
                            mark = row.get("fish_cur_mark") or "%"
                            body = body.replace(mark, "", 1)
                        maxn  = max((int(m) for m in re.findall(r"<(\d+)>", body)), default=0)
                        nodes = ", ".join(f"i({n})" for n in range(1, maxn + 1))
                        snip.append(f"  s({trig}, fmta({_lua_long_str(body)}, {{ {nodes} }})),\n")
                    case "raw":
                        snip.append(f"  s({trig}, {{{body}}}),\n")
                    case "t":
                        lines = ", ".join(_lua_str(line) for line in body.split("\n"))
                        snip.append(f"  s({trig}, t({{{lines}}})),\n")
                    case _:
                        warn(f"nvim({tag}): id={row['id']} の mode '{row['mode']}' は不明なため除外しました")
                        continue
                triggers.append(row["trigger"])

            _warn_duplicates(triggers, f"nvim({tag})")
            text = (
                'local fmta = require("luasnip.extras.fmt").fmta\n'
                "return {\n"
                + "".join(snip)
                + "}\n"
            )
            try:
                atomic_write(C.NVIM_SNIP / f"{tag}.lua", text)
            except OSError as e:
                typer.echo(f"[ERROR] {tag}.lua の書き込み失敗: {e}", err=True)
                raise typer.Exit(code=1) from e


@app.command()
def tags():
    """nvim用タグ(tagsテーブル)の一覧"""
    with get_db() as db:
        for row in db[C.TAG_TABLE].rows_where(order_by="name"):
            print(row["name"])


@app.command(name="tag-add")
def tag_add(name: str):
    """nvim用タグを追加する(<name>.lua が生成対象になる)"""
    if not TAG_NAME_RE.match(name):
        typer.echo(f"[ERROR] タグ名に使えない文字が含まれています: {name}", err=True)
        raise typer.Exit(code=2)
    with get_db() as db:
        if db[C.TAG_TABLE].count_where("name = ?", [name]):
            typer.echo(f"[ERROR] タグ '{name}' は既にあります", err=True)
            raise typer.Exit(code=1)
        db[C.TAG_TABLE].insert({"name": name}, pk="name")
    typer.echo(f"ADDED {name}")


@app.command(name="tag-delete")
def tag_delete(name: str):
    """nvim用タグを削除する(生成済みファイルは残るので手で消す)"""
    with get_db() as db:
        if not db[C.TAG_TABLE].count_where("name = ?", [name]):
            typer.echo(f"[ERROR] タグ '{name}' はありません", err=True)
            raise typer.Exit(code=1)
        db[C.TAG_TABLE].delete(name)
    typer.echo(f"DELETED {name}")
    stale = C.NVIM_SNIP / f"{name}.lua"
    if stale.exists():
        warn(f"{stale} が残っています。不要なら手で削除してください")
