# claude-config（公開精選版）

## 這是什麼

作者個人 AI 開發工作流（Claude Code 與 Codex）的精選公開版，只收文件型內容：多角色開發團隊的角色定義與流程規範、技能、踩坑經驗。

## 不是什麼

這不是可一鍵安裝的完整設定。本 repo 沒有收錄：

- 安裝程式
- 自動攔截用的 hook
- 控制腳本
- 個人設定檔
- 測試

文件裡會提到 `~/.claude/scripts/dev_team_control.py`、`team/TOOL-ROUTING.md`、`team/GOVERNANCE.md`、`AGENTS.md` 等檔案，它們不在這個 repo，看到時當成設計參考即可。

## 目錄導覽

| 路徑 | 說明 |
|---|---|
| `agents/` | 14 個 Claude Code 子代理角色定義（產品負責人、Scrum Master、架構師、系統設計、產品設計、前端工程、後端工程、測試工程、驗收清單、品質驗收、資安覆核、平台工程、文件撰寫、網路研究） |
| `dev-team/core/` | 同一組 14 個角色的工具中立正本（`roles/`）、流程設定 `workflow.toml`、交接資料格式（`schemas/`） |
| `dev-team/adapters/` | Claude 與 Codex 兩端的轉接設定 |
| `team/WORKFLOW.md`、`team/schemas/` | Claude 端的流程規範（模式決策樹 fix／nano／micro／fast／full、角色、交接契約、G 規則） |
| `codex/` | Codex 版的角色、流程與 dev-team 技能 |
| `skills/` | 10 個技能（見下方「技能一覽」） |
| `commands/` | 3 個斜線指令入口（`dev-team`、`ponytail`、`ponytail-review`） |
| `lessons/` | 13 條跨工具通用的踩坑經驗，一條一個檔 |

## 技能一覽

- `browser-automation`：讀取需要 JavaScript 渲染的網頁、截圖或操作網頁流程。
- `creative-asset-library`：把 AI 剪片、做圖卡留下的一次性腳本整理成可重用的工具庫。
- `deep-research`：拆成不重疊的子問題，平行查證第一手來源的深度研究。
- `gemini-frontend-design`：高質感網頁與 Web App 介面設計。
- `lessons-kb`：搜尋與回報跨工具共用的經驗。
- `lessons-review`：審核經驗庫的草稿與回報。
- `mutation-testing`：用突變測試確認測試真的抓得到寫錯的程式。
- `ponytail`：要求最簡單可行的解法、避免過度設計。
- `ponytail-review`：審查程式裡可以刪掉的複雜度。
- `youtube-summary`：取得 YouTube 字幕並整理成摘要。

## 怎麼用

挑需要的檔案，複製到自己 AI 工具的設定資料夾（例如 Claude Code 的 `~/.claude/agents/`、`~/.claude/skills/`），再依自己的專案改寫。每個技能的觸發時機寫在各自的 `SKILL.md`。

## 授權

MIT，見根目錄 `LICENSE`。

例外：`skills/deep-research` 與 `skills/gemini-frontend-design` 改寫自 Google Gemini DemoLab（`google-gemini/demolab`），依 Apache-2.0 授權，授權全文在各自資料夾的 `LICENSE`。

`skills/ponytail` 與 `skills/ponytail-review` 改寫自 DietrichGebert/ponytail（`https://github.com/DietrichGebert/ponytail`），依 MIT 授權，原作版權聲明在各自資料夾的 `LICENSE`。
