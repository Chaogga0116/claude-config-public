---
name: ponytail-review
description: 審查既有程式、差異或設計中可刪除的複雜度、冗餘抽象與不必要依賴，逐項附位置及替代方案。適用於「這寫得太複雜、哪些可以刪」；一般正確性、資安或效能審查不適用。
---

# Ponytail-Review - 過度工程審查工具

> 來源：改寫自 DietrichGebert/ponytail 的 `/ponytail-review`（`https://github.com/DietrichGebert/ponytail`，MIT 授權，Copyright (c) 2026 DietrichGebert）；本檔為繁體中文精簡改寫，原作授權全文見同目錄 `LICENSE`。

## 名稱
**ponytail-review**

## 簡述
專注刪除過度工程。找出**該刪的東西**：重新發明的標準庫、不必要的依賴、過度抽象、死代碼、預留的柔軟性（通常永不使用）。

與 `/code-review`（找 bug）互補，不重疊。

## 使用場景
- 使用者說「review for over-engineering」、「what can we delete」、「is this over-engineered」、「simplify review」
- 用戶在 PR 或代碼中呼叫 `/ponytail-review`
- 需要刪減複雜性、簡化架構、去依賴的審查

## 執行方式

### 掃描維度（按優先序）
1. **[YAGNI]** — 整個功能/模組/檔案不必存在嗎？
2. **[stdlib]** — 重新發明了標準庫？
3. **[deps]** — 依賴過重、能用更輕的替代嗎？
4. **[design]** — 設計過度抽象、預留過多柔軟性嗎？
5. **[brevity]** — 寫法太繁瑣，能更直白嗎？

### 輸出格式

**大改動**用清單格式：
```
## 推薦簡化

| 優先序 | 項目 | 問題 | 推薦動作 |
|---|---|---|---|
| HIGH | `/path/to/file:line` | [YAGNI] 整個 module 沒用 | 刪除 |
| HIGH | `func_name()` | [stdlib] 重新發明 map | 改用內建 |
| MED | `some_class.py` | [design] 5 層抽象過度 | 擴寬粒度 |
```
優先序值域為 HIGH／MED／LOW，`問題` 欄用上方「掃描維度」的五個標籤。

**單檔或提示詞**用既有的一行式格式：**一行一個發現**，每行格式：
```
- **location**: [TAG] what to cut / what replaces it
```

範例：
```
- **src/utils/DateFormatterFactory.ts**: [YAGNI] 整個 factory pattern 未用，改用 datetime.strftime()
- **backend/models/BaseModel.py:15–40**: [design] 5 層繼承鏈用於一個欄位驗證，改用 @dataclass + Pydantic
- **frontend/components/Button.vue**: [deps] tailwindcss 但只用基本顏色，改用 css-in-js 或 inline
```

## 注意事項

- ⛔ **不審查正確性**：bug、邏輯錯誤 → `/code-review` 負責
- ⛔ **不做性能優化**：除非過度設計造成的明顯浪費
- ✅ **質問而非指令**：「為什麼需要這個？」勝於「改成這樣」
- ✅ **給替代方案**：若刪，說清楚用什麼取代
- ✅ **按優先序排**：先高優先、後低優先

## 整合提示詞

ponytail-review 與現有流程：
- **同步執行**：與 `/code-review` 並行，兩份獨立報告
- **相同目標**：提升代碼品質
- **分工明確**：
  - **correctness/security/perf**: `/code-review`
  - **simplicity/deletion**: `/ponytail-review`

## 舉例

### 輸入：一個複雜的管理員儀表板
```typescript
// AdminDashboard.vue
<template>
  <div class="admin-dashboard">
    <AdminMenuBar />
    <AdminSidebar />
    <AdminBreadcrumb />
    <AdminContent />
    <AdminFooter />
  </div>
</template>

<script setup lang="ts">
// 50 行設定 3 個深層 store，只為了顯示使用者名字
const adminStore = useAdminStore()
const userStore = useUserStore()
const systemStore = useSystemStore()

const userName = computed(() => 
  systemStore.config.userProfile?.name ?? userStore.current?.name ?? 'Guest'
)
</script>
```

### ponytail-review 反饋
```
- **AdminDashboard.vue**: [YAGNI] 4 個子組件（MenuBar/Sidebar/Breadcrumb/Footer），只是排版，改用單一 Layout + slot
- **store setup（50 行）**: [design] 3 個 store 解析一個使用者名字，改用單一 API 呼叫 + 本地 state
- **computed userName**: [brevity] 3 層 fallback 邏輯太複雜，改成後端保證有值，或簡單的 || 操作
```

### 優化後的代碼
```typescript
// AdminDashboard.vue（簡化）
<template>
  <AdminLayout>
    <AdminContent :user-name="userName" />
  </AdminLayout>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
const userName = ref('Guest')

onMounted(async () => {
  const user = await api.getUser()
  userName.value = user.name || 'Guest'
})
</script>
```

---

## 引用
- YAGNI：https://en.wikipedia.org/wiki/You_aren%27t_gonna_need_it
- Over-engineering pitfalls：https://en.wikipedia.org/wiki/Overengineering
