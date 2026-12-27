# SYN01 合成文件包（虛構案場）

> **合成資料，之後換真實資料。** 本資料夾所有工程名稱、設備、數值都是虛構的，不含任何真實公司、業主或人名。
> 2026-12-12 David 指示：真實案場文件尚未提供前，先用合成資料推進 A1–A4；真實文件到位後另建「案場-<代號>」並重跑。

## 內容

| 檔案 | 種類 | 頁數／列數 | 用途 |
|---|---|---|---|
| SYN01_spec_excerpt.pdf | 儀控規範摘錄 | 5 頁 | 知識庫 |
| SYN01_PID_narrative.pdf | P&ID 說明文字 | 4 頁 | 知識庫 |
| SYN01_IO_List.pdf | IO List 表格版 | 3 頁（列 2–73） | 知識庫 |
| SYN01_BOM.pdf | BOM 表格版 | 1 頁（列 2–31） | 知識庫 |
| SYN01_io_list.csv | IO List | 72 列（63 個非 SPARE 點） | IO/BOM 檢查 Tool 輸入 |
| SYN01_bom.csv | BOM | 30 列（28 個有 tag 品項） | IO/BOM 檢查 Tool 輸入 |

- PDF 的「列」欄＝CSV 以 Excel 開啟時的列號（第 1 列為欄名），評測集的「工作表＋列號」以此為準。
- 欄位沿用既有定義，沒有新增：IO 用 `site,panel,controller,rack,module,point,tag,description,signal_type`（公開語料 io_list.csv 的子集）；BOM 用 `tag,tagged,description,drawing`（公開語料 equipment_list.csv 的子集）。
- tag 寫法沿用 `owui_tools/iobom_check.py` 的 `DEFAULT_TAG_PATTERN` 與既有測試（設備 `P-S1101`＋點號後綴 `.Run`；儀表迴路 `FIT-S1111-1`）。這不是 David 確認過的命名規則。
- 乾淨版以檢查 Tool 跑過：「需要處理」全部 0；資訊類「BOM 有、IO 沒參照」3 筆（CP-S01、TK-S2101、TK-S2201，屬預期）。

## 重新產生

```powershell
py -3.10 -I scripts/make_synthetic_syn01.py --copy-to D:/local-ai-agent/corpus/synthetic_SYN01
```

PDF 由 Microsoft Edge 無頭模式列印（字型用新細明體；微軟正黑體抽字會變成康熙部首）。重新產生後 PDF 的位元組會不同（內含建立時間），內容相同。

## 相關檔案
- 評測集：`03_docs/eval/syn01_draft.jsonl`（`synthetic: true`、`reviewed: true`；37 題於 2026-12-27 由 AI 依 David 授權審查）
- 注入錯誤的測試副本：`tests/fixtures/syn01/`
