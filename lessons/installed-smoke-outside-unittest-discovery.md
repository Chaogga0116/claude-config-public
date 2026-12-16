---
name: installed-smoke-outside-unittest-discovery
description: 安裝後冒煙腳本不在 unittest 探索範圍，全套綠燈帶不到它；改 signal、模式或控制工具介面後要照原樣另跑，卡在前段就等於後段沒測
scope: claude-config
strikes: 1
gate: tests/test_smoke_mode_signals.py
last_hit: 2026-11-06
---

不在 unittest 探索範圍內的安裝後冒煙腳本（claude-config 的 `tests/smoke_installed_dual_cli.py`）不會被全套測試帶到，改了模式判定表的 signal 或模式定義後要另外照原樣跑它；全套綠燈不代表它還能跑。

**Why:** 2026-09-21 `e2fac64` 把 `frontend-only-requirement` 從 micro 模式的 `match_all` 移除，但冒煙腳本的 claim 參數還帶著它。之後兩端 claim 一律回 `UNKNOWN_SIGNAL`，腳本在「競爭 claim」那一步就失敗，後段的 transition、takeover、release 都沒再跑過。全套 `python -B -m unittest discover -s tests -p "test_*.py"` 一直全綠：腳本檔名是 `smoke_*.py`，不符合探索樣式，而且它用的是家目錄已安裝的 helper，只能在安裝後手動跑。直到 2026-11-06 #175（release 結案防呆）合併、安裝後照原樣執行才發現，腳本已經壞了一個半月；修正見 #176（刪 2 行）。

**How to apply:**
- 改到 `dev-team/core/workflow.toml` 的 signal、模式或 match 規則，或改到 `dev_team_control.py` 的 claim／transition／takeover／release 介面時，安裝後照原樣執行 `python -B tests/smoke_installed_dual_cli.py --repo-root <repo 根>`，看到 `ok: true` 才算驗完。
- 冒煙腳本失敗時，先查失敗點在不在這次改動的路徑上。卡在前段時，後段等於沒測，不可宣稱這次改動已通過冒煙。
- 只想確認後段，可以在暫存區複本做最小修正後先跑一次當補充證據，但要明講「原腳本未通過」，再另開修正。
- 機械閘已落成：`tests/test_smoke_mode_signals.py` 把冒煙腳本 claim 用到的 `--mode`／`--signal` 對照兩份 `mode-decision-table.json`，並確認判出的模式等於宣告的模式；signal 改名或判定規則改變時，全套測試就會失敗。它只涵蓋 claim 參數，transition、takeover、release 等後段仍要安裝後照原樣跑腳本。
