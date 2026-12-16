# 變異測試工具速查

每一項都標了查證方式，三種之一：

- **實跑**：在本機實際執行過，寫明日期與版本。
- **文件**：查過官方文件或官方說明，沒有在本機執行；寫明查閱日期。
- **轉述**：出自文章或二手資料，沒有另外查證。

選項名稱會隨版本改變。用之前先以該版本的 `--help` 或官方文件核對，再寫進設定或指令。

## 怎麼選

| 語言／環境 | 優先考慮 | 備註 |
|---|---|---|
| C#（.NET Framework、.NET） | Stryker.NET | 下方有實跑紀錄 |
| JavaScript／TypeScript／Vue | StrykerJS | 搭配 Vitest 要另裝 runner |
| Python（pytest） | mutmut | 官方寫明支援 Windows，但每個變異另開程序、較慢 |
| Python（unittest 或自訂測試指令） | cosmic-ray | 測試指令可自訂 |
| Rust | cargo-mutants | 轉述 |
| Kotlin／Java | PIT（Pitest） | 轉述 |
| 以上都不適用，或範圍很小 | 手動針對性改壞 | 做法見技能主檔 |

## Stryker.NET（C#）

查證：**實跑**，2026-12-07，dotnet-stryker 4.16.0，Windows，被測專案為 .NET Framework 4.8、測試為 NUnit 4；其餘標「文件」者為 2026-12-07 查閱官方文件。

- 安裝：版本庫根目錄的 `.config/dotnet-tools.json` 登記為本機工具，`dotnet tool restore` 後在測試專案目錄執行 `dotnet stryker`。（實跑）
- 設定檔：測試專案目錄的 `stryker-config.json`，常用欄位 `solution`、`project`、`target-framework`、`test-case-filter`、`mutate`、`mutation-level`、`coverage-analysis`、`concurrency`、`reporters`、`thresholds`。（實跑）
- .NET Framework 專案一定要給 `solution`。（文件）
- `test-case-filter` 的語法與 `dotnet test --filter` 相同。（文件）
- 範圍：`mutate` 用 glob，前面加 `!` 排除；結尾可加 `{起..迄}` 指定字元範圍。字元範圍是字元索引不是行號，換行設定不同的機器位置會不同，**不建議用在固定門檻**。（`--help` 實看）
- 用註解圈範圍：`// Stryker disable all : 原因` 之後的變異全部標為忽略，`// Stryker restore all` 之後恢復；另有 `// Stryker disable once <變異類型>` 只作用於下一個語法結構。三行註解放在 namespace 內、與類別宣告同一層時，實測只有 restore 與下一個 disable 之間的類別被測試，原因文字會出現在工具輸出裡。（實跑）
- 只測改動：`--since[:<分支或提交>]`。（`--help` 實看，未實跑）
- 報表：`-r cleartext -r json` 會另外產生 `mutation-report.json`，內含每個變異的檔案、行、欄與狀態，可用來核對範圍。整個專案的報表可能有數十 MB。（實跑）
- 門檻：`thresholds.break`，分數低於它時以結束碼 1 結束。（文件）
- **範圍比對不到檔案時不會失敗**：實測 `mutate` 指向不存在的檔名，工具仍對整個專案產生約 12 萬個候選變異，全部被過濾或因編譯錯誤排除，實際測試 0 個，印出「看起來所有變異都被忽略了」的警告與「無法計算分數」，結束碼 0，`thresholds.break` 不會觸發。（實跑）
- 時間：即使只量一個類別，工具仍會先對整個被測專案產生並編譯變異。實測一個約 12 萬候選變異的專案，只測 17 個變異也要約 3 分半。（實跑）
- 在受限的沙箱裡，方案的平行建置可能無錯誤訊息地失敗；改用單一程序建置，或把建置與突變測試交給沙箱外的一方執行。（實跑，沙箱為 Codex 的工作區寫入模式）

## StrykerJS（JavaScript／TypeScript／Vue）

查證：**文件**，2026-12-07 查閱官方文件，未在本機執行。

- 初始化 `npm init stryker@latest`，執行 `npx stryker run`。
- 搭配 Vitest：安裝 `@stryker-mutator/vitest-runner`，設定 `"testRunner": "vitest"`。
- Vue 單檔元件：官方指南寫明可以變異 `.vue` 裡的 script 區塊，路徑設定可能需要調整；沒有列出其他限制，實際支援程度要試跑確認。
- 範圍：`mutate` 用 glob 與 `!` 排除；可在檔名後加行範圍，例如 `src/app.js:1-11`，但行範圍不能和 glob 寫在同一個樣式裡。
- 增量：`--incremental`（或設定 `"incremental": true`），以上次報表為基準只重測有變的部分；它不是用 git 差異判斷，文件中沒有 `--since`。
- 門檻：`thresholds` 的 `high`、`low` 只影響報表顏色；分數低於 `break` 時以結束碼 1 結束，`break` 預設不設（不會讓建置失敗）。
- 停用：`// Stryker disable [next-line] <變異類型>: 原因` 與 `// Stryker restore`；被停用的變異狀態是忽略，不計分。

## mutmut（Python）

查證：**文件**，2026-12-07 查閱官方 README 與文件，未在本機執行。

- 安裝 `pip install mutmut`；執行 `mutmut run`，用 `mutmut browse` 看結果，`mutmut apply <變異>` 把某個變異套到原始碼上檢視（原始碼要在版控下）。
- 設定：`pyproject.toml` 的 `[tool.mutmut]`（或 `setup.cfg` 的 `[mutmut]`），目前的鍵名有 `source_paths`、`only_mutate`、`do_not_mutate`、`also_copy`、`pytest_add_cli_args` 等。舊文章常見的 `paths_to_mutate`、`tests_dir` 已不在現行文件中。
- 範圍：用 `only_mutate`／`do_not_mutate`，或在指令後給名稱樣式（例如 `mutmut run "my_module*"`）。文件沒有「只變異 git 改動行」的做法。
- 排除：該行結尾加 `# pragma: no mutate`；另有整個區塊與起訖區段的寫法。
- Windows：README 寫明支援；Windows 沒有 fork，每個變異另開一個 Python 程序，比較慢。
- 測試執行器：文件只描述 pytest 的整合方式。

## cosmic-ray（Python）

查證：**文件**，2026-12-07 查閱官方文件，未在本機執行。

- 安裝 `pip install cosmic-ray`。流程依序：`cosmic-ray new-config <設定檔>`、`cosmic-ray init <設定檔> <工作階段檔>`、`cosmic-ray baseline <設定檔>`、`cosmic-ray exec <設定檔> <工作階段檔>`，再用 `cr-report <工作階段檔>` 或 `cr-html <工作階段檔>` 看結果。
- 設定：TOML 的 `[cosmic-ray]` 表，`module-path`（檔案或資料夾路徑）、`timeout`、`excluded-modules`、`test-command`；`test-command` 可以是任意指令，所以 unittest 也能用。
- 範圍：`init` 之後執行過濾工具把不需要的變異標為略過——`cr-filter-git`（只留指定分支以來新增或修改的行）、`cr-filter-pragma`（略過標了 `# pragma: no mutate` 的行）、`cr-filter-operators`（依變異類型名稱排除）。
- Windows：官方文件沒有明確的支援聲明，要試跑確認。

## cargo-mutants（Rust）與 PIT（Kotlin／Java）

查證：**轉述**自技能主檔「來源」列的文章（2026-12-06），未另外查證、未在本機執行。

- cargo-mutants：`cargo mutants --list` 只列清單不執行；`cargo mutants` 執行；`--in-diff <diff 檔>` 只測差異改到的程式；`--shard k/n` 分片；`-j` 平行數；結果在 `mutants.out/`（`missed.txt`、`caught.txt`、`timeout.txt`、`unviable.txt`）；設定檔 `.cargo/mutants.toml` 可用 `exclude_re` 排除並調 `timeout_multiplier`。每個變異都要重新編譯，最直觀但最慢。
- PIT：Gradle 外掛 `info.solidsoft.pitest`，執行 `./gradlew pitest`，報表在 `build/reports/pitest`；有增量分析選項。Kotlin 專案會多出編譯器產生的程式帶來的雜訊。
