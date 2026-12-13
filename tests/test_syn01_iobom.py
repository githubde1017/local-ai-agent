"""SYN01 合成 IO List／BOM 的交叉檢查驗收測試（合成資料，之後換真實資料）。

乾淨版：01_samples/synthetic/SYN01/ 的 CSV，不得有任何「需要處理」的發現。
注入錯誤版：tests/fixtures/syn01/ 的 CSV ＝ 乾淨版套用下方 EDITS（每種錯誤一處），
結果必須剛好等於預期：每種都抓到、且沒有多報。另外每種錯誤單獨注入時，也只影響它自己的類別。
"""
from __future__ import annotations

import copy
import csv
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "owui_tools"))

import iobom_check as ck  # noqa: E402

CLEAN = ROOT / "01_samples" / "synthetic" / "SYN01"
INJ = Path(__file__).parent / "fixtures" / "syn01"
IO_COLS = ["site", "panel", "controller", "rack", "module", "point", "tag", "description", "signal_type"]
BOM_COLS = ["tag", "tagged", "description", "drawing"]

EMPTY = {
    "io_unmatched": [],
    "desc_mismatch": [],
    "duplicate_io_tags": {},
    "duplicate_addresses": {},
    "naming_violations": [],
    "format_issues": [],
}


def clean() -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    return ck.load_rows(CLEAN / "SYN01_io_list.csv"), ck.load_rows(CLEAN / "SYN01_bom.csv")


def _io(rows, tag):
    hits = [r for r in rows if r["tag"] == tag]
    assert len(hits) == 1, tag
    return hits[0]


def _spare(rows, module, point):
    r = next(r for r in rows if r["module"] == module and r["point"] == point)
    assert r["tag"] == "SPARE", (module, point)
    return r


# ---- 每種錯誤一處（名稱 → 對 (io, bom) 就地修改） ----
def missing(io_, bom):  # 1 缺漏：BOM 漏列快混池攪拌機，IO 的 3 個點對不到
    bom[:] = [r for r in bom if r["tag"] != "MX-S2103"]


def extra(io_, bom):  # 2 多出：BOM 多一台送水泵 No.3，IO 沒有任何點
    bom.insert(27, {"tag": "P-S4103", "tagged": "Y", "description": "送水泵 No.3，臥式離心泵，55 kW", "drawing": "SYN01-P-004"})


def duplicate(io_, bom):  # 3 重複：AO 備品點誤填成已用過的 tag
    _spare(io_, "6", "5").update(tag="P-S2101.SpdRef", description="PAC 加藥泵 P-S2101 衝程設定 0-100 %")


def naming(io_, bom):  # 4 命名錯：少一個連字號
    _io(io_, "XV-S3102.ZSC")["tag"] = "XVS3102.ZSC"


def case_space(io_, bom):  # 5 大小寫或空白：IO 前置空白＋小寫，BOM 尾端空白
    _io(io_, "P-S4101.Flt")["tag"] = " p-s4101.Flt"
    next(r for r in bom if r["tag"] == "LIT-S4113-1")["tag"] = "LIT-S4113-1 "


def desc_mismatch(io_, bom):  # 6 tag 與描述的設備編號不一致（加碼）
    _io(io_, "B-S3101.Flt")["description"] = "反洗鼓風機 B-S3110 故障"


EDITS = [missing, extra, duplicate, naming, case_space, desc_mismatch]

# 每種錯誤單獨注入時的預期（只列會變的類別；其餘必須維持空）
EXPECT_ALONE = {
    "missing": {"io_unmatched": ["MX-S2103.RUN", "MX-S2103.FLT", "MX-S2103.CMD"]},
    "extra": {},
    "duplicate": {"duplicate_io_tags": {"SYN01:P-S2101.SPDREF": 2}},
    "naming": {"io_unmatched": ["XVS3102.ZSC"], "naming_violations": ["XVS3102.ZSC"]},
    "case_space": {"format_issues": [" p-s4101.Flt", "LIT-S4113-1 "]},
    "desc_mismatch": {"desc_mismatch": [("SYN01:B-S3101.Flt", "B-S3110")]},
}
BASE_BOM_WITHOUT_IO = ["CP-S01", "TK-S2101", "TK-S2201"]


def injected() -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    io_, bom = copy.deepcopy(clean())
    for f in EDITS:
        f(io_, bom)
    return io_, bom


def to_csv(cols, rows) -> bytes:
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def write_injected_fixtures() -> None:
    """重新產生 tests/fixtures/syn01/（只在改了 EDITS 時手動執行）。"""
    INJ.mkdir(parents=True, exist_ok=True)
    io_, bom = injected()
    (INJ / "io_injected.csv").write_bytes(to_csv(IO_COLS, io_))
    (INJ / "bom_injected.csv").write_bytes(to_csv(BOM_COLS, bom))


def test_clean_synthetic_has_no_findings():
    r = ck.check(*clean())
    assert r.findings() == EMPTY
    assert r.bom_without_io == BASE_BOM_WITHOUT_IO  # 控制盤、儲槽本來就沒有 IO 點（資訊）
    assert r.desc_tags_not_in_bom == []
    assert r.mixed_notation == {} and r.identical_scopes == []
    assert (r.io_count, r.bom_count) == (63, 28)
    assert len(r.matched) == 63


def test_clean_synthetic_match_methods():
    r = ck.check(*clean())
    assert r.matched["P-S1101.RUN"] == ("P-S1101", "去後綴")
    assert r.matched["FIT-S1111-1"] == ("FIT-S1111-1", "完整")
    assert r.matched["LAHH-S1112-1"] == ("LIT-S1112-1", "同迴路")


def test_injected_fixture_files_equal_clean_plus_edits():
    """測試副本必須與「乾淨版＋EDITS」完全一致，避免副本被手改而與文件說明脫節。"""
    io_, bom = injected()
    assert ck.load_rows(INJ / "io_injected.csv") == io_
    assert ck.load_rows(INJ / "bom_injected.csv") == bom


def test_injected_all_errors_caught_without_false_positives():
    r = ck.check(ck.load_rows(INJ / "io_injected.csv"), ck.load_rows(INJ / "bom_injected.csv"))
    assert r.findings() == {
        "io_unmatched": ["MX-S2103.RUN", "MX-S2103.FLT", "XVS3102.ZSC", "MX-S2103.CMD"],
        "desc_mismatch": [("SYN01:B-S3101.Flt", "B-S3110")],
        "duplicate_io_tags": {"SYN01:P-S2101.SPDREF": 2},
        "duplicate_addresses": {},
        "naming_violations": ["XVS3102.ZSC"],
        "format_issues": [" p-s4101.Flt", "LIT-S4113-1 "],
    }
    # 「多出」屬資訊類（BOM 有、IO 沒參照），卡片不標紅；與 3 筆預期項目並列
    assert r.bom_without_io == ["CP-S01", "P-S4103", "TK-S2101", "TK-S2201"]
    # 資訊類也不得多報：描述提到、BOM 沒有的只有被刪的 MX-S2103 與描述寫錯的 B-S3110
    assert r.desc_tags_not_in_bom == ["B-S3110", "MX-S2103"]
    assert r.mixed_notation == {} and r.identical_scopes == []
    # 大小寫／空白問題仍可比對，不會被當成缺漏
    assert r.matched["P-S4101.FLT"] == ("P-S4101", "去後綴")
    assert r.matched["LIT-S4113-1"] == ("LIT-S4113-1", "完整")


@pytest.mark.parametrize("edit", EDITS, ids=lambda f: f.__name__)
def test_each_error_alone_only_affects_its_own_category(edit):
    io_, bom = copy.deepcopy(clean())
    edit(io_, bom)
    r = ck.check(io_, bom)
    assert r.findings() == {**EMPTY, **EXPECT_ALONE[edit.__name__]}
    extra_bom = ["P-S4103"] if edit is extra else []
    assert r.bom_without_io == sorted(BASE_BOM_WITHOUT_IO + extra_bom)
    desc_info = {"missing": ["MX-S2103"], "desc_mismatch": ["B-S3110"]}.get(edit.__name__, [])
    assert r.desc_tags_not_in_bom == desc_info
    assert r.mixed_notation == {} and r.identical_scopes == []


def test_injected_report_and_card_show_every_error():
    r = ck.check(ck.load_rows(INJ / "io_injected.csv"), ck.load_rows(INJ / "bom_injected.csv"))
    md = ck.format_report(r)
    for s in ("MX-S2103.CMD", "XVS3102.ZSC", "P-S2101.SPDREF×2", "B-S3110", "' p-s4101.Flt'", "P-S4103"):
        assert s in md, s
    page = ck.report_to_html(md)
    for label in ("IO List 有、BOM 找不到", "tag 與描述的設備編號不一致", "重複的 IO tag", "不符命名規則", "空白或大小寫問題"):
        assert f'<li class="bad"><b>{label}</b>' in page, label
    assert '<li class="ok"><b>重複的 PLC 位址</b>（0）' in page


if __name__ == "__main__":
    write_injected_fixtures()
    print("已寫入", INJ)
