"""建立 Open WebUI 知識庫並上傳檔案（只新增，不刪除任何東西）。

用法（key 只從使用者環境變數 OWUI_API_KEY 讀，不讀 .env；依 spec 2026-12-13 例外，key 設好後由 AI 執行）：
    py -3.10 -I scripts/owui_build_kb.py --name 案場-SYN01 D:/local-ai-agent/corpus/synthetic_SYN01/*.pdf
    （PowerShell 不展開萬用字元：本腳本自己展開 * 與 ?）

安全設計：
  - 同名知識庫已存在就停止（不追加、不覆寫），避免 2026-11-24 那次「同檔重複加入」再發生。
  - 先上傳全部檔案並輪詢 process/status 等到 completed，全部成功後才建立知識庫並逐一加入。
    任何上傳或處理失敗時還沒建知識庫，不會留下同名空知識庫（重跑不會被同名檢查擋住）。
  - 任何一步失敗就停；已上傳的檔不會自動刪除，結束訊息會列出 file id（與知識庫 id，若已建立）讓人工判斷。
  - 不走系統代理、不跟隨重新導向（沿用 owui_eval 的 _opener）。
成功時最後一行印出知識庫 id，交給 scripts/owui_eval.py --collection。
"""
from __future__ import annotations

import argparse
import glob
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from owui_eval import _call, _opener  # noqa: E402


def list_knowledge(base: str, key: str, call=_call) -> list[dict]:
    out, page = [], 1
    while True:
        res = call(base, key, "GET", f"/api/v1/knowledge/?page={page}")
        items = res.get("items", []) if isinstance(res, dict) else res
        out += items
        total = res.get("total", len(out)) if isinstance(res, dict) else len(out)
        if not items or len(out) >= total:
            return out
        page += 1


def upload(base: str, key: str, path: Path) -> dict:
    boundary = uuid.uuid4().hex
    ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    safe = "".join("_" if c in '"\\\r\n' else c for c in path.name)  # 避免檔名破壞 multipart 標頭
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{safe}\"\r\n"
        f"Content-Type: {ctype}\r\n\r\n"
    ).encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        base + "/api/v1/files/?process=true&process_in_background=false",
        data=body, method="POST",
        headers={"Authorization": f"Bearer {key}", "Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    try:
        with _opener().open(req, timeout=600) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"上傳 {path.name} 失敗 HTTP {e.code}：{e.read().decode(errors='replace')[:200]}") from None
    except (urllib.error.URLError, OSError) as e:
        raise RuntimeError(f"上傳 {path.name} 失敗：{getattr(e, 'reason', e)}") from None


def wait_processed(base: str, key: str, fid: str, call=_call, timeout: float = 600, interval: float = 1.0,
                   sleep=time.sleep) -> None:
    """輪詢 /api/v1/files/{id}/process/status 直到 completed；failed 或逾時就丟 RuntimeError。
    0.13.4 的上傳回應是處理前的快照（data.status 一律是 pending），所以不能只看上傳回應。"""
    waited = 0.0
    while True:
        res = call(base, key, "GET", f"/api/v1/files/{fid}/process/status")
        if not isinstance(res, dict):
            raise RuntimeError(f"file {fid} 的 process/status 回應格式不對：{str(res)[:100]}")
        st = res.get("status")
        if st == "completed":
            return
        if st == "failed":
            raise RuntimeError(f"file {fid} 處理失敗（process/status=failed）")
        if waited >= timeout:
            raise RuntimeError(f"file {fid} 等候處理逾時 {timeout:.0f} 秒（最後狀態 {st}）")
        sleep(interval)
        waited += interval


def build(base: str, key: str, name: str, files: list[Path], description: str, call=_call, up=upload,
          sleep=time.sleep) -> str:
    """先全部上傳並等處理完成，全部成功才建知識庫並加入；任何失敗都停，並列出善後需要的 id（不自動刪除）。"""
    same = [k for k in list_knowledge(base, key, call) if k.get("name") == name]
    if same:
        sys.exit(f"知識庫「{name}」已存在（id {same[0].get('id')}），不重複建立。要重建請先由 David 決定是否刪除舊的。")

    uploaded: list[tuple[str, str]] = []
    for p in files:
        try:
            fid = up(base, key, p).get("id")
            if not fid:
                raise RuntimeError(f"{p.name} 上傳後沒有 id")
            uploaded.append((p.name, fid))
            print(f"  已上傳 {p.name}（file {fid}），等候處理…")
            wait_processed(base, key, fid, call, sleep=sleep)
            print(f"  處理完成 {p.name}")
        except (RuntimeError, SystemExit) as e:
            sys.exit(f"失敗：{e}\n尚未建立知識庫。\n已上傳的 file id（未加入任何知識庫）：{uploaded}")

    try:
        kid = call(base, key, "POST", "/api/v1/knowledge/create", {"name": name, "description": description})["id"]
    except (KeyError, TypeError, SystemExit) as e:
        sys.exit(f"建立知識庫失敗：{e}\n已上傳的 file id（未加入任何知識庫）：{uploaded}")
    print(f"已建立知識庫 {name}：{kid}")
    done: list[tuple[str, str]] = []
    for pname, fid in uploaded:
        try:
            call(base, key, "POST", f"/api/v1/knowledge/{kid}/file/add", {"file_id": fid})
        except SystemExit as e:
            rest = [u for u in uploaded if u not in done]
            sys.exit(f"失敗：{e}\n知識庫 id：{kid}\n已加入：{done}\n已上傳但未加入：{rest}")
        done.append((pname, fid))
        print(f"  加入 {pname}（file {fid}）")
    print(f"完成：{len(done)} 個檔案")
    print(kid)
    return kid


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--description", default="合成資料（虛構案場），之後換真實資料")
    ap.add_argument("--base-url", default=os.environ.get("OWUI_BASE_URL", "http://127.0.0.1:3000"))
    ap.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    key = os.environ.get("OWUI_API_KEY")
    if not key:
        sys.exit("沒有環境變數 OWUI_API_KEY（請在 Open WebUI 設定→帳號產生 key 後，在自己的終端機設定）。")
    files = sorted({Path(m) for pat in a.files for m in (glob.glob(pat) or [pat])})
    missing = [str(p) for p in files if not p.is_file()]
    if missing:
        sys.exit(f"找不到檔案：{missing}")
    build(a.base_url, key, a.name, files, a.description)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
