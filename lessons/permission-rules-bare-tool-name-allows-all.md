---
name: permission-rules-bare-tool-name-allows-all
description: 權限規則 X(*) 新版只涵蓋工作目錄、Write(path) 永不匹配、單斜線從設定來源算起；要整個工具放行只寫工具名
scope: all
strikes: 1
last_hit: 2026-11-04
---

Claude Code 權限 allow 規則要整個工具放行時只寫工具名（`Read`、`Edit`、`Write`），不要寫 `X(*)`；限定路徑只用 `Read(...)`／`Edit(...)`，並照官方權限文件決定錨點。

**Why:** 2026-11-04 Claude Code 開場對使用者層設定報三條警告：`Read(*)`、`Glob(*)`、`Grep(*)` 對預設沒有任何增加。查官方權限文件（https://code.claude.com/docs/en/permissions 的「How path patterns match」「Where a pattern anchors」）：

- 路徑類工具的 `(*)` 是 gitignore 語法的路徑樣式，裸 `*` 錨定工作目錄：`Read(*)` 等於預設，`Edit(*)` 只放行工作目錄內。舊版才把 `X(*)` 視同 `X`。
- `Write(path)`、`NotebookEdit(path)`、`Glob(path)` 規則永不匹配，要管路徑改用 `Edit(...)`／`Read(...)`。這類規則不會跳警告，是靜默失效。
- 單一斜線開頭的 `/path` 錨定設定來源，不是檔案系統根：使用者層設定錨在 `~/.claude/`，專案層與 local 設定錨在主要工作目錄。絕對路徑寫 `//path`（Windows 正規化成 `//c/...`）。
- 不在規則格式表的工具（`WebSearch`、`Agent`、`TodoWrite` 等）只接受裸名稱；`Bash(*)` 與 `Bash` 等價。

claude-config 三個 `settings*.json` 變體因此長期留著 `Write(*)`、`NotebookEdit(*)`、`Write(/root/.claude/tools/**)` 等從未生效的規則，由 claude-config #165–#167 清掉。

**How to apply:**

- 新增或審查任何 `settings*.json`（含專案 `.claude/settings.local.json`）的權限規則：整個工具放行寫裸名稱；限定路徑只用 `Read(...)`／`Edit(...)`，先決定錨點（`//` 絕對、`~/` 家目錄、`/` 設定來源、裸路徑為工作目錄）。
- 看到 `Write(...)`、`NotebookEdit(...)`、`Glob(...)` 帶路徑的規則，一律當無效規則處理：刪除，或改成對應錨點的 `Edit(...)`／`Read(...)`。
- 沒跳警告不代表規則有效：只有「完全多餘」的規則會警告；`Edit(*)` 被縮成工作目錄、`Write(path)` 永不匹配都不會警告。
