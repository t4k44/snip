import asyncio

import snip.constants as C
from snip.editor import SnippetApp


def _insert(db, **kw):
    row = {"trigger": "t", "body": "b", "memo": "", "abbr": 0, "tags": ["x"]}
    row.update(kw)
    db[C.TABLE].insert(row, pk="id")
    return list(db[C.TABLE].rows)[-1]["id"]


def test_editor_save(init_db):
    row_id = _insert(init_db)

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test() as pilot:
            await pilot.click("#save-btn")
            await pilot.pause()

    asyncio.run(run())
    row = init_db[C.TABLE].get(row_id)
    assert row["trigger"] == "t"
    assert row["body"] == "b"


def test_editor_keeps_broken_tags(init_db):
    # tags の JSON が壊れていても、保存で静かに消えない
    row_id = _insert(init_db, tags="not-json")

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test() as pilot:
            await pilot.click("#save-btn")
            await pilot.pause()

    asyncio.run(run())
    assert init_db[C.TABLE].get(row_id)["tags"] == "not-json"


def test_editor_save_missing_row_keeps_app_open(init_db):
    row_id = _insert(init_db)

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test() as pilot:
            # 編集中に削除された状況を作る
            init_db[C.TABLE].delete(row_id)
            await pilot.click("#save-btn")
            await pilot.pause()
            # 保存失敗でもアプリは閉じていない
            assert app.is_running

    asyncio.run(run())
