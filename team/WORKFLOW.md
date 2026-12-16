# dev-team WORKFLOW

<!-- 由 scripts/render_dev_team.py 產生；禁止手改；來源 SHA-256: 3e33f0ff0cbe25ec6c7f48270cf0b49bb8ae83d4f513d1d7c16e57b60f4872b9 -->

- Schema：`1.0.0`
- 版本：`1.2.0`
- 預設語言：`zh-Hant`

## 執行端路徑（claude）

- `active_run_file`：`.dev-team/active-run.json`
- `artifact_file`：`.dev-team/runs/{run_id}/artifacts/phase{phase}_{role}.md`
- `control_helper`：`~/.claude/scripts/dev_team_control.py`
- `handoff_file`：`.dev-team/runs/{run_id}/handoffs/phase{phase}_{role}.json`
- `legacy_handoff_file`：`.claude/outputs/phase{phase}_{role}.md`
- `legacy_state_file`：`.claude/loop-state.md`
- `readback_file`：`.dev-team/runs/{run_id}/readback.json`
- `run_brief_file`：`.dev-team/runs/{run_id}/run-brief.json`
- `run_root`：`.dev-team/runs/{run_id}`
- `schema_dir`：`~/.claude/team/schemas`
- `state_file`：`.dev-team/runs/{run_id}/state.json`
- `workflow_file`：`~/.claude/team/WORKFLOW.md`

## 輕量模式協定

control = receipt 的模式（Nano、Fix）不呼叫控制工具的 claim、guard、validate-handoff、transition、renew、takeover、release，也不寫 active_run_file、state_file、handoff_file。開工前：以 ledger-status 唯讀確認該功能群 forced_full 不為 true，為 true 時改走 Full 並以 claim 建 run；確認 active_run_file 不存在，存在時不得開工並回報目前 leader；在 .dev-team/runs/{run_id}/acceptance.md 寫下逐條可執行的驗收清單。實作完成後：由非作者（Fix 為 qa，Nano 為主持者）逐條執行並把結果寫回清單；全部 passed 才以 review_receipt.py record 對全部變更檔產生驗證收據，real_entry 寫清單路徑與實際驗收指令摘要，任一條未通過不得產收據。完成＝清單全數 passed，且最新收據與 HEAD 相符。

## 唯一 leader 控制協定

本端 `control_helper` 是 `~/.claude/scripts/dev_team_control.py`。執行命令前必須把 `{control_helper}` 與 `{project}` 等佔位符替換為絕對路徑或實際值；不得把大括號原樣送入命令。

本節只適用 control = leased 的模式。

所有命令都必須取得 exit code `0` 且解析出單筆 JSON；任何非零 exit code、非 JSON 或 `ok` 不為 `true` 都代表沒有取得相應權限，必須立即停止。

1. 查詢：

   `python "{control_helper}" status --project "{project}"`

2. Pre-flight 與必要確認完成後才可 claim：

   `python "{control_helper}" claim --project "{project}" --run-id {run_id} --task-id {task_id} --functional-group {functional_group} --workflow-digest 3e33f0ff0cbe25ec6c7f48270cf0b49bb8ae83d4f513d1d7c16e57b60f4872b9 --actor-id {actor_id} --driver claude --session-id {session_id} --mode {mode} --signal {signal}`

   只有 JSON `code` 為 `CLAIMED` 時，本執行端才成為 leader；`ACTIVE_RUN_EXISTS` 時不得委派任何角色。

3. 每次委派新角色、接收角色成果、執行 leader 自有檔案寫入或其他受控工作前，都要用最近一次成功交易回傳的完整 fencing 執行 guard：

   `python "{control_helper}" guard --project "{project}" --run-id {run_id} --state-version {state_version} --lease-generation {lease_generation} --actor-id {actor_id} --session-id {session_id}`

   只有 JSON `code` 為 `GUARD_OK` 才能繼續；租約過期、fencing 衝突或狀態不一致時，舊 leader 必須立即停止，不得接收成果或再委派角色。

4. 接收角色成果後、任何 transition 前，都要用同一份完整 fencing 唯讀驗證本次 handoff：

   `python "{control_helper}" validate-handoff --project "{project}" --handoff-file "{handoff_file}" --run-id {run_id} --state-version {state_version} --lease-generation {lease_generation} --actor-id {actor_id} --session-id {session_id}`

   只有 JSON `code` 為 `HANDOFF_VALID` 才能送出 transition；驗證失敗是唯讀結果，不得藉此改寫 active_run_file 或 state_file。transition 仍會在同一把控制鎖內重新驗證。

5. Phase、status、completed stages 與 next action 只能透過 transition 更新；`--complete-stage` 可依本次完成數量重複提供：跨階段前進必須以 `--complete-stage` 帶上剛完成的 stage，`--status completed` 與 release 前必須所有 stage 都已完成，違反時控制工具拒絕寫入。run 狀態只有 `active`、`blocked`、`completed` 三個可由 transition 指定，三者可互相轉換；`released` 只由 release 寫入。已 `completed` 的 run 轉回 `active` 或 `blocked` 視為重開，控制工具照樣寫入，但輸出會多帶 `notice`（`code` 為 `RUN_REOPENED`），release 前必須再以 `--status completed` 標回完成。

   `python "{control_helper}" transition --project "{project}" --run-id {run_id} --state-version {state_version} --lease-generation {lease_generation} --actor-id {actor_id} --session-id {session_id} --handoff-file "{handoff_file}" --status {status} --current-phase {phase} [--complete-stage {stage_id}] --next-action "{next_action}"`

   transition 會在同一把控制鎖內重驗 fencing、handoff schema、狀態與全部證據路徑；只有 JSON `code` 為 `TRANSITIONED` 才算推進成功，後續必須使用新 fencing。

6. 在租約到期前，以最近一次成功回傳的完整 fencing 欄位續租：

   `python "{control_helper}" renew --project "{project}" --run-id {run_id} --state-version {state_version} --lease-generation {lease_generation} --actor-id {actor_id} --session-id {session_id}`

7. 只有 `status` 顯示租約已到期時，才可用該次回傳的完整 fencing 欄位接手：

   `python "{control_helper}" takeover --project "{project}" --run-id {run_id} --state-version {state_version} --lease-generation {lease_generation} --actor-id {actor_id} --session-id {session_id} --new-actor-id {new_actor_id} --new-driver claude --new-session-id {new_session_id}`

   只有 JSON `code` 為 `TAKEN_OVER` 時，新執行端才成為 leader；任何 fencing 衝突都必須停止。新 leader 在任何受控工作前仍須先取得 `GUARD_OK`。

8. 完成時先以 completed handoff 取得 `HANDOFF_VALID`，再 transition 為 `completed`；完成或明確放棄主持後，以最近一次成功回傳的完整 fencing 欄位釋放：

   `python "{control_helper}" release --project "{project}" --run-id {run_id} --state-version {state_version} --lease-generation {lease_generation} --actor-id {actor_id} --session-id {session_id}`

`TRANSITIONED`、`RENEWED`、`TAKEN_OVER` 會更新 fencing；後續命令不得沿用舊值。租約預設為 3600 秒，leader 必須在到期前續租。

## 相容鏡像

- 每次更新共享 `state_file` 時，必須同步更新 `legacy_state_file`（`.claude/loop-state.md`）相容鏡像。
- `handoff_file` 的 JSON 是交接契約正本；`legacy_handoff_file`（`.claude/outputs/phase{phase}_{role}.md`）僅保留相容摘要。

## 協作不變量

- `authority_file`：active_run_file
- `concurrent_write_policy`：非目前主導者不得推進 Phase、改寫狀態或分派新工作。
- `leader_claim_policy`：control = leased 的模式：完成 Pre-flight 與必要確認後、委派任何角色前，執行端必須透過共用控制交易，在專案排他鎖內建立 state_file 並原子發布 active_run_file。只有整筆交易成功者能成為 leader；檔案已存在時不得另開 run 或委派工作，必須回報目前 leader。
- `leader_guard_policy`：目前 leader 在每次委派新角色、接收角色成果、執行 leader 自有檔案寫入或推進工作前，必須用最近一次成功交易回傳的完整 fencing 執行唯讀 guard。只有租約未過期、兩份狀態一致且回傳 GUARD_OK 時才能繼續；任何失敗都必須立即停止主持與後續分派。
- `leader_release_policy`：只有目前 leader 能以最近一次成功交易回傳的完整 fencing，在專案排他鎖內原子關閉 active_run_file，再保存 released state。只有整筆交易成功回傳後才算釋放；失敗時不得自稱已釋放。
- `leader_renewal_policy`：只有 active_run_file 記錄的 actor_id、session_id、state_version 與 lease_generation 全部相符時才能續租；交易須在專案排他鎖內先原子更新權威 active_run_file，再同步 state_file。若中斷，以 active_run_file 為準修復鏡像。
- `leader_scope`：project
- `maximum_active_leaders`：1
- `role_policy`：所有具名角色都是非 leader 執行者；不得取得或更新 leader 租約、推進 Phase、改寫控制狀態、啟動其他角色或子代理。需要研究或追加工作時，只能在交接資料中向 leader 提出請求。
- `state_transition_policy`：Phase、status、completed_stages 或 next_action 只能透過共用 transition 交易更新；leader 必須先以同一份完整 fencing 對本次 handoff 執行唯讀 validate-handoff，只有 HANDOFF_VALID 才可送出 transition；transition 必須帶同一 handoff_file，並在同一把控制鎖內重新驗證完整 fencing、有效租約、canonical schema、handoff 狀態與所有 output/evidence 路徑後，才遞增 state_version、先原子更新 active_run_file、同步 state_file，並把新 fencing 回傳給 leader。
- `state_update`：每次狀態轉換都以遞增版本號原子寫入。
- `support_role_policy`：角色提出研究請求，由唯一 leader 委派 web-researcher；支援角色不進入固定 Phase，也不得成為主導者。
- `support_roles`：["web-researcher"]
- `takeover_policy`：前任 leader 明確釋放後，新執行端使用一般 claim；只有目前時間已晚於 leader.lease_expires_at 時，另一執行端才能以 active_run_file 的既有 run_id、state_version、actor_id、session_id 與 lease_generation 為完整 fencing 執行 takeover。租約仍有效時一律拒絕，交易失敗也不得接手。
- `upgrade_policy`：dev-team 控制工具、workflow 或 handoff schema 升版前，操作者必須逐一確認所有共用該安裝根的已知 project 都是 status=idle；安裝器沒有全域 project 登錄可自動枚舉。active run 必須由原安裝完成並 release；若使用者明確作廢，仍須先用原安裝依 takeover/release 契約關閉，再以新安裝重開。不得在 run 中途切換控制工具、workflow 或 handoff schema。

## 條件式角色

Pre-flight 必須逐一評估條件式角色；只委派命中者並在 run 狀態記錄角色與理由。條件式角色不進入固定 mode stage，也不得自行加入流程。

### `product-designer`

- 任一觸發：使用者流程或資訊層級改變；版面、互動狀態或視覺回饋改變；需要新增或調整無障礙行為
- 插入路徑：需求完成後、acceptance-lister 與前端實作前產出設計契約。

### `security-reviewer`

- 任一觸發：認證、授權或祕密值處理改變；涉及財務資料、個人資料、檔案上傳或動態 SQL；外部介接、信任邊界或依賴曝險改變
- 插入路徑：設計完成後先產出威脅模型；實作完成後、qa 前由非實作者再次覆核。

### `platform-engineer`

- 任一觸發：建置、封裝、IIS 或 CI/CD 改變；環境設定、部署清單或交付檔案改變；監控、健康檢查或回復流程改變
- 插入路徑：涉及交付設計時於實作前加入；建置或部署變更完成後、qa 或 finalization 前驗證。


## 不可變條件

### single-leader

- 聲明：control = leased 的模式：每個專案在任一時間至多有一個有效 active run，因此同一任務不可能同時有兩位 leader。
- 驗證：active_run_file 是唯一權威租約；只有原子 claim 或符合 fencing 前置條件的 takeover 能改變 leader。

### atomic-leader-claim

- 聲明：control = leased 的模式：執行端不得先自稱 leader 再補寫狀態；必須先取得 active_run_file 的排他 claim。
- 驗證：任何角色委派前，active_run_file 與 run-state 都已存在且通過 schema，兩者的 run_id、leader 與 state_version 一致。

### pinned-workflow

- 聲明：run 建立時固定 workflow digest，中途不得靜默切換規則版本。
- 驗證：每份工作封套與交接資料的 workflow_digest 都等於 state_file 所記錄值。

### file-handoff

- 聲明：角色交棒只傳遞檔案參照與結構化摘要，不傳遞完整上游對話。
- 驗證：下游工作封套僅列必要輸入檔案，交接資料符合 handoff schema。

## Pre-flight

- `ambiguous_question_limit`：1
- `confirmation_bypass`：使用者已明確要求直接執行時可略過再次確認。
- `confirmation_required`：true
- `no_match_action`：只詢問一個最關鍵問題，取得答案後重新判定。
- `report_fields`：["mode", "reason", "role_path", "on_demand_roles", "on_demand_reasons", "token_estimate"]

## 模式決策樹

判定語意：

- 必須全部符合：全部條目命中才通過；空陣列視為不設限。
- 至少一項符合：至少一個條目命中才通過；空陣列視為不設限。
- 排除條件：任一條目命中即排除該模式；此條先於其他條件評估，任何情況都不跳過。
- 充分條件：任一條目命中即直接判定該模式，跳過 match_all 與 match_any；但不跳過 excludes。空陣列表示該模式沒有充分條件。
- 評估順序：依 mode_evaluation_order 逐一評估，取第一個通過的模式；全部未通過時不得自行選定模式，依 preflight.no_match_action 處理。
- 未知 signal：未宣告的 signal 一律視為未命中；判定輸入只接受本檔已定義的 signal id，出現未定義 id 即為輸入錯誤並拒絕判定。

### Fix（`fix`）

由受影響層的實作者先在回報症狀的同一層重現，並列出修好後第一次會執行到的寫入與回呼，再修正；由 qa 依原驗收標準驗證。

- 優先序：`10`
- 必須全部符合：需求是修正既有缺陷；根因已知或可直接定位受影響層
- 至少一項符合：只影響前端；只影響後端；影響範圍已明確
- 排除條件：需要新增架構決策；需要新增資料結構；需要跨模組部署設計
- 充分條件：無
- Token 預估：`實測 n=2（run_usage billable）：約 0.5M–5.7M token`
- 控制：`receipt`（輕量模式協定）
- 需確認：`是`

階段：

1. `implementation`／Phase `1`／`select_one`：frontend-engineer, backend-engineer
2. `verification`／Phase `2`／`sequential`：qa

### Nano（`nano`）

由一位最合適的實作者直接完成，不啟動規劃角色。

- 優先序：`20`
- 必須全部符合：預估變更不超過三個檔案；不新增介面契約；不新增或修改資料結構
- 至少一項符合：單一前端變更；單一後端變更；小型設定或文件變更
- 排除條件：根因已知的純缺陷修正；需要多角色規劃；需要部署設計
- 充分條件：無
- Token 預估：`尚無實測，逐案估算`
- 控制：`receipt`（輕量模式協定）
- 需確認：`是`

階段：

1. `implementation`／Phase `1`／`select_one`：frontend-engineer, backend-engineer, doc-writer

### Micro（`micro`）

以最小產品路徑完成需求、清單、實作與驗收；層別無關，前端或後端皆可。

- 優先序：`30`
- 必須全部符合：預估變更四至二十個檔案；不涉及後端介面、資料結構或部署
- 至少一項符合：介面功能；互動流程；純前端應用；後端邏輯或服務變更
- 排除條件：任何後端介面變更；任何資料結構變更；跨模組部署
- 充分條件：無
- Token 預估：`尚無實測，逐案估算`
- 控制：`leased`（唯一 leader 控制協定）
- 需確認：`是`

階段：

1. `requirements`／Phase `0`／`sequential`：product-owner
2. `acceptance`／Phase `1`／`sequential`：acceptance-lister
3. `implementation`／Phase `2`／`select_one`：frontend-engineer, backend-engineer
4. `verification`／Phase `3`／`sequential`：qa

### Fast（`fast`）

完成需求、架構、詳細設計、驗收清單、並行實作、測試與最終驗收。

- 優先序：`40`
- 必須全部符合：涉及後端介面或資料結構；範圍限於單一模組
- 至少一項符合：新增或調整後端介面；新增或調整資料結構；單模組前後端串接
- 排除條件：多模組且包含部署工作
- 充分條件：無
- Token 預估：`實測 n=5（run_usage billable）：中位數約 11.8M，範圍約 0.85M–17.8M token`
- 控制：`leased`（唯一 leader 控制協定）
- 需確認：`是`

階段：

1. `requirements`／Phase `0`／`sequential`：product-owner
2. `architecture`／Phase `1`／`sequential`：architect, system-designer, acceptance-lister
3. `implementation`／Phase `2`／`coordinated_parallel`：frontend-engineer, backend-engineer, test-engineer
4. `verification`／Phase `3`／`sequential`：qa

### Full（`full`）

在 Fast 路徑上加入階段收斂、Sprint 管理與完整文件交付。

- 優先序：`50`
- 必須全部符合：需求跨多個模組；包含部署或完整交付工作
- 至少一項符合：需要多階段收斂；需要同步完整文件；需要切分多個 Sprint
- 排除條件：無
- 充分條件：需要切分多個 Sprint
- Token 預估：`實測 n=1（run_usage billable，單一 Sprint 分段）：約 1.1M token`
- 控制：`leased`（唯一 leader 控制協定）
- 需確認：`是`

階段：

1. `requirements`／Phase `0`／`sequential`：product-owner, scrum-master
2. `architecture`／Phase `1`／`sequential`：architect, system-designer, acceptance-lister, scrum-master
3. `implementation`／Phase `2`／`coordinated_parallel`：frontend-engineer, backend-engineer, test-engineer, doc-writer
4. `verification`／Phase `3`／`sequential`：qa
5. `finalization`／Phase `4`／`sequential`：doc-writer, scrum-master

## 角色

- `acceptance-lister`（驗收清單設計者）：需要把需求與契約轉成可觀測、可執行的驗收清單時使用，供品質驗收逐項判定。；tier=`reasoning`；write_scope=`artifacts`
- `architect`（架構師）：需要技術選型、模組邊界或跨模組架構決策時使用；依需求與現有技術棧提出取捨。；tier=`reasoning`；write_scope=`artifacts`
- `backend-engineer`（後端工程師）：需要實作或修正 API、服務邏輯與資料存取時使用，依系統契約與驗收清單完成後端。；tier=`implementation`；write_scope=`task_files_and_artifacts`
- `doc-writer`（文件撰寫者）：需要撰寫或更新操作說明、API 文件或交付指南時使用，依最終實作提供可驗證且不洩漏祕密的文件。；tier=`implementation`；write_scope=`task_files_and_artifacts`
- `frontend-engineer`（前端工程師）：需要實作或修正網頁、表單、互動狀態與前端串接時使用，依介面契約與驗收清單完成。；tier=`implementation`；write_scope=`task_files_and_artifacts`
- `platform-engineer`（平台工程師）：建置、封裝、環境設定、部署或監控回復有變更時按流程啟用，設計並驗證交付流程；不因此取得部署授權。；tier=`implementation`；write_scope=`task_files_and_artifacts`
- `product-designer`（產品設計師）：使用者流程、資訊層級、畫面互動或無障礙行為有變更時按流程啟用，產出可實作與驗收的設計契約。；tier=`reasoning`；write_scope=`artifacts`
- `product-owner`（產品負責人）：需求含糊、需要界定範圍或排優先序時使用，轉成使用者故事、需求規格與業務驗收條件。；tier=`reasoning`；write_scope=`artifacts`
- `qa`（品質驗收者）：需要依既定驗收清單確認交付或重驗缺陷時使用，逐項提供證據；不自行新增驗收條件。；tier=`implementation`；write_scope=`artifacts`
- `scrum-master`（流程收斂者）：流程選定 Full 模式、需要管理階段閘門與衝刺收斂時使用；簡單任務不單獨啟用。；tier=`reasoning`；write_scope=`artifacts`
- `security-reviewer`（資安覆核員）：認證授權、敏感資料、外部信任邊界或高風險流程有變更時按流程啟用，建立威脅模型並獨立覆核。；tier=`reasoning`；write_scope=`artifacts`
- `system-designer`（系統設計者）：需要把架構決策細化成 API、資料結構或關鍵流程契約時使用，讓實作與測試有共同依據。；tier=`reasoning`；write_scope=`artifacts`
- `test-engineer`（測試工程師）：需要新增單元、整合或缺陷回歸測試時使用，依專案現有測試棧建立可重跑的品質證據。；tier=`implementation`；write_scope=`task_files_and_artifacts`
- `web-researcher`（外部研究者）：需要查證最新外部事實、官方文件或比較來源時由主導者委派，附來源與日期；不代替主導者決策。；tier=`economy`；write_scope=`none`

## 結構化交接契約

- `~/.claude/team/schemas/active-run.schema.json`（有效 run 排他租約）：必要欄位 `schema_version`、`workflow_digest`、`run_id`、`task_id`、`state_version`、`state_file`、`leader`、`claimed_at`、`updated_at`
- `~/.claude/team/schemas/handoff.schema.json`（角色交接資料）：必要欄位 `schema_version`、`workflow_digest`、`run_id`、`task_id`、`state_version`、`leader_actor_id`、`lease_generation`、`status`、`from`、`to`、`output_files`、`constraints`、`blockers`、`struggle`、`verification`、`unresolved_risks`、`payload`
- `~/.claude/team/schemas/leader-lease.schema.json`（主導權租約）：必要欄位 `actor_id`、`driver`、`session_id`、`lease_generation`、`lease_expires_at`
- `~/.claude/team/schemas/maturity-ledger.schema.json`（dev-team 專案成熟度台帳）：必要欄位 `schema_version`、`groups`、`imports`、`created_at`、`updated_at`
- `~/.claude/team/schemas/readback.schema.json`（Phase 2→3 North Star 需求回讀）：必要欄位 `schema_version`、`workflow_digest`、`run_id`、`task_id`、`north_star_digest`、`items`、`recorded_at`、`recorded_by`
- `~/.claude/team/schemas/run-brief.schema.json`（run 契約）：必要欄位 `schema_version`、`workflow_digest`、`run_id`、`task_id`、`mode_decision`、`north_star`、`stop_conditions`、`dispatches`、`created_at`、`updated_at`
- `~/.claude/team/schemas/run-state.schema.json`（run 狀態）：必要欄位 `schema_version`、`workflow_digest`、`run_id`、`task_id`、`state_version`、`status`、`mode`、`current_phase`、`leader`、`completed_stages`、`next_action`、`created_at`、`updated_at`
- `~/.claude/team/schemas/task-envelope.schema.json`（工作封套）：必要欄位 `schema_version`、`workflow_digest`、`run_id`、`task_id`、`state_version`、`role_id`、`leader`、`cwd`、`protected_assets`、`write_authorized`、`token_budget`、`allowed_paths`、`task`、`output`、`constraints`、`success`、`memory`、`priority`、`effort`、`dependencies`、`fallback`、`north_star`、`stop_conditions`

## 規則

### G1 Pre-flight 確認

- 觸發：任何多角色流程啟動前。
- 動作：依 mode_evaluation_order 判定最低成本模式，逐一評估 on_demand_role_triggers，回報模式、理由、固定角色路徑、命中的條件式角色與 token 預估；除非使用者已要求直接執行，否則等待一句確認。
- 驗證：run 狀態保留模式判定、使用者確認、命中的條件式角色與逐角理由；未命中的條件式角色沒有被分派，且確認前沒有角色工作被分派。

### G2 檔案中繼

- 觸發：任何角色產出需要交棒時。
- 動作：將成果寫入 artifact_file，將逐項驗證結果、證據檔與 unresolved_risks 寫入結構化 handoff_file；下游只接收必要檔案路徑。無法自行持久化的角色由目前主導者代為寫入。
- 驗證：leader 以 validate-handoff 確認交接符合 schema、驗證檢查與未解風險完整，且所有 output_files 與 evidence_file 都在 project 內並存在；只有 HANDOFF_VALID 的必要檔案路徑可交給下游。control = receipt 的模式以驗收清單與驗證收據取代 handoff_file 與 validate-handoff。

### G3 實際技術棧優先

- 觸發：實作既有專案。
- 動作：以目標 repo 的實際技術棧、現有慣例與專案規則為準；只有全新專案才採用另行登記的預設。
- 驗證：工作封套明列目標技術棧，實作未擅自替換既有框架。

### G4 外科手術修改

- 觸發：修改既有程式碼。
- 動作：只改任務必需範圍，不重排、不順手重構、不混入無關清理。
- 驗證：差異範圍可直接對應工作封套；明顯超界時由 qa 退回。

### G5 端到端驗收

- 觸發：新增資料來源或介面端點。
- 動作：驗收清單至少包含一條從產生到實際被消費的完整鏈。
- 驗證：只有產生端、沒有消費端的項目不得標記完成。

### G6 死碼清除

- 觸發：新路徑取代舊路徑。
- 動作：同次移除舊碼，或標示淘汰並登記後續移除工作。
- 驗證：搜尋被取代符號；仍被執行路徑引用且無淘汰標記時不通過。

### G7 執行路徑必跑

- 觸發：修改外部指令呼叫、介面旗標或外部服務整合。
- 動作：驗收至少執行一次真實 smoke test，將方法、命令、exit code、結果與證據檔寫入 verification.checks；執行環境不具備必要能力時記為 not_run，並在 environment_note 說明缺少的能力。
- 驗證：completed handoff 至少有一筆 passed 的真實 smoke test，且該檢查具有 project 內既有 evidence_file，或記錄非空 command 與 exit_code 0；failed 或 not_run 不得標成 completed，模擬結果不能取代真實驗證。control = receipt 的模式改以驗收清單中該條 passed 的實際指令與 exit code 為證。

### G8 工作樹隔離

- 觸發：兩位以上實作者並行修改檔案。
- 動作：每位實作者使用獨立工作樹，目前主導者依相依順序整合。
- 驗證：沒有兩位實作者在同一工作樹競寫同一檔案。

### G9 停止條件與實作分離

- 觸發：實作 Phase 準備收尾。
- 動作：工作封套附上機器可驗證的停止條件，交由非實作者判定；每輪把 verification.round、逐項結果、證據檔與未解風險寫入 handoff。驗證失敗不得完成；環境無法執行時以 not_run 加 environment_note，並保持 partial 或 blocked；連續三輪未通過即升級給使用者。
- 驗證：實作者沒有自我宣告完成；validate-handoff 回傳 HANDOFF_VALID，verification.round 是正整數且可量測返工輪次，返工封鎖只讀 verification.rework_limit，completed 的所有檢查均為 passed。control = receipt 的模式改以驗收清單逐條結果與驗證收據判定。

### G10 合併請求交付

- 觸發：Fast 或 Full 模式準備交付。
- 動作：使用功能分支與合併請求，內容附驗收狀況；使用者完成合併才算交付。任何模式都不得未經確認推送主分支。
- 驗證：交付資料含分支、合併請求與使用者確認紀錄。

### G11 run 狀態快照

- 觸發：control = leased 的模式建立 run、每個 Phase 結束、leader 續租、接手、釋放或完成。
- 動作：建立 run 時依 leader_claim_policy 完成共用控制交易；每次受控工作前依 leader_guard_policy 驗證主導權，每次 transition 前依 state_transition_policy 驗證 handoff，Phase 與進度只透過受控交易更新。完成時先驗證 completed handoff、transition 為 completed，再依 leader_release_policy 關閉 active run。
- 驗證：所有 control = leased 的模式都能只依 active_run_file、state_file 與已驗證交接檔安全接續；transition 未在同一控制鎖內重新取得有效 fencing 並驗證 handoff 時，controller 不會改寫 active_run_file 或 state_file。

### G12 驗收認證直通

- 觸發：qa 驗證需要登入的介面。
- 動作：使用該專案規則檔指定的服務端金鑰 header，值由環境設定取得；header 名稱不寫在本檔。禁止取得、顯示或記錄使用者密碼。
- 驗證：驗收紀錄只顯示認證方式與結果，不包含祕密值。

### G13 工作封套九維檢查

- 觸發：目前主導者準備分派任何角色工作。
- 動作：確認 task、output、constraints、success、memory、priority、effort、dependencies、fallback 九個維度皆明確，task.scope 為可枚舉項，並附上有推導類別的 token 上限。
- 驗證：分派必須經由控制工具的 dispatch 交易完成：封套符合 task-envelope schema、token_budget 上限有效、north_star 與 run 契約檔封存值逐字一致、至少一條可判定的停止條件；Phase 3 以上另須有合法需求回讀產物並列入封套輸入；任一項不符即不寫入分派事件，該角色的成果也無法通過 transition。control = receipt 的模式封套九維仍須明確，但不經 dispatch 交易。

### G14 證據前置

- 觸發：目前主導者準備分派 reasoning 角色時。
- 動作：分派前先以直接工具完成機械性證據蒐集（資料結構正本、外部系統對照物的解碼、既有實作位置），產出單一證據檔並列入封套 memory.input_files；同時列出仍未確認且會改變設計結論的項目，逐一自行解掉才分派。分派 scrum-master 核對階段出口或結案時，證據另含控制工具 audit-run 對該 run 的輸出（核對階段出口帶 --through-phase，結案不帶），原樣存到 run_root 的 checks 之下並列入同一封套的 memory.input_files；輸出之後 run 狀態又有變動就重跑。
- 驗證：該 stage 的角色成果沒有因為主導者事後補充的事實而需要整份重出；發生時記為返工並在 handoff 的 struggle 登記根因與缺漏的證據項。scrum-master 核對階段出口或結案的封套，memory.input_files 列有 run_id 與 state_version 和分派當下一致的 audit-run 輸出；拿不到輸出時封套寫明原因。

### G15 前例優先

- 觸發：需求涉及目標 repo 內已存在同類功能。
- 動作：設計前先搜尋已上線的同群模組，把可沿用的檔案位置、寫法與結論寫入證據檔；沿用既有實作模式，不重新發明。
- 驗證：設計產物明列所參照前例的檔名與行號，或明寫查無前例。

### G16 過載換道

- 觸發：受託執行端回報伺服器過載或其他與工作內容無關的終端錯誤。
- 動作：第一次失敗即改變執行條件（降模型層或換執行端），不得在相同條件下重試；同一角色連續三次未取得成果即停止分派並回報使用者。
- 驗證：handoff 的 struggle.attempts 逐次記錄該次改變了哪一項執行條件；沒有兩次 attempts 的執行條件完全相同。

### G17 契約與改動量相稱

- 觸發：產出設計契約或實作契約時。
- 動作：契約只寫實作者需要的結論與改動點，推導過程與證據留在證據檔；契約篇幅與預估改動範圍相稱。
- 驗證：契約的每一節都能對應到封套 task.scope 的項目；無法對應者移入證據檔。

### G18 晚發現範圍預設延後

- 觸發：North Star 封存後才發現、且會擴大範圍的落差。
- 動作：預設不納入本 run，附納入的代價與風險回報使用者，由使用者明示才擴大；未擴大者寫成獨立 run 的接續文件並登記於 run 紀錄。
- 驗證：run 契約的 North Star 未被改寫；擴大範圍的決定在 run 紀錄留有使用者裁定，未擴大者留有接續文件路徑。

### G19 改前快照與回復點

- 觸發：任何工作階段開始時，以及 control = leased 的模式建立 run（claim）時。
- 動作：以暫存 index 把整棵工作樹含未追蹤檔寫成 commit 物件，掛到 refs/snapshots/<kind>/<id>，不動 HEAD、index 與工作區，也不推送；claim 另把 head、snapshot_ref、dirty_files、foreign_dirty_files 與 lkg 寫入 run 契約的 baseline，髒檔不在宣告的 scope 內時拒絕建立 run，除非主導者附理由裁定繼續；封套 fallback.on_failure 必含以 baseline.snapshot_ref 為來源的 git restore 回復指令。control = receipt 的模式以工作階段快照 refs/snapshots/session/<session_id> 為回復來源。
- 驗證：髒樹上 claim 後 refs/snapshots/run/<run_id> 存在且 git restore --source 能還原所點名的檔案；外來髒檔被逐一列出，繼續的裁定與理由留在 run 契約；dispatch 對缺少回復指令的封套不寫入分派事件；超過 14 天的 refs/snapshots 由工作階段開始時的快照工具清除。
