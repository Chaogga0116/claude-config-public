---
name: runbook-commands-must-run-as-written
description: 文件或修法說明叫人「執行某指令」時，要照寫的就能跑：先查該指令的必要參數，必要輸入寫明從哪裡取得
scope: all
strikes: 1
last_hit: 2026-10-29
---

寫進文件、修法說明或操作步驟的指令，讀者照抄就要能執行。寫「執行 X」之前先看 X 的參數定義（argparse、`--help`），必要參數一律寫出來，並寫明它的值從哪裡取得。

**Why:** 2026-10-29 claude-config #152 在 governance-check 的 FAIL 修法清單補「受管能力同步」，原文寫「未結束交易照訊息執行 `recover`」。但 `sync_capabilities.py recover` 必須帶 `--transaction`，照做會直接失敗。撰寫端交給覆核端的封套裡自己就列了「`recover` 需要 `--transaction`」，卻沒回頭對照文件；首輪覆核判退，多花一次修正驗收（約 6 萬 token）。工具印出的提示（「先執行 recover」）只是指引，不代表指令可以不帶參數。

**How to apply:**
1. 文件裡每個「執行 X」都對照 X 的參數定義，確認必要參數都有寫。
2. 必要參數的值要寫明來源，例如「從 `pending.json` 的 `transaction` 取路徑」，不要寫「照訊息」。
3. 自己在封套、筆記裡列過的限制，交付前逐條回頭比對文件有沒有寫進去。
