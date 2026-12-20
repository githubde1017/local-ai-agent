"""產生虛構案場 SYN01 的合成文件包（合成資料，之後換真實案場文件）。

輸出（預設 01_samples/synthetic/SYN01/）：
  SYN01_io_list.csv、SYN01_bom.csv        IO/BOM 檢查 Tool 的輸入（欄位沿用 tests/fixtures 與公開語料既有欄位）
  SYN01_spec_excerpt.pdf                  儀控規範摘錄（5 頁）
  SYN01_PID_narrative.pdf                 P&ID 說明文字（4 頁）
  SYN01_IO_List.pdf、SYN01_BOM.pdf        IO List／BOM 的表格版（供知識庫檢索；「列」欄＝CSV 在 Excel 開啟時的列號）

PDF 用 Microsoft Edge 無頭模式由 HTML 列印（本機 py -3.10 沒有 PDF 套件），每節以強制換頁固定頁碼。
所有工程名稱、設備、數值都是虛構的，不含任何真實公司或人名。

用法：py -3.10 -I scripts/make_synthetic_syn01.py [--out 資料夾] [--copy-to D:/local-ai-agent/corpus/synthetic_SYN01]
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
BANNER = "SYN01 合成資料（虛構案場，非真實文件；之後換真實資料）"

IO_COLS = ["site", "panel", "controller", "rack", "module", "point", "tag", "description", "signal_type"]
BOM_COLS = ["tag", "tagged", "description", "drawing"]

DI, DO, AI, AO = "DI - 24VDC", "DO - 24VDC 繼電器", "AI - 4-20mA", "AO - 4-20mA"

# (module, signal_type, [(tag, description)])；point 依序從 0 起算
IO_MODULES: list[tuple[int, str, list[tuple[str, str]]]] = [
    (1, DI, [
        ("P-S1101.Run", "原水泵 P-S1101 運轉"),
        ("P-S1101.Flt", "原水泵 P-S1101 故障"),
        ("P-S1101.Auto", "原水泵 P-S1101 自動模式"),
        ("P-S1102.Run", "原水泵 P-S1102 運轉"),
        ("P-S1102.Flt", "原水泵 P-S1102 故障"),
        ("P-S1102.Auto", "原水泵 P-S1102 自動模式"),
        ("XV-S1103.ZSO", "原水進流閥 XV-S1103 全開"),
        ("XV-S1103.ZSC", "原水進流閥 XV-S1103 全關"),
        ("P-S2101.Run", "PAC 加藥泵 P-S2101 運轉"),
        ("P-S2101.Flt", "PAC 加藥泵 P-S2101 故障"),
        ("P-S2102.Run", "PAC 加藥泵 P-S2102 運轉"),
        ("P-S2102.Flt", "PAC 加藥泵 P-S2102 故障"),
        ("P-S2201.Run", "次氯酸鈉加藥泵 P-S2201 運轉"),
        ("P-S2201.Flt", "次氯酸鈉加藥泵 P-S2201 故障"),
        ("P-S2202.Run", "次氯酸鈉加藥泵 P-S2202 運轉"),
        ("P-S2202.Flt", "次氯酸鈉加藥泵 P-S2202 故障"),
    ]),
    (2, DI, [
        ("MX-S2103.Run", "快混池攪拌機 MX-S2103 運轉"),
        ("MX-S2103.Flt", "快混池攪拌機 MX-S2103 故障"),
        ("XV-S3101.ZSO", "濾池 No.1 進水閥 XV-S3101 全開"),
        ("XV-S3101.ZSC", "濾池 No.1 進水閥 XV-S3101 全關"),
        ("XV-S3102.ZSO", "濾池 No.1 反洗排水閥 XV-S3102 全開"),
        ("XV-S3102.ZSC", "濾池 No.1 反洗排水閥 XV-S3102 全關"),
        ("B-S3101.Run", "反洗鼓風機 B-S3101 運轉"),
        ("B-S3101.Flt", "反洗鼓風機 B-S3101 故障"),
        ("P-S3101.Run", "反洗泵 P-S3101 運轉"),
        ("P-S3101.Flt", "反洗泵 P-S3101 故障"),
        ("P-S4101.Run", "送水泵 P-S4101 運轉"),
        ("P-S4101.Flt", "送水泵 P-S4101 故障"),
        ("P-S4102.Run", "送水泵 P-S4102 運轉"),
        ("P-S4102.Flt", "送水泵 P-S4102 故障"),
        ("LAHH-S1112-1", "原水井高高液位警報（液位計 LIT-S1112-1 繼電器接點）"),
        ("SPARE", "SPARE"),
    ]),
    (5, DO, [
        ("P-S1101.Cmd", "原水泵 P-S1101 啟動命令"),
        ("P-S1102.Cmd", "原水泵 P-S1102 啟動命令"),
        ("XV-S1103.CmdO", "原水進流閥 XV-S1103 開命令"),
        ("XV-S1103.CmdC", "原水進流閥 XV-S1103 關命令"),
        ("P-S2101.Cmd", "PAC 加藥泵 P-S2101 啟動命令"),
        ("P-S2102.Cmd", "PAC 加藥泵 P-S2102 啟動命令"),
        ("P-S2201.Cmd", "次氯酸鈉加藥泵 P-S2201 啟動命令"),
        ("P-S2202.Cmd", "次氯酸鈉加藥泵 P-S2202 啟動命令"),
        ("MX-S2103.Cmd", "快混池攪拌機 MX-S2103 啟動命令"),
        ("XV-S3101.CmdO", "濾池 No.1 進水閥 XV-S3101 開命令"),
        ("XV-S3102.CmdO", "濾池 No.1 反洗排水閥 XV-S3102 開命令"),
        ("B-S3101.Cmd", "反洗鼓風機 B-S3101 啟動命令"),
        ("P-S3101.Cmd", "反洗泵 P-S3101 啟動命令"),
        ("P-S4101.Cmd", "送水泵 P-S4101 啟動命令"),
        ("P-S4102.Cmd", "送水泵 P-S4102 啟動命令"),
        ("SPARE", "SPARE"),
    ]),
    (3, AI, [
        ("FIT-S1111-1", "原水流量 0-400 m3/h"),
        ("LIT-S1112-1", "原水井液位 0-6 m"),
        ("AIT-S1113-1", "原水濁度 0-1000 NTU"),
        ("LIT-S2111-1", "PAC 儲槽液位 0-3 m"),
        ("LIT-S2211-1", "次氯酸鈉儲槽液位 0-2.5 m"),
        ("LIT-S3111-1", "濾池 No.1 液位 0-4 m"),
        ("PDIT-S3112-1", "濾池 No.1 損失水頭 0-3 m"),
        ("SPARE", "SPARE"),
    ]),
    (4, AI, [
        ("AIT-S4111-1", "清水餘氯 0-5 mg/L"),
        ("AIT-S4112-1", "清水濁度 0-10 NTU"),
        ("LIT-S4113-1", "清水池液位 0-5 m"),
        ("FIT-S4114-1", "送水流量 0-600 m3/h"),
        ("P-S1101.SpdFb", "原水泵 P-S1101 轉速回授 0-100 %"),
        ("SPARE", "SPARE"),
        ("SPARE", "SPARE"),
        ("SPARE", "SPARE"),
    ]),
    (6, AO, [
        ("P-S1101.SpdRef", "原水泵 P-S1101 轉速設定 0-100 %"),
        ("P-S2101.SpdRef", "PAC 加藥泵 P-S2101 衝程設定 0-100 %"),
        ("P-S2102.SpdRef", "PAC 加藥泵 P-S2102 衝程設定 0-100 %"),
        ("P-S2201.SpdRef", "次氯酸鈉加藥泵 P-S2201 衝程設定 0-100 %"),
        ("P-S2202.SpdRef", "次氯酸鈉加藥泵 P-S2202 衝程設定 0-100 %"),
        ("SPARE", "SPARE"),
        ("SPARE", "SPARE"),
        ("SPARE", "SPARE"),
    ]),
]

BOM_ROWS: list[tuple[str, str, str, str]] = [
    ("P-S1101", "Y", "原水泵 No.1，臥式離心泵，150 m3/h × 25 m，37 kW，變頻驅動", "SYN01-P-001"),
    ("P-S1102", "Y", "原水泵 No.2（備用），臥式離心泵，150 m3/h × 25 m，37 kW，定速", "SYN01-P-001"),
    ("XV-S1103", "Y", "原水進流電動蝶閥 DN300，開關型", "SYN01-P-001"),
    ("FIT-S1111-1", "Y", "原水電磁流量計 DN300，0-400 m3/h，精度 ±0.5% 讀值", "SYN01-P-001"),
    ("LIT-S1112-1", "Y", "原水井超音波液位計，0-6 m，附高高液位繼電器接點", "SYN01-P-001"),
    ("AIT-S1113-1", "Y", "原水濁度計，0-1000 NTU", "SYN01-P-001"),
    ("P-S2101", "Y", "PAC 加藥泵 No.1，隔膜式，0-120 L/h，0.37 kW", "SYN01-P-002"),
    ("P-S2102", "Y", "PAC 加藥泵 No.2，隔膜式，0-120 L/h，0.37 kW", "SYN01-P-002"),
    ("TK-S2101", "Y", "PAC 儲槽，FRP，有效容量 10 m3", "SYN01-P-002"),
    ("LIT-S2111-1", "Y", "PAC 儲槽超音波液位計，0-3 m", "SYN01-P-002"),
    ("P-S2201", "Y", "次氯酸鈉加藥泵 No.1，隔膜式，0-60 L/h，0.25 kW", "SYN01-P-002"),
    ("P-S2202", "Y", "次氯酸鈉加藥泵 No.2，隔膜式，0-60 L/h，0.25 kW", "SYN01-P-002"),
    ("TK-S2201", "Y", "次氯酸鈉儲槽，HDPE，有效容量 5 m3", "SYN01-P-002"),
    ("LIT-S2211-1", "Y", "次氯酸鈉儲槽超音波液位計，0-2.5 m", "SYN01-P-002"),
    ("MX-S2103", "Y", "快混池攪拌機，立式，5.5 kW", "SYN01-P-002"),
    ("XV-S3101", "Y", "濾池 No.1 進水電動閥 DN250", "SYN01-P-003"),
    ("XV-S3102", "Y", "濾池 No.1 反洗排水電動閥 DN350", "SYN01-P-003"),
    ("LIT-S3111-1", "Y", "濾池 No.1 超音波液位計，0-4 m", "SYN01-P-003"),
    ("PDIT-S3112-1", "Y", "濾池 No.1 損失水頭差壓傳送器，0-3 m", "SYN01-P-003"),
    ("B-S3101", "Y", "反洗鼓風機，魯氏式，22 kW", "SYN01-P-003"),
    ("P-S3101", "Y", "反洗泵，臥式離心泵，30 kW", "SYN01-P-003"),
    ("AIT-S4111-1", "Y", "清水餘氯分析儀，0-5 mg/L", "SYN01-P-004"),
    ("AIT-S4112-1", "Y", "清水濁度計，0-10 NTU", "SYN01-P-004"),
    ("LIT-S4113-1", "Y", "清水池超音波液位計，0-5 m", "SYN01-P-004"),
    ("FIT-S4114-1", "Y", "送水電磁流量計 DN400，0-600 m3/h", "SYN01-P-004"),
    ("P-S4101", "Y", "送水泵 No.1，臥式離心泵，55 kW", "SYN01-P-004"),
    ("P-S4102", "Y", "送水泵 No.2，臥式離心泵，55 kW", "SYN01-P-004"),
    ("CP-S01", "Y", "PLC 控制盤，室內 IP54，內含 UPS 30 分鐘", "SYN01-E-001"),
    ("", "N", "電纜托架，寬 300 mm，熱浸鍍鋅", "SYN01-E-002"),
    ("", "N", "場區照明燈具，LED 40 W", "SYN01-E-002"),
]


def io_rows() -> list[dict[str, str]]:
    out = []
    for module, sig, points in IO_MODULES:
        for point, (tag, desc) in enumerate(points):
            out.append(dict(zip(IO_COLS, ["SYN01", "CP-S01", "PLC-S01", "0", str(module), str(point), tag, desc, sig])))
    return out


def bom_rows() -> list[dict[str, str]]:
    return [dict(zip(BOM_COLS, r)) for r in BOM_ROWS]


def csv_bytes(cols: list[str], rows: list[dict[str, str]]) -> bytes:
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    # utf-8-sig：Excel 開啟中文不亂碼；iobom_check.load_rows 以 utf-8-sig 讀取
    return buf.getvalue().encode("utf-8-sig")


# ---------- PDF 內容（每個元素是一頁的 HTML 片段） ----------

SPEC_PAGES = [
    """<h1>SYN01 虛構示範淨水場　加藥與過濾設備儀控更新工程</h1>
<h2>儀控規範摘錄</h2>
<h3>第 1 章　總則</h3>
<p>1.1 本工程名稱為「SYN01 虛構示範淨水場加藥與過濾設備儀控更新工程」，設計出水量每日 3,000 立方公尺。</p>
<p>1.2 本文件為合成測試資料，工程、業主、承包商與所有數值皆為虛構，僅供本機問答系統評測使用。</p>
<p>1.3 工作範圍包含原水進流區、加藥區、快濾池區、清水池與送水區之儀表、PLC 控制盤、配線與監控程式。</p>
<p>1.4 工期為開工日起 240 日曆天；其中 PLC 程式與監控畫面須於開工後第 120 日曆天前提送審查。</p>
<p>1.5 保固期為正式驗收合格日起 2 年；保固期內儀表故障須於通知後 48 小時內到場處理。</p>
<p>1.6 本規範未載明者，依契約圖說及監造單位指示辦理。</p>""",
    """<h3>第 2 章　PLC 控制系統</h3>
<p>2.1 PLC 控制盤編號 CP-S01，設於加藥機房，盤體防護等級室內 IP54；戶外現場操作箱為 IP65。</p>
<p>2.2 PLC 程式掃描週期不得大於 100 ms。</p>
<p>2.3 PLC 與中央監控電腦以 Modbus TCP 通訊，監控資料更新週期不大於 1 秒。</p>
<p>2.4 控制盤內須設 UPS，市電中斷時可維持 PLC 與網路設備運轉至少 30 分鐘。</p>
<p>2.5 全系統 I/O 備品點數不得少於總點數 10%，DI、DO、AI、AO 各類訊號皆須保留至少 1 個備品點。</p>
<p>2.6 數位輸入為 24 VDC 乾接點；數位輸出經中間繼電器隔離，接點容量 250 VAC 5 A。</p>
<p>2.7 所有馬達設備須具備「現場／遙控」選擇開關，切至現場時 PLC 不得送出啟動命令。</p>""",
    """<h3>第 3 章　儀表</h3>
<p>3.1 類比訊號一律採 4-20 mA 二線式，迴路電源 24 VDC，訊號線使用雙絞遮蔽電纜，遮蔽層單端接地於控制盤側。</p>
<p>3.2 電磁流量計精度為讀值 ±0.5%，襯裡材質為硬橡膠，電極材質為 SUS316L。</p>
<p>3.3 濁度計精度為讀值 ±2% 或 0.02 NTU 取大者。</p>
<p>3.4 餘氯分析儀採無試藥式電極法，精度 ±0.05 mg/L，量測範圍 0-5 mg/L。</p>
<p>3.5 超音波液位計精度為量程 ±0.25%，盲區不得大於 0.3 m。</p>
<p>3.6 所有儀表出廠時須附校正證書；試運轉期間及保固期內每 6 個月現場校正一次並提送紀錄。</p>""",
    """<h3>第 4 章　警報與控制設定值</h3>
<p>下表為初始設定值，試運轉期間得經監造單位同意後調整。</p>
<table>
<tr><th>項目</th><th>儀表</th><th>設定</th><th>動作</th></tr>
<tr><td>原水濁度高</td><td>AIT-S1113-1</td><td>500 NTU</td><td>警報並提高 PAC 加藥率</td></tr>
<tr><td>原水井高高液位</td><td>LAHH-S1112-1</td><td>5.5 m</td><td>硬體接點警報，停原水泵</td></tr>
<tr><td>PAC 儲槽低液位</td><td>LIT-S2111-1</td><td>0.5 m</td><td>警報</td></tr>
<tr><td>次氯酸鈉儲槽低液位</td><td>LIT-S2211-1</td><td>0.4 m</td><td>警報</td></tr>
<tr><td>濾池損失水頭高</td><td>PDIT-S3112-1</td><td>2.2 m</td><td>啟動反洗程序</td></tr>
<tr><td>清水濁度高</td><td>AIT-S4112-1</td><td>0.5 NTU</td><td>警報</td></tr>
<tr><td>清水濁度高高</td><td>AIT-S4112-1</td><td>1.0 NTU</td><td>警報並停送水泵</td></tr>
<tr><td>清水餘氯低</td><td>AIT-S4111-1</td><td>0.3 mg/L</td><td>警報</td></tr>
<tr><td>清水餘氯高</td><td>AIT-S4111-1</td><td>1.5 mg/L</td><td>警報並降低次氯酸鈉加藥率</td></tr>
<tr><td>清水池低液位</td><td>LIT-S4113-1</td><td>1.0 m</td><td>停送水泵</td></tr>
</table>""",
    """<h3>第 5 章　測試與文件交付</h3>
<p>5.1 工廠測試（FAT）須於控制盤出廠前完成，I/O 點對點測試比例為 100%。</p>
<p>5.2 現場測試（SAT）包含迴路測試、連鎖測試與 72 小時連續試運轉；試運轉期間不得有未排除之重大警報。</p>
<p>5.3 竣工文件包含 IO List、設備清單（BOM）、迴路圖、PLC 程式原始檔與操作維護手冊，紙本 3 份及電子檔 1 份。</p>
<p>5.4 IO List 與 BOM 之設備編號須一致；提送前承包商須自行完成交叉核對並附核對紀錄。</p>
<p>5.5 教育訓練不少於 2 場次，每場次 3 小時，對象為操作及維護人員。</p>""",
]

PID_PAGES = [
    """<h1>SYN01 P&amp;ID 說明</h1>
<h3>1. 原水進流區（圖號 SYN01-P-001）</h3>
<p>原水經原水進流閥 XV-S1103 進入原水井，由原水泵 P-S1101 與 P-S1102 抽送至快混池。P-S1101 為變頻運轉之常用泵，P-S1102 為定速備用泵。</p>
<p>常用泵依原水井液位 LIT-S1112-1 調整轉速，液位目標值 3.5 m。常用泵故障時，PLC 自動啟動備用泵 P-S1102。</p>
<p>原水流量由電磁流量計 FIT-S1111-1 量測，作為加藥比例控制的基準；原水濁度由 AIT-S1113-1 量測。</p>
<p>原水井設高高液位硬體警報 LAHH-S1112-1，動作時停止原水泵並關閉進流閥。</p>""",
    """<h3>2. 加藥區（圖號 SYN01-P-002）</h3>
<p>混凝劑採 PAC，儲存於 PAC 儲槽 TK-S2101，由 PAC 加藥泵 P-S2101（常用）與 P-S2102（備用）注入快混池。</p>
<p>PAC 加藥量依原水流量 FIT-S1111-1 比例控制，並以原水濁度 AIT-S1113-1 修正；正常加藥率 10-40 mg/L。</p>
<p>消毒劑採次氯酸鈉，儲存於儲槽 TK-S2201，由加藥泵 P-S2201 與 P-S2202 注入清水池進口。</p>
<p>次氯酸鈉加藥量依清水餘氯 AIT-S4111-1 回饋控制，餘氯目標值 0.8 mg/L。</p>
<p>快混池設攪拌機 MX-S2103，原水泵運轉時連動運轉。</p>""",
    """<h3>3. 快濾池區（圖號 SYN01-P-003）</h3>
<p>濾池 No.1 設進水閥 XV-S3101、反洗排水閥 XV-S3102、液位計 LIT-S3111-1 及損失水頭差壓傳送器 PDIT-S3112-1。</p>
<p>反洗啟動條件：損失水頭達 2.2 m，或距上次反洗已滿 72 小時，兩者先到者為準。</p>
<p>反洗程序依序為：關閉進水閥 XV-S3101；開啟反洗排水閥 XV-S3102；啟動反洗鼓風機 B-S3101 氣洗 3 分鐘；啟動反洗泵 P-S3101 水洗 8 分鐘；最後關閉排水閥並開啟進水閥回復過濾。</p>
<p>反洗期間任一閥門於 60 秒內未到位，PLC 中止程序並發出警報。</p>""",
    """<h3>4. 清水池與送水區（圖號 SYN01-P-004）</h3>
<p>清水池液位由 LIT-S4113-1 量測；清水餘氯 AIT-S4111-1 與清水濁度 AIT-S4112-1 於清水池出口量測。</p>
<p>送水泵 P-S4101 與 P-S4102 一用一備，每運轉 168 小時自動輪替。</p>
<p>清水池液位低於 1.0 m 時停止送水泵，回升至 1.5 m 以上後方可重新啟動。</p>
<p>送水流量由電磁流量計 FIT-S4114-1 量測，日累計流量寫入中央監控報表。</p>""",
]

CSS = """
@page { size: A4; margin: 16mm 14mm; }
/* 用新細明體：微軟正黑體經 Edge 列印後，「工、頁」等字會被抽成康熙部首（⼯、⾴），檢索會對不上 */
body { font-family: "PMingLiU", "MingLiU", serif; font-size: 11pt; line-height: 1.55; }
.page { break-after: page; }
.page:last-child { break-after: auto; }
.banner { font-size: 8.5pt; color: #555; border-bottom: 1px solid #999; margin-bottom: 8px; }
h1 { font-size: 15pt; margin: 4px 0; } h2 { font-size: 13pt; margin: 4px 0; } h3 { font-size: 12pt; margin: 10px 0 4px; }
table { border-collapse: collapse; width: 100%; font-size: 8pt; line-height: 1.3; }
th, td { border: 1px solid #888; padding: 1px 3px; text-align: left; white-space: nowrap; }
"""


def page_html(title: str, pages: list[str]) -> str:
    n = len(pages)
    body = "\n".join(
        f'<div class="page"><div class="banner">{BANNER}｜{html.escape(title)}｜第 {i} 頁，共 {n} 頁</div>\n{p}</div>'
        for i, p in enumerate(pages, 1)
    )
    return f'<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><style>{CSS}</style></head><body>{body}</body></html>'


def table_pages(title: str, cols: list[str], rows: list[dict[str, str]], per_page: int, note: str) -> list[str]:
    pages = []
    for start in range(0, len(rows), per_page):
        chunk = rows[start:start + per_page]
        head = "<tr><th>列</th>" + "".join(f"<th>{c}</th>" for c in cols) + "</tr>"
        body = "".join(
            f"<tr><td>{start + i + 2}</td>" + "".join(f"<td>{html.escape(r[c])}</td>" for c in cols) + "</tr>"
            for i, r in enumerate(chunk)
        )
        pages.append(f"<h2>{html.escape(title)}</h2><p>{note}</p><table>{head}{body}</table>")
    return pages


def print_pdf(html_text: str, out_pdf: Path, tmp: Path) -> None:
    if not EDGE.is_file():
        raise SystemExit(f"找不到 Microsoft Edge：{EDGE}")
    src = tmp / (out_pdf.stem + ".html")
    src.write_bytes(html_text.encode("utf-8"))
    out_pdf.unlink(missing_ok=True)
    subprocess.run(
        [str(EDGE), "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={tmp / 'edge'}",
         f"--print-to-pdf={out_pdf}", src.as_uri()],
        check=True, timeout=120, capture_output=True,
    )
    if not out_pdf.is_file() or out_pdf.stat().st_size < 1000:
        raise SystemExit(f"Edge 沒有產生 {out_pdf}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "01_samples" / "synthetic" / "SYN01"))
    ap.add_argument("--copy-to", help="另外複製一份到這個資料夾（供上傳 Open WebUI）")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    io_r, bom_r = io_rows(), bom_rows()
    (out / "SYN01_io_list.csv").write_bytes(csv_bytes(IO_COLS, io_r))
    (out / "SYN01_bom.csv").write_bytes(csv_bytes(BOM_COLS, bom_r))

    docs = {
        "SYN01_spec_excerpt.pdf": page_html("儀控規範摘錄", SPEC_PAGES),
        "SYN01_PID_narrative.pdf": page_html("P&ID 說明", PID_PAGES),
        "SYN01_IO_List.pdf": page_html("IO List", table_pages(
            "IO List（工作表 IO_List，對應 SYN01_io_list.csv）", IO_COLS, io_r, 24,
            "「列」為 SYN01_io_list.csv 以 Excel 開啟時的列號（第 1 列為欄名）。")),
        "SYN01_BOM.pdf": page_html("設備清單 BOM", table_pages(
            "設備清單 BOM（工作表 BOM，對應 SYN01_bom.csv）", BOM_COLS, bom_r, 40,
            "「列」為 SYN01_bom.csv 以 Excel 開啟時的列號（第 1 列為欄名）。tagged 為 N 者為無 tag 品項。")),
    }
    with tempfile.TemporaryDirectory() as t:
        for name, text in docs.items():
            print_pdf(text, out / name, Path(t))
    names = ["SYN01_io_list.csv", "SYN01_bom.csv", *docs]
    for n in names:
        print(n, (out / n).stat().st_size, "bytes")
    if a.copy_to:
        dst = Path(a.copy_to)
        dst.mkdir(parents=True, exist_ok=True)
        for n in names:
            shutil.copy2(out / n, dst / n)
        print("已複製到", dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
