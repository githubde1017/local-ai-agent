"""spec #32 的 API 部分：透過 Open WebUI API 讀出已安裝的 IO/BOM Tool，確認與 repo 建置版相同（唯讀）。

用法：py -3.10 -I scripts/owui_tool_api_check.py [--tool-id iobom_check]（key 只從環境變數 OWUI_API_KEY 讀）
檢查：GET /api/v1/tools/id/{id} 的 content sha256 ＝ build_owui_tool.build() 的結果（兩邊先統一成 LF 再算）；
      同一回應的 specs 有 check_io_bom；GET /api/v1/tools/id/{id}/valves 沒有覆寫預設值。
0.13.4 沒有「直接執行 Tool」的 REST 端點；要經 API 執行 Tool 只能透過 /api/chat/completions 由對話模型呼叫。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from owui_eval import _call  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tool-id", default="iobom_check")
    ap.add_argument("--base-url", default=os.environ.get("OWUI_BASE_URL", "http://127.0.0.1:3000"))
    a = ap.parse_args(argv)
    key = os.environ.get("OWUI_API_KEY") or sys.exit("沒有環境變數 OWUI_API_KEY")
    sys.stdout.reconfigure(encoding="utf-8")
    tool = _call(a.base_url, key, "GET", f"/api/v1/tools/id/{a.tool_id}")
    specs = tool.get("specs")  # 0.13.4 的 /id/{id}/specs 只給 MCP 用；Python Tool 的 specs 在 GET /id/{id} 回應裡
    valves = _call(a.base_url, key, "GET", f"/api/v1/tools/id/{a.tool_id}/valves")
    if not isinstance(tool, dict):
        sys.exit(f"/api/v1/tools/id/{a.tool_id} 回應格式不對：{str(tool)[:100]}")
    # 直接用 build_owui_tool.build() 產生 repo 版，比對前統一換行（dist 檔在 Windows 由 write_text 寫成 CRLF）
    from build_owui_tool import build

    lf = lambda s: s.replace("\r\n", "\n").encode("utf-8")  # noqa: E731
    api_sha = hashlib.sha256(lf(tool.get("content") or "")).hexdigest()
    dist_sha = hashlib.sha256(lf(build())).hexdigest()
    names = [s.get("name") for s in (specs or [])] if isinstance(specs, list) else specs
    checks = [
        ("API 讀到的 Tool content 與 repo 建置版 sha256 相同", api_sha == dist_sha, f"{api_sha[:16]}… vs {dist_sha[:16]}…"),
        ("specs 含 check_io_bom", isinstance(names, list) and "check_io_bom" in names, str(names)),
        ("正式環境沒有覆寫 Valves", not valves, str(valves)),
    ]
    print(f"Tool：{tool.get('name')}（id {tool.get('id')}，version {(tool.get('meta') or {}).get('manifest', {}).get('version')}）")
    for name, ok, d in checks:
        print(("PASS " if ok else "FAIL ") + name + "｜" + d)
    print(f"{sum(ok for _, ok, _ in checks)}/{len(checks)} 通過")
    return 0 if all(ok for _, ok, _ in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
