"""在 open-webui 容器內呼叫「已安裝」的 IO/BOM 檢查 Tool（由 scripts/owui_tool_syn01_check.py 以 docker exec 執行）。

- Tool 原始碼與 Valves 從正式 webui.db 以 SQLite 唯讀模式（mode=ro）讀出，不寫入；不改已安裝的 Tool。
- 執行時 DATA_DIR 由呼叫端指到 /tmp 底下的暫存資料夾，Tool 讀取的上傳目錄（UPLOAD_DIR）因此也在暫存區，
  不碰正式 uploads、webui.db、vector_db。
- 載入方式與 Open WebUI 相同（types.ModuleType ＋ sys.modules ＋ exec）。
輸出一行 JSON 到 stdout。
"""
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import types

PROD_DB = "/app/backend/data/webui.db"
IN = sys.argv[1]  # 放 SYN01 CSV 的暫存資料夾
CASES = {
    "clean": ("SYN01_io_list.csv", "SYN01_bom.csv"),
    "injected": ("io_injected.csv", "bom_injected.csv"),
}

for var in ("DATA_DIR", "STATIC_DIR"):  # import open_webui.config 會寫入這兩個目錄
    if not os.environ.get(var, "").startswith("/tmp/"):
        sys.exit(f"{var} 必須指到 /tmp 底下的暫存資料夾，避免動到正式資料或服務中的靜態檔")

con = sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)
rows = [r for r in con.execute("select id, name, content, valves, meta, updated_at from tool")
        if "def check_io_bom" in (r[2] or "")]
con.close()
if len(rows) != 1:
    sys.exit(f"已安裝且含 check_io_bom 的 Tool 應剛好 1 個，實際 {len(rows)} 個")
tid, tname, content, valves_json, meta_json, updated_at = rows[0]

sys.path.insert(0, "/app/backend")
m = types.ModuleType(f"tool_{tid}")
sys.modules[m.__name__] = m
exec(content, m.__dict__)
from open_webui.config import UPLOAD_DIR  # noqa: E402

if not os.path.realpath(UPLOAD_DIR).startswith("/tmp/"):
    sys.exit(f"UPLOAD_DIR 不在暫存區：{UPLOAD_DIR}")
os.makedirs(UPLOAD_DIR, exist_ok=True)

T = m.Tools()
saved = json.loads(valves_json) if valves_json else {}
if saved:
    T.valves = T.Valves(**{**T.valves.model_dump(), **saved})  # 套用正式環境存的 Valves


def attach(name):
    dst = os.path.join(UPLOAD_DIR, name)
    shutil.copy(os.path.join(IN, name), dst)
    return {"type": "file", "file": {"path": dst, "filename": name}}


out = {
    "tool": {"id": tid, "name": tname, "updated_at": updated_at,
             "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
             "version": (json.loads(meta_json or "{}").get("manifest") or {}).get("version"),
             "saved_valves": saved, "effective_valves": T.valves.model_dump()},
    "upload_dir": str(UPLOAD_DIR),
    "cases": {},
}
for case, (io_name, bom_name) in CASES.items():
    res = T.check_io_bom(__files__=[attach(io_name), attach(bom_name)])
    card = res[0].body.decode("utf-8") if isinstance(res, tuple) else ""
    text = res[1] if isinstance(res, tuple) else res
    out["cases"][case] = {"text": text, "card_html": card,
                          "card_inline": isinstance(res, tuple) and "inline" in res[0].headers.get("content-disposition", "")}
print(json.dumps(out, ensure_ascii=False))
