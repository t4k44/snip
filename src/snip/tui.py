import typer
from pyutils.logger import setup_logger

import snip.constants as C
from snip.utils import body_remove_input_place, find_row, get_db, increment_rate, parse_tags, resolve_lang

app = typer.Typer(help="tui用低レベルコマンド")
logger = setup_logger(__name__)


def _one_line(text: str) -> str:
    """TSVの列がずれないよう、タブと改行を空白に潰す"""
    return " ".join((text or "").replace("\t", " ").splitlines())


@app.command("list")
def list_snippets(tag: str = typer.Argument("fish")):
    """fzfに渡すためのタブ区切り一覧を出力"""
    lines = []

    with get_db() as db:
        logger.debug(f"tag: {tag}")
        known_langs = [t["name"] for t in db[C.TAG_TABLE].rows]
        for row in db[C.TABLE].rows_where(C.TAG_FILTER, [tag], order_by="rate DESC, id DESC"):
            body = "⏎ ".join(body_remove_input_place(row).replace("\t", " ").splitlines())
            tags = parse_tags(row["tags"])
            # 5列目はプレビュー用の言語。lang 列を優先し、無ければ既知の言語タグから探す。
            lngm = resolve_lang(row, known_langs)

            lines.append(f'{row["id"]}\t{_one_line(row["trigger"])}\t{body}\t[tags: {",".join(tags)}]\t{lngm}')

    if lines:
        print("\n".join(lines))


@app.command()
def preview(id: int, color: bool = typer.Option(False, "--color", help="本文を言語に合わせて色付けする")):
    """指定IDのスニペットのプレビューを表示"""
    logger.debug(f"id: {id}")
    with get_db() as db:
        row = find_row(db, id)
        if row is None:
            return
        known_langs = [t["name"] for t in db[C.TAG_TABLE].rows]
        lang = resolve_lang(row, known_langs)
        body = body_remove_input_place(row)
        memo = row.get("memo") or ""
        footer = f"{row.get('tags') or ''} (id: {row.get('id')})"

    if color and lang != "txt":
        try:
            from rich.console import Console
            from rich.syntax import Syntax
            Console(force_terminal=True).print(
                Syntax(body, lang, theme="ansi_dark", word_wrap=True))
        except Exception:
            print(body)
    else:
        print(body)
    print("---")
    print(memo)
    print("---")
    print(footer)


@app.command()
def get(id: int):
    """指定IDのスニペット本文を出力(使用回数カウントアップ)"""
    logger.debug(f"id: {id}")
    with get_db() as db:
        row = find_row(db, id)
        if row is None:
            raise typer.Exit(code=1)

        increment_rate(db, row["id"])
        body = body_remove_input_place(row)

    print(body)


@app.command()
def edit(id: int):
    """TUIエディタで編集"""
    from snip.editor import SnippetApp
    logger.debug(f"Calling edit function: id={id}")

    with get_db() as db:
        if find_row(db, id) is None:
            typer.echo(f"[ERROR] id={id} は存在しません", err=True)
            raise typer.Exit(code=1)

    try:
        SnippetApp(id).run()
    except Exception as e:
        logger.error(f"Error in edit command: {e}")
        raise typer.Exit(code=1) from e
