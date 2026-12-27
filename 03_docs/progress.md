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
（2026-12-13 後續：3000 埠已由主控修復（7391bce），health 200、只綁 127.0.0.1:3000；spec 已追加合成 SYN01 與評測 key 兩條例外）

## 2026-12-13 追加
- O4（spec #32）：在執行中的容器內以 SYN01 乾淨版、注入版呼叫已安裝的 IO/BOM Tool，與 pytest 期望逐字相同（e35dbe3）。走的是替代路徑（直接呼叫函式），判定**部分通過**；API／網頁路徑待有 key 後補驗。
- O5：owui_build_kb 改成先上傳並輪詢處理狀態，全部成功才建知識庫（ea1bf5f）；離線測試 10 項。對正式環境實跑未驗證（沒有 key）。
- 決策（AI 自主）：Tool 實測用 docker exec 加暫存 DATA_DIR／STATIC_DIR，不用一次性容器，因為主控指定在現有容器內做。理由與副作用紀錄見 verify_20261213.md。
- 仍卡在 David：建 `OWUI_API_KEY`（之後由 AI 建「案場-SYN01」、跑合成 baseline、補 #32 API 實測）；審 37 題合成評測集。
（2026-12-13 後續：key 已由 David 建好。AI 已建「案場-SYN01」（id 5cc4bfb0-a664-4dcf-abfc-2fe659afa8b9，4 檔、1024 維）；合成 baseline recall@5 0.973、MRR 0.813、p50 0.66 s、p95 0.76 s，重跑一致。#32 經 API 確認已安裝 Tool 與 repo 版相同，但經模型呼叫的路徑因 VRAM 上限未驗。bge-m3 對照要改正式全域 embedding，所以未做。仍待 David：審 37 題）
（2026-12-13 後續：本段之前的「卡在 David」清單以此為準。目前待 David：
(1) 審 37 題 `D:\local-ai-agent\_review\syn01_eval_review_37.md`；
(2) #32 經模型呼叫的路徑：接受替代路徑，或騰出約 5 GB VRAM 讓 AI 用 qwen2.5:7b 實測；
(3) 6 筆懸空 knowledge_file（11-24 的遺留）要不要刪；
(4) bge-m3 是否採用（對照要暫改全域 embedding）；
(5) push 與 PR）

## 2026-12-27 追加：David 的決定（上面 12/13 的待辦清單以此為準）
- #32：接受替代路徑結案。經模型呼叫 Tool 的路徑沒有實測過，之後若要驗需騰出約 5 GB VRAM。
- bge-m3：先不做對照，維持現有 embedding。
- PR #1：2026-12-20 已合併進 main（aebe344）。
- 6 筆懸空 knowledge_file：David 同意刪除方向，動手前先給清單確認；尚未刪。
  唯讀盤點：3 筆指向已刪的知識庫 59ba0ecf（2026-11-24 建）、3 筆指向 7225e39f（2026-12-02 建，不是先前寫的 11-24 遺留）；對應的 3 個 PDF 都還在，且仍屬於 public-415 與 public-415-bge-m3。
- 仍待 David：審 37 題與 11 題、tag 命名規則、真實案場文件。
（2026-12-27 後續：David 看過清單後同意，6 筆懸空 knowledge_file 已刪，備份與驗證見 verify_20261227.md）
（2026-12-27 後續：SYN01 37 題已由 AI 依 David 授權審完，recall@5 0.973、MRR 0.831；11 題其實在 2026-12-02 已由 David 審過，上面「審 37 題與 11 題」的待辦都結案。仍待 David：tag 命名規則、真實案場文件）
（2026-12-27 後續：公開語料 30 題全部定稿，其中 19 題由 AI 依 David 授權審查。重跑評測 snowflake recall@5 0.800、MRR 0.714；bge-m3 recall@5 0.900、MRR 0.836，差距仍是 3 題，見 verify_20261227.md。embedding 維持現狀）
