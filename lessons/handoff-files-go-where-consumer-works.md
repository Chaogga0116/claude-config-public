---
name: handoff-files-go-where-consumer-works
description: 要交給另一個 session 或 repo 接手用的證據與交接檔，預設放到接手端的專案內；規則不准寫入時要先講明原因並讓使用者選，不可自行改放中性位置
scope: all
strikes: 1
last_hit: 2026-10-30
---

交接檔與證據要放在接手端會去找的地方（通常是接手專案內既有的暫存或證據目錄）；如果因為跨專案寫檔禁止而不能放，要先說明原因，並給「這次破例由我放進去」與「交給接手端自己複製」兩個選項，不可默默改放到使用者家目錄等中性位置。

**Why:** 2026-10-30 在 hub session（工作區根）做完 agy 模型比較，改規則的工作已經交給 claude-config session。使用者要求把 REPORT.md 和 answer_key.md 複製到不會被清掉的地方，當時為了避開跨專案寫檔禁止，放到 `Documents\agy-eval-20261030\`，卻沒有說明為什麼不放 claude-config。使用者糾正：應該交接到 claude-config 資料夾裡。之後改成請使用者點選，由接手的 session 自己複製到 `claude-config\_scratch\agy-eval-20261030\`。

**How to apply:** 產出要給別的 session 或 repo 使用時，先確認接手端是誰、它的專案裡證據通常放在哪（例如 claude-config 的 `_scratch\<主題>\`）。可以寫就直接放到那裡；不能寫就在同一則回覆裡講明限制，並用點選讓使用者決定「在這裡破例」或「交給接手端」。交接文字裡的證據路徑要指向接手端專案內的位置，不要只給暫存資料夾或家目錄的路徑。
