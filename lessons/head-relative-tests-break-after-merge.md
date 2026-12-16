---
name: head-relative-tests-break-after-merge
description: 測試不可拿 git show HEAD 或 origin/main 當「改前」基準——未提交時會過，合併後 HEAD 已含改動，main 上永遠失敗；要寫成長期不變式，覆核須在 commit 之後重跑全套
scope: all
strikes: 2
ungateable: 判斷測試是否把「這次 diff 的性質」當成長期不變式需要讀懂語意，regex 擋 git show HEAD 會誤擋正當的 git 測試；靠交接單禁令與 commit 後重跑擋
last_hit: 2026-10-19
---

接線類或設定類測試，不可用 `git show HEAD:<檔>`、`origin/main` 當「改前」基準，去斷言「只多了一組」或「其他都沒變」。
工作樹還沒提交時，這種測試會過；一旦合併，HEAD 就已經包含這次的改動，測試在 main 上永遠是紅的，之後每條分支都會被它卡住。

**Why:**

- 2026-10-15：反斜線閘門的驗收第 5 項（run-20261015-backslash-gate AC5）已經踩過一次，當時把這類測試刪掉了。
- 2026-10-19：PR #93 的 `tests/test_worktree_remove_gate.py` `WiringTests` 又用了同樣的寫法（實作端寫的）。
  - 覆核時跑出 955 項 OK，但那次是在 commit **之前**跑的，所以沒抓到。
  - 合併後，main 上有 4 個 failures。
  - 下一個 PR（#94）把它改成長期不變式才修好。

**How to apply:**

- **寫測試時**：斷言當下就該成立、以後也一直成立的事，不要比對這次 diff。例如：
  - 每份設定恰有一組指向 X。
  - 指令和同檔的 Y 同形。
  - matcher、timeout 等於指定值。
- **交接給其他執行端時**：在封套裡明寫「測試不得用 `git show HEAD`、`origin/main` 當基準」。
- **覆核時**：
  - 看到這種基準寫法，一律退回。
  - 留收據之前，先 commit 到分支，再跑一次全套。在未提交的工作樹裡跑出來的綠燈，不能代表合併後的狀態。
