import subprocess

import typer
from pyutils.logger import setup_logger

import snip.constants as C
from snip.utils import body_remove_input_place, find_row, get_db, increment_rate

app = typer.Typer(help="Rofi等を起動し、スニペットを選択＆ペースト")
logger = setup_logger(__name__)


def _one_line(text) -> str:
    """rofi の行が崩れないよう、タブと改行を空白に潰す"""
    return " ".join(str(text or "").replace("\t", " ").splitlines())


@app.command()
def pop(tag: str = typer.Argument("name")):
    """rofi等のGUIを起動する"""

    query = f"""
        SELECT
            id, trigger, tags,
            replace(substr(body, 1, ?), char(10), '⏎ ') AS body,
            replace(substr(memo, 1, ?), char(10), '⏎ ') AS memo
        FROM {C.TABLE}
        WHERE {C.TAG_FILTER}
        ORDER BY rate DESC, id DESC
    """

    # rofi を開いている間は DB 接続を保持しない
    with get_db() as db:
        rows = list(db.query(query, [C.ROFI_STRLEN, C.ROFI_STRLEN, tag]))

    offered_ids = {int(row["id"]) for row in rows}
    lines = [f"{_one_line(row['trigger'])}\t / \t{_one_line(row['body'])}"
             f"\t{_one_line(row['memo'])}\t{_one_line(row['tags'])}\t{int(row['id']):04d}"
             for row in rows]

    try:
        choice = subprocess.run(C.ROFI, input="\n".join(lines), stdout=subprocess.PIPE, text=True)
        if choice.returncode != 0:
            return

        # 末尾のタブ区切りフィールドが ID。提示していない ID は受け付けない
        # (rofi はリストに無い文字列も入力できるため)。
        fields = choice.stdout.rstrip("\n").split("\t")
        try:
            row_id = int(fields[-1])
        except (ValueError, IndexError):
            logger.error("invalid rofi output: %s", choice.stdout)
            return
        if row_id not in offered_ids:
            logger.error("rofi output id not offered: %s", row_id)
            return

        with get_db() as db:
            target = find_row(db, row_id)
            if target is None:
                return
            body = body_remove_input_place(target)

            subprocess.run(C.CLIP_COPY_CMD + [body], check=True)
            subprocess.run(C.CLIP_PASTE_CMD, check=True)
            # 使用回数はコピー＆ペースト成功後に数える
            increment_rate(db, target["id"])
            logger.debug("DONE id=%s", target["id"])

    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        logger.error("command failed: %s", e)
        raise typer.Exit(code=1) from e


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context):
    """
    サブコマンドが指定されていない場合に実行される処理
    """
    if ctx.invoked_subcommand is None:
        pop(tag="name")
