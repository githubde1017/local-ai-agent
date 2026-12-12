# 進度（Open WebUI 評測驅動升級，方案 A）

更新：2026-12-02

## 已完成（有證據）
- IO/BOM 檢查 Tool 0.2.0 與專用模型已裝進正式環境（02_data/verify_20261119.md）
- 評測腳本、審查表產生器、43 項測試（02_data/verify_20261130.md）
- baseline（snowflake-arctic-embed2）：recall@5 0.800、MRR 0.681、p50 0.65 s、p95 0.71 s（02_data/verify_20261124.md）
- embedding 對照（bge-m3）：recall@5 0.900、MRR 0.819、p50 0.65 s、p95 0.84 s（02_data/verify_20261202.md）；正式環境已改回 snowflake

## 決策狀態
- 是否採用 bge-m3：**待 David 決定**。建議先不採用，理由：30 題未審、只差 3 題、只量公開語料；採用需重新向量化所有知識庫（含「噪音」）。
- 實驗知識庫 public-415-bge-m3（aed671c7-d2b3-4ba8-b78f-2a435c614e1b）保留待決定。

## 卡在 David（AI 不能代做）
1. 審 11 題 triage：D:\local-ai-agent\_review\eval_review_triage_11.md（審完才能把題庫標 reviewed）
2. 提供真實案場文件（沒有它，分數不代表實際使用）
3. 決定是否採用 bge-m3、tag 命名規則、門檻
4. 推送 7aed99c 並合併 PR #1

## 之後（等上面解除）
- 審完題後重跑 baseline 與 bge-m3，確認差距是否還在
- 有真實文件後，另建知識庫重跑兩組 embedding
- 下次重建容器時套用 init: true 並驗證 docker stop

## 2026-12-12 追加：改用合成資料推進（David 指示，之後換真實資料）
（2026-12-12 後續：「卡在 David」第 2 項「提供真實案場文件」暫時改用虛構案場 SYN01 代替；真實文件到位後仍要另建知識庫重跑）
- 合成文件包 SYN01：`01_samples/synthetic/SYN01/`（spec 5 頁、P&ID 說明 4 頁、IO List、BOM；PDF＋CSV），副本在 `D:\local-ai-agent\corpus\synthetic_SYN01\`（8708b11）
- 合成評測集 37 題（表格／數字／tag 26 題），`synthetic: true`、`reviewed: false`，錨點自動檢查 0 問題（3a86bcd）
- A4 注入 6 種錯誤的測試副本與測試，全部抓到、無誤報（855dcd2）；pytest 全套 57 passed
- 新增 `scripts/owui_build_kb.py`（676f8c0），尚未對正式環境實跑
- 證據：02_data/verify_20261212.md

### 新卡點（2026-12-12）
- open-webui 容器健康，但 3000 埠轉送消失（health 回 000、docker port 空白）；修復要重啟／重建容器，待 David 決定
- 沒有 `OWUI_API_KEY`：知識庫「案場-SYN01」與合成 baseline 尚未建立／未跑，指令在 verify_20261212.md
- 37 題合成評測集待 David 審：`D:\local-ai-agent\_review\syn01_eval_review_37.md`
（2026-12-12 後續：code-reviewer 審查後修正 owui_build_kb 失敗路徑、補資訊類斷言、修合成資料數字不一致；pytest 全套 60 passed，詳見 verify_20261212.md 追加段）
