---
name: source-only-misses-bare-relative-dead-refs
description: claude-config 的 --source-only 全綠證明不了路徑寫對：反引號裡的裸相對路徑一律當成存在；改到治理清單內的文件，開 PR 前在分支上跑一次完整模式
scope: claude-config
strikes: 1
last_hit: 2026-10-29
---

`governance_check.py --source-only` 的死引用掃描只驗 `~/.claude/` 與 `claude-config/` 開頭的路徑，其餘裸相對路徑一律當成存在（實測連不存在的 `scripts/nope.py` 都判存在）。改到治理清單內的文件（如 `lessons/README.md`、`team/` 下的治理檔）時，source-only 綠燈不能當成路徑正確的證據；開 PR 前要在分支上跑一次完整模式。

**Why:** 2026-10-29 claude-config #156 在 `lessons/README.md:87` 寫了相對 skill 目錄的 `scripts/lessons_kb.py`，source-only 放行並合併進 main；下一支 #157 合併後跑完整 `/governance-check` 才判死引用 FAIL，又開 #158 只為修這一行。完整模式直接掃 repo 內的檔（FAIL 訊息列的是 repo 路徑），合併前在分支上跑就抓得到。

**How to apply:**
- 文件裡寫檔案路徑一律從 repo 根起算（如 `skills/lessons-kb/scripts/lessons_kb.py`），不寫相對所在目錄的短路徑。
- 開 PR 前在分支上跑完整模式的規定，正本見 `team/GOVERNANCE.md` 修法協定第 3 步。
- source-only 只當快速初篩，不寫進 PR 說明當成死引用已驗證。
