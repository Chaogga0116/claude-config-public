---
name: lessons-kb
description: 搜尋跨工具共用教訓、寫未審核草稿、回報錯誤與使用評分，並分診或結案本機訊號。解題前查經驗、發現教訓缺漏或誤導、用完教訓回饋時使用；正式條目整理改用 lessons-review，不處理專案待辦或單一工具私有記憶。
---

# lessons-kb — 共用教訓庫動作

腳本是本 skill 目錄下的 `scripts/lessons_kb.py`，只需 Python 3.11+ 標準庫。下列指令從本 skill 目錄執行；從其他位置執行時改用腳本的絕對路徑並加引號。預設教訓庫為 `~/.claude/lessons`，測試可用環境變數 `LESSONS_DIR` 指到隔離目錄。

## 使用時機

- 解題前先 `search`，不只看 SessionStart 注入的同 scope 標題。這是模型要主動執行的步驟，沒有自動搜尋 hook。
- 確認是真實、跨工具通用的教訓才 `learn`；先搜尋避免重複。同一錯再犯使用 `--merge-into`。專案狀態或單一工具怪癖不收。
- 發現條目錯誤、過期、重複或缺知識時 `report`，不要直接把未審核的判斷改進正本。
- 用完某條教訓，有幫助或造成誤導就 `feedback`；這也需要模型主動執行。
- 需要盤點時 `triage`；需要逐項決定與改正式條目時交給 `/lessons-review`。

## 指令

```powershell
python scripts/lessons_kb.py search 中文 關鍵字 --limit 5
python scripts/lessons_kb.py search 測試 --scope claude-config
python scripts/lessons_kb.py learn --source codex --name check-before-write --description "寫入前核對狀態" --scope all --body-file "草稿內文.md" --session "本場代號"
python scripts/lessons_kb.py learn --source claude --name check-before-write-followup --description "寫入前核對狀態" --scope all --body-file "草稿內文.md" --merge-into check-before-write
python scripts/lessons_kb.py report check-before-write --type wrong --detail "與目前行為不同，附重現證據"
python scripts/lessons_kb.py report missing-topic --type missing --detail "缺少這類事故的處理經驗"
python scripts/lessons_kb.py feedback check-before-write --score 1 --comment "這次避免了覆蓋"
python scripts/lessons_kb.py feedback check-before-write --score -1 --comment "依照內文操作會誤導"
python scripts/lessons_kb.py triage --days 30 --limit 20
python scripts/lessons_kb.py resolve sig-實際訊號代號 --action fixed --note "已依裁決修正"
python scripts/lessons_kb.py prune --older-than 30
```

`草稿內文.md` 須先寫好 UTF-8 內文，格式依 `lessons/README.md`（規則一句、事故原因、套用做法）；`check-before-write` 是範例代號，回報／打分要換成搜尋所得的既有代號。`resolve` 的代號從 `triage` 的 `id` 或 `signal_ids` 取得，可一次給多個；`--action` 可選 `fixed`、`rejected`、`merged`、`noted`。

搜尋不分大小寫，中文用子字串，多關鍵字全部命中才列入；description／name／內文每個關鍵字分別加 3／2／1 分。未給 scope 搜全部；指定 repo 包含該 repo 與 all，指定 all 只搜 all。結果的 `scope` 是清單，草稿帶 `unverified: true`。查無結果會記一筆 miss。`learn` 的相似查找另將描述依空白與中英標點拆詞，含中文的片段切成相鄰兩字，連同代號各段去重後，任一命中正本或草稿即依分數取前五項供參考；拒絕同名條目與跨日期、來源的同名草稿，合併時另取草稿代號，以 `--merge-into` 指定既有目標。

所有輸出都是 JSON，成功 exit 0、輸入錯誤 exit 2、訊號或草稿寫入失敗 exit 1。**寫入的草稿要經 `/lessons-review` 才進正本**。report、feedback、miss 與 resolve 只記在本機 inbox 的 signals.jsonl，不同步、不進版控。搜尋查到時在本機 inbox 的 `usage.jsonl` 追加一行使用紀錄，不同步、不進版控；寫不進去時搜尋仍 exit 0，輸出多 `usage_error`。

分診列出 drafts、open_reports、negative_feedback、misses、stale、helpful，每類都有 `items`、真實 `total`、`has_more`；有截斷就提高 `--limit` 再取，不把第一頁當全貌。回報不受日期限制，打分與 miss 只看 `--days` 期間內未結案訊號；打分按條目算淨分，miss 按查詢文字去重。壞行跳過並回報 `bad_lines`。helpful 只供參考，不代表自動升級條目。

## 沙箱寫不進去時

工具會把要保存的完整 JSON 行印在 stdout 並 exit 1；草稿失敗時含完整 `content`。保留該輸出，交由使用者或有權限的 claude-config session 轉存：訊號追加到安裝位置的 `inbox/signals.jsonl`，草稿依 `path` 將 `content` 存成 UTF-8 Markdown。prune 失敗的 `content` 是清理後的完整訊號檔，須依裁決取代原檔，不可當新訊號追加。不要宣稱已寫入，也不要自行繞過沙箱或改寫家目錄權限。
