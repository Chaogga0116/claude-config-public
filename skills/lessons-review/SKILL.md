---
name: lessons-review
description: 分診共用教訓庫、整理回報與打分及待審草稿，對照既有教訓，依使用者裁決修正、收錄、合併或丟棄並更新索引。要求審核教訓、處理回報負評或教訓 inbox 積壓時使用；一般信箱整理不適用。
---

# lessons-review — 共用教訓分診與整理

草稿在 `~/.claude/lessons/inbox/`（安裝位置，Claude 與 Codex 的 Stop hook 都寫這裡）；教訓正本在 claude-config repo 的 `lessons/`。條目格式與草稿格式的正本都是 `lessons/README.md`，本 skill 不複述欄位規則。

## 開始前

- **收錄與併入要改 claude-config repo。** 依工作區層 `AGENTS.md` 的「跨專案寫檔禁止」，本 session 的專案根不是 claude-config 時，只做步驟 1 的列出與建議，寫檔前請使用者切到 claude-config 開 session。
- 先 `git status` 確認 claude-config 沒有別的 session 正在改 `lessons/`。

## 步驟

0. **先分診**：在相鄰的 `lessons-kb` skill 目錄執行 `python scripts/lessons_kb.py triage`（其他位置用腳本絕對路徑）。依六類列編號清單；全部 `total` 為零就回報後結束。有 `has_more` 就提高 `--limit` 取得完整清單，有 `bad_lines` 要說明有壞行未納入。helpful 只列參考，不自動修改或結案。
1. **列出 inbox**：每份草稿列出檔名、`description`、`scope`、`source`、`date`，有 `merge_into` 的一併列出；再對照 `lessons/INDEX.md` 標出疑似同一錯的既有條目。沒有草稿仍繼續處理其他分診類別。
2. **逐條讓使用者選**（一次一條，由使用者決定，不代選；可附你的建議與理由）：
   - **收錄為新條目**：依 README 的條目格式，在 `lessons/` 頂層建 `<name>.md`——保留 `name`、`description`、`scope`，刪掉草稿專用欄位（`source`、`session`、`date`、`merge_into`），補 `strikes: 1` 與 `last_hit:`（草稿的 `date`）。`name` 不得與既有條目重複；內文去掉第一人稱與任何工具私有記憶的連結。
   - **併入既有條目**：目標是草稿的 `merge_into` 或使用者指定的條目。該條目 `strikes` 加 1、`last_hit` 改成草稿的 `date`（不得晚於今天），在 **Why:** 補一句這次的事故，不整段貼草稿；`description` 需要改寫時一併改。
   - **丟棄**：不是真正的糾正、重複、或只屬單一工具的怪癖（改記到該工具的私有記憶）。
3. **處理完的草稿一律從 inbox 刪除**（收錄、併入、丟棄都刪；inbox 在安裝位置、不進版控）。
4. **有收錄或併入就重生索引**：在 claude-config 根目錄執行 `python scripts/lessons_index.py`。它讀不到某檔的 `description` 會拒寫並列出檔名，照 README 補齊後重跑。
5. **strikes 到 2 的條目**：依記憶規則（全域 `CLAUDE.md`「記憶規則」）同場落成機械檢查並在 frontmatter 寫 `gate: <路徑>`；無法機械化就寫 `ungateable: <理由>`。缺這一步體檢會判 FAIL。已有 `gate` 的條目又被併入，代表閘門沒擋住，一併檢查閘門。
6. **驗證**：`python scripts/governance_check.py --source-only` 的「共用教訓庫」項必須 OK。

## 其他分診類別的決策

每個動作都先取得使用者確認，一次一項，可附證據與建議，不代選。變更條目與索引同樣受「跨專案寫檔禁止」約束；開始前的唯讀列出與建議也包含這些類別。

| 類別 | 先查證 | 供使用者決定 |
|---|---|---|
| open_reports | 對照回報細節、條目與重現證據 | 修正條目／刪除條目／回報無效；missing 確有缺漏就引導寫草稿 |
| negative_feedback | 看條目內文是否誤導、正負評的證據 | 修正，或依裁決降級為有條件適用並註明限制；不自動重設 strikes |
| misses | 查是否缺知識，或只是搜尋用詞不同 | 缺知識就引導以 lessons-kb learn 寫草稿；用詞問題就改 description 並重生索引 |
| stale | 查 last_hit 與 reviewed 都超過 90 天的條目是否仍有效 | 保留就在 frontmatter 寫 `reviewed: <今天>`（已有就更新日期）並在內文註記查證日期與理由，或刪除；不把查證當再犯而更新 last_hit 或 strikes |
| helpful | 看近期使用證據 | 僅供參考，無須因正評改條目 |

任何新增、刪除、合併或 description 改動後都重生索引並驗證。處理完回報、負評或 miss 後，從 triage 取該項的 `id`／全部 `signal_ids`，在 lessons-kb 目錄執行 `python scripts/lessons_kb.py resolve <實際代號...> --action fixed --note "裁決與處理結果"`；駁回用 rejected、合併用 merged、已知悉或引導寫草稿用 noted。尚未完成的項目不結案。草稿與過期條目沒有訊號代號，完成它們的原有處理即可。

## 收尾

- 經使用者確認後，在 lessons-kb 目錄執行 `python scripts/lessons_kb.py prune`，只清掉結案超過 30 天的訊號；最後再跑 triage，回報尚未處理的項目與壞行數。寫入失敗依 lessons-kb 的 JSON 轉存退路，不宣稱已結案。
- 教訓條目的增刪改走本 skill 即可；改的是 `lessons/README.md` 的格式規範時才走 `~/.claude/team/GOVERNANCE.md` 的修法協定。
- repo 的改動要經安裝流程同步到 `~/.claude/lessons/` 才會在 SessionStart 注入；回報時提醒使用者尚未安裝。
