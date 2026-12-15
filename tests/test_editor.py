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


def test_editor_initial_values_and_full_save(init_db):
    from textual.widgets import Input, SelectionList, TextArea

    from snip.editor import SnippetEditor
    from snip.models import AbbrFlag

    row_id = _insert(
        init_db, trigger="old", body="old body", memo="old memo",
        abbr=AbbrFlag.POSITION_ANYWHERE.value, tags=["x", "y"], lang="python",
    )

    async def run():
        app = SnippetApp(row_id)
        assert app.row_id == row_id
        async with app.run_test() as pilot:
            # 初期値が各欄に入っている
            assert app.query_one("#snippet-trigger", Input).value == "old"
            assert app.query_one("#snippet-body", TextArea).text == "old body"
            assert app.query_one("#snippet-memo", TextArea).text == "old memo"
            assert app.query_one("#snippet-tags", Input).value == "x,y"
            assert app.query_one("#snippet-lang", Input).value == "python"
            assert app.query_one("#snippet-abbr", SelectionList).selected == [
                AbbrFlag.POSITION_ANYWHERE.value
            ]
            assert app.query_one(SnippetEditor).tags_raw is None
            # マウント時は body にフォーカス
            assert app.focused is not None and app.focused.id == "snippet-body"

            # 全欄を書き換えて保存する
            app.query_one("#snippet-trigger", Input).value = "new"
            app.query_one("#snippet-body", TextArea).text = "new body"
            app.query_one("#snippet-memo", TextArea).text = "new memo"
            app.query_one("#snippet-tags", Input).value = " a, b ,, c "
            app.query_one("#snippet-lang", Input).value = " rust "
            abbr_list = app.query_one("#snippet-abbr", SelectionList)
            abbr_list.deselect_all()
            abbr_list.select(AbbrFlag.SET_CURSOR.value)
            await pilot.click("#save-btn")
            await pilot.pause()
            assert not app.is_running

    asyncio.run(run())
    row = init_db[C.TABLE].get(row_id)
    assert row["trigger"] == "new"
    assert row["body"] == "new body"
    assert row["memo"] == "new memo"
    assert row["tags"] == '["a", "b", "c"]'
    assert row["lang"] == "rust"
    # Set Cursor だけ選んでも SIMPLE が補われる
    assert row["abbr"] == 5


def test_editor_clear_tags_and_lang(init_db):
    from textual.widgets import Input

    row_id = _insert(init_db, tags=["x"], lang="python")

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test() as pilot:
            app.query_one("#snippet-tags", Input).value = ""
            app.query_one("#snippet-lang", Input).value = "  "
            await pilot.click("#save-btn")
            await pilot.pause()

    asyncio.run(run())
    row = init_db[C.TABLE].get(row_id)
    assert row["tags"] == "[]"
    assert row["lang"] is None


def test_editor_broken_tags_edited_are_parsed(init_db):
    from textual.widgets import Input

    row_id = _insert(init_db, tags="not-json")

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test() as pilot:
            # 壊れた tags を編集したら、通常のタグとして解釈される
            app.query_one("#snippet-tags", Input).value = "a, b"
            await pilot.click("#save-btn")
            await pilot.pause()

    asyncio.run(run())
    assert init_db[C.TABLE].get(row_id)["tags"] == '["a", "b"]'


def test_editor_cancel_keeps_row(init_db):
    from textual.widgets import Input

    row_id = _insert(init_db)

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test() as pilot:
            app.query_one("#snippet-trigger", Input).value = "changed"
            await pilot.click("#cancel-btn")
            await pilot.pause()
            assert not app.is_running

    asyncio.run(run())
    assert init_db[C.TABLE].get(row_id)["trigger"] == "t"


def test_editor_focus_bindings(init_db):
    row_id = _insert(init_db)

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test() as pilot:
            for key, widget_id in [
                ("alt+t", "snippet-trigger"),
                ("alt+b", "snippet-body"),
                ("alt+m", "snippet-memo"),
                ("alt+g", "snippet-tags"),
                ("alt+a", "snippet-abbr"),
                ("alt+l", "snippet-lang"),
            ]:
                await pilot.press(key)
                await pilot.pause()
                assert app.focused is not None and app.focused.id == widget_id, key

    asyncio.run(run())


def test_editor_alt_s_saves_and_alt_c_cancels(init_db):
    from textual.widgets import Input

    row_id = _insert(init_db)

    async def run_save():
        app = SnippetApp(row_id)
        async with app.run_test() as pilot:
            app.query_one("#snippet-trigger", Input).value = "saved"
            await pilot.press("alt+s")
            await pilot.pause()
            assert not app.is_running

    asyncio.run(run_save())
    assert init_db[C.TABLE].get(row_id)["trigger"] == "saved"

    async def run_cancel():
        app = SnippetApp(row_id)
        async with app.run_test() as pilot:
            app.query_one("#snippet-trigger", Input).value = "discarded"
            await pilot.press("alt+c")
            await pilot.pause()
            assert not app.is_running

    asyncio.run(run_cancel())
    assert init_db[C.TABLE].get(row_id)["trigger"] == "saved"


def test_editor_empty_row_initial_values(init_db):
    from textual.widgets import Input, SelectionList, TextArea

    row_id = _insert(init_db, trigger="", body="", memo="", abbr=0, tags=[], lang=None)

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test():
            assert app.query_one("#snippet-trigger", Input).value == ""
            assert app.query_one("#snippet-body", TextArea).text == ""
            assert app.query_one("#snippet-memo", TextArea).text == ""
            assert app.query_one("#snippet-tags", Input).value == ""
            assert app.query_one("#snippet-lang", Input).value == ""
            assert app.query_one("#snippet-abbr", SelectionList).selected == []

    asyncio.run(run())


def test_editor_abbr_initial_selection(init_db):
    from textual.widgets import SelectionList

    from snip.models import AbbrFlag

    row_id = _insert(
        init_db, abbr=AbbrFlag.SIMPLE.value | AbbrFlag.SET_CURSOR.value
    )

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test():
            assert app.query_one("#snippet-abbr", SelectionList).selected == [
                AbbrFlag.SIMPLE.value,
                AbbrFlag.SET_CURSOR.value,
            ]

    asyncio.run(run())


def test_editor_non_string_broken_tags_shown_empty(init_db):
    from textual.widgets import Input

    # tags 列に文字列でない値(BLOB)が入っていても落ちず、空欄で開く
    row_id = _insert(init_db, tags=b"\x00\x01")

    async def run():
        app = SnippetApp(row_id)
        async with app.run_test():
            assert app.query_one("#snippet-tags", Input).value == ""

    asyncio.run(run())
