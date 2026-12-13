"""spec #32：在執行中的 open-webui 容器內呼叫已安裝的 IO/BOM Tool，以 SYN01 乾淨版與注入版比對 pytest 期望。

用法：py -3.10 -I scripts/owui_tool_syn01_check.py [--out 02_data/owui_tool_syn01_check_YYYYMMDD.txt]

流程：
  1. docker exec 建 /tmp 暫存資料夾，docker cp 放入 4 個 CSV 與 owui_tool_syn01_inner.py
  2. docker exec（DATA_DIR 指到暫存區）執行 inner：從正式 webui.db 唯讀讀出已安裝 Tool 與 Valves 並呼叫
  3. 刪除容器內暫存資料夾（只刪本腳本建立的 /tmp/syn01_rt_*）
  4. 比對：(a) Tool 回傳文字結尾＝本機 iobom_check（pytest 驗過）產生的同一份報告，逐字相同；
          (b)「需要處理」6 類的筆數＝tests/test_syn01_iobom.py 的期望；(c) 卡片是 inline，有發現的類別標紅、0 筆淡化
不重啟、不重建容器；不寫 webui.db、Chroma；不改已安裝的 Tool。
DATA_DIR 與 STATIC_DIR 都指到暫存區（import open_webui.config 會清空並重新複製 STATIC_DIR，
2026-12-13 第一版沒設 STATIC_DIR，服務中的靜態檔被重新複製過一次，內容相同）。
這是容器內直接呼叫 Tool 函式的替代路徑，沒有經過 API、模型與網頁上傳。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "owui_tools"))
import iobom_check as ck  # noqa: E402

CONTAINER = "open-webui"
SRC = {
    "SYN01_io_list.csv": ROOT / "01_samples/synthetic/SYN01/SYN01_io_list.csv",
    "SYN01_bom.csv": ROOT / "01_samples/synthetic/SYN01/SYN01_bom.csv",
    "io_injected.csv": ROOT / "tests/fixtures/syn01/io_injected.csv",
    "bom_injected.csv": ROOT / "tests/fixtures/syn01/bom_injected.csv",
}
CASES = {"clean": ("SYN01_io_list.csv", "SYN01_bom.csv"), "injected": ("io_injected.csv", "bom_injected.csv")}
LABELS = ["IO List 有、BOM 找不到", "tag 與描述的設備編號不一致", "重複的 IO tag", "重複的 PLC 位址", "不符命名規則", "空白或大小寫問題"]
# 與 tests/test_syn01_iobom.py 的 test_clean_synthetic_has_no_findings／test_injected_all_errors_caught_without_false_positives 相同
EXPECTED_COUNTS = {
    "clean": dict.fromkeys(LABELS, 0),
    "injected": dict(zip(LABELS, [4, 1, 1, 0, 1, 2])),
}


def docker(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], capture_output=True, text=True, encoding="utf-8", check=check)


def local_text(case: str) -> str:
    """與 Tool 外殼相同的文字組法（tool_wrapper.check_io_bom 的 text）。"""
    io_name, bom_name = CASES[case]
    io_rows, bom_rows = ck.load_rows(SRC[io_name]), ck.load_rows(SRC[bom_name])
    head = f"IO List：`{io_name}`（{len(io_rows)} 列）｜BOM：`{bom_name}`（{len(bom_rows)} 列）\n\n"
    return head + ck.format_report(ck.check(io_rows, bom_rows))


def counts(text: str) -> dict[str, int]:
    part = text.split("### 需要處理", 1)[1].split("### 資訊", 1)[0]
    return {m.group(1): int(m.group(2)) for m in re.finditer(r"\*\*(.+?)\*\*（(\d+)）", part)}


def run_in_container() -> dict:
    tmp = f"/tmp/syn01_rt_{uuid.uuid4().hex[:8]}"
    docker("exec", CONTAINER, "mkdir", "-p", f"{tmp}/in", f"{tmp}/data")
    try:
        for name, p in {**SRC, "inner.py": ROOT / "scripts/owui_tool_syn01_inner.py"}.items():
            docker("cp", str(p), f"{CONTAINER}:{tmp}/in/{name}")
        # STATIC_DIR 也要指到暫存區：import open_webui.config 會清空並重新複製 STATIC_DIR（預設是服務中的靜態檔目錄）
        r = docker("exec", "-e", f"DATA_DIR={tmp}/data", "-e", f"STATIC_DIR={tmp}/static",
                   "-e", "WEBUI_SECRET_KEY=throwaway", CONTAINER,
                   "python", "-W", "ignore", f"{tmp}/in/inner.py", f"{tmp}/in", check=False)
        if r.returncode != 0:
            raise SystemExit(f"容器內執行失敗（{r.returncode}）：{(r.stderr or r.stdout)[-800:]}")
        line = next((ln for ln in reversed(r.stdout.splitlines()) if ln.startswith("{")), None)
        if line is None:
            raise SystemExit(f"容器內沒有輸出 JSON：{r.stdout[-800:]}")
        return json.loads(line)
    finally:
        docker("exec", CONTAINER, "rm", "-rf", tmp, check=False)
        left = docker("exec", CONTAINER, "test", "-e", tmp, check=False).returncode == 0
        if left:
            print(f"警告：容器內暫存 {tmp} 沒刪掉")


def compare(res: dict) -> tuple[list[tuple[str, bool, str]], list[str]]:
    checks, notes = [], []
    t = res["tool"]
    notes.append(f"已安裝 Tool：{t['name']}（id {t['id']}，version {t['version']}，content sha256 {t['content_sha256'][:16]}…）")
    notes.append(f"正式環境存的 Valves：{t['saved_valves'] or '無（用預設值）'}")
    checks.append(("執行時上傳目錄在暫存區", res["upload_dir"].startswith("/tmp/syn01_rt_"), res["upload_dir"]))
    for case in CASES:
        c = res["cases"][case]
        exp_text, got = local_text(case), c["text"]
        checks.append((f"{case}：Tool 回傳報告與本機 iobom_check 逐字相同", got.endswith(exp_text),
                       "" if got.endswith(exp_text) else "差異見輸出檔"))
        got_counts = counts(got)
        checks.append((f"{case}：需要處理 6 類筆數＝pytest 期望", got_counts == EXPECTED_COUNTS[case],
                       "、".join(f"{k} {v}" for k, v in got_counts.items())))
        card = c["card_html"]
        red = [lb for lb in LABELS if f'<li class="bad"><b>{lb}</b>' in card]
        faded = [lb for lb in LABELS if f'<li class="ok"><b>{lb}</b>' in card]
        exp_red = [lb for lb, n in EXPECTED_COUNTS[case].items() if n]
        exp_faded = [lb for lb in LABELS if lb not in exp_red]
        checks.append((f"{case}：卡片 inline，有發現標紅、0 筆淡化（6 類逐一確認）",
                       c["card_inline"] and red == exp_red and faded == exp_faded,
                       "標紅：" + ("、".join(red) or "無") + "｜淡化：" + ("、".join(faded) or "無")))
        if not got.endswith(exp_text):
            notes.append(f"--- {case} Tool 回傳 ---\n{got}\n--- {case} 本機期望 ---\n{exp_text}")
    return checks, notes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "02_data" / f"owui_tool_syn01_check_{dt.date.today():%Y%m%d}.txt"))
    a = ap.parse_args(argv)
    res = run_in_container()
    checks, notes = compare(res)
    lines = [f"# 已安裝 IO/BOM Tool × SYN01 實測（{dt.datetime.now():%Y-%m-%d %H:%M:%S}）", *notes, ""]
    lines += [("PASS " if ok else "FAIL ") + name + (f"｜{d}" if d else "") for name, ok, d in checks]
    lines += ["", f"{sum(ok for _, ok, _ in checks)}/{len(checks)} 通過", "",
              "## 注入版 Tool 回傳（給模型的文字）", res["cases"]["injected"]["text"]]
    text = "\n".join(lines) + "\n"
    Path(a.out).write_bytes(text.encode("utf-8"))
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(lines[: len(notes) + len(checks) + 4]))
    print("輸出：", a.out)
    return 0 if all(ok for _, ok, _ in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
