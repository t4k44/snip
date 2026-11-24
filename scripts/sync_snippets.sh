#!/usr/bin/env bash
set -euo pipefail

DB="${XDG_CONFIG_HOME:-$HOME/.config}/snip/snippets.db"
TAB="snippets"

# snip 側で一度起動してスキーマができていることが前提。
# 無い状態で insert すると body 列だけのテーブルができて壊れるため、先に確認する。
if [[ ! -f "$DB" ]] || ! sqlite3 "$DB" "SELECT trigger FROM $TAB LIMIT 0" 2>/dev/null; then
  echo "error: $DB に $TAB テーブルがありません。先に snip を一度起動してください" >&2
  exit 1
fi

# 1. CopyQ から JSON 形式で全アイテムを取得
# CopyQアイテムをJSON文字列で取得
ITEMS_JSON=$(copyq tab snippets eval -- '
var n = size();
print("[");
for (var i = 0; i < n; ++i) {
    var body = String(read(i))
        .replace(/\\/g, "\\\\")     // バックスラッシュ
        .replace(/"/g, "\\\"")      // ダブルクォート
        .replace(/\r/g, "\\r")      // CR
        .replace(/\n/g, "\\n")      // LF
        .replace(/\t/g, "\\t")      // TAB
        .replace(/[\u0000-\u001F]/g, function(c) {
            return "\\u" + ("000" + c.charCodeAt(0).toString(16)).slice(-4);
        });
    print("{ \"body\": \"" + body + "\" }");
    if (i < n - 1) print(",");
}
print("]\n");')

# 2. SQLite に登録
# 今回入れた行だけを後で埋めるため、現在の最大 id を控えておく
MAX_ID=$(sqlite3 "$DB" "SELECT COALESCE(MAX(id), 0) FROM $TAB")
printf '%s\n' "$ITEMS_JSON" | sqlite-utils insert "$DB" "$TAB" -

# ブランクの埋め(今回入れた行だけ。既存の trigger 空行は触らない)
sqlite3 "$DB" <<SQL
  UPDATE $TAB
  SET trigger = 'memo', memo = '', tags = '["copyq"]'
  WHERE id > $MAX_ID AND trigger = '';
SQL

# 3. タブを初期化
copyq removetab snippets
