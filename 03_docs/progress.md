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
