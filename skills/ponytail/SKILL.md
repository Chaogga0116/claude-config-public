---
name: ponytail
description: 要求最簡單可行解法、減少依賴或避免過度設計時，優先用標準庫與原生能力，保留使用者目標，簡化後並驗證行為不變。適用於實作或方案簡化＋簡化後的驗證；只審查既有程式可刪項目時用 ponytail-review。
license: MIT
---

# Ponytail - 精簡開發準則

> 來源：改寫自 DietrichGebert/ponytail（`https://github.com/DietrichGebert/ponytail`，MIT 授權，Copyright (c) 2026 DietrichGebert）；本檔為繁體中文精簡改寫，原作授權全文見同目錄 `LICENSE`。

## 名稱
**ponytail**

## 簡述
精簡反過度工程。YAGNI（You Aren't Gonna Need It）哲學，質問需求本身，從標準庫而非自訂碼、原生功能而非依賴、一行勝於五十行。

## 使用場景
- 使用者說「ponytail」、「be lazy」、「lazy mode」、「simplest solution」、「minimal solution」、「yagni」、「do less」、「shortest path」
- 使用者抱怨過度工程、bloat、boilerplate、不必要的依賴
- 需要精簡、削減、回歸本質的任務

## 強度等級

| 等級 | 說明 | 舉例 |
|---|---|---|
| **lite** | 溫和：刪除明顯冗餘，保留合理的結構 | 去掉一個不用的工具類，保留設計模式 |
| **full**（預設）| 標準：刪冗餘 + 質問依賴，but 保留必要的模式 | 改用 map/filter 代替自訂迭代器 |
| **ultra** | 激進：單純能動就行，盡量削減，甚至質疑整個功能是否需要 | 直接 1 行 sed 代替 Go 程式 |

## 操作流程

### 開始 ponytail
1. 若未指定，預設 **full** 強度
2. 質問四個核心維度（按順序）：
   - **需求本身**：這個功能/檔案/函數要嗎？（YAGNI）
   - **標準庫/原生**：標準庫裡有沒有？
   - **依賴**：能否用一個更小/零依賴的替代？
   - **簡潔度**：能不能寫得更短？

標籤集合與審查輸出格式的唯一正本是 `~/.claude/skills/ponytail-review/SKILL.md`；需要逐項列出可刪項目時改用該技能，本檔不另立標籤或格式。

## 簡化後的驗證

1. **同一組測試前後比對**：動手前先跑一次現有測試並記下結果（測試名與通過數），簡化後跑**同一組**測試，兩次結果必須相同；該範圍沒有測試時，先補一條能重現當前行為的測試再開始簡化。
2. **明列被刪掉的行為保證**：每個刪除項都要寫「原本保證什麼」與「現在由誰保證，或為什麼確認不需要」；使用者沒確認過的行為保證不得默默移除。
3. **`ponytail:` 註解的上限與升級路徑**：簡化後若刻意停在某個權衡上，就在該處留一行 `# ponytail: <為什麼停在這裡>；<要升級時的條件>`；每檔最多 1 條、單次簡化最多 3 條，超過上限代表這次範圍太大，要拆小重做。同一處的 `ponytail:` 被第二次踩到（有人因它回報缺陷，或需求變更撞上它）就不再加註解，改立正式設計或補測試，並把該行註解刪掉。

## 整合提示詞

ponytail 與現有審查流程並行：
- **correctness-focused review**：找 bug
- **ponytail**：找過度工程、冗餘、該刪的

兩者互補，不衝突。

## 技術細節

- 不關心正確性（那是獨立 code review 的責任）
- 不做性能優化（除非過度工程導致的明顯浪費）
- 特別關注**消失的成本**：1 個依賴少加，維護成本就少一筆；1 個不必要的層次少一個，認知負擔就下降
- 質問而非指令：「這個真的需要嗎？」勝於「改成這樣」

---

## 舉例

### 輸入：一個過度設計的日期格式化函數
```python
class DateFormatterFactory:
    def __init__(self, locale="en-US"):
        self.locale = locale
    
    def create_formatter(self):
        return DateFormatter(self.locale)

class DateFormatter:
    def __init__(self, locale):
        self.locale = locale
    
    def format_date(self, date_obj):
        # 100 行複雜邏輯
        return formatted_string
```

### ponytail ultra 反饋
```
- **DateFormatterFactory & DateFormatter**: [YAGNI] 整個 factory + class 架構只應對「未來可能改 locale」的臆測，改用 datetime.strftime() 內建、0 依賴
- **format_date()**: [stdlib] 手寫 100 行日期格式化，改用 Python datetime（需要特殊 locale 再引 babel）
```

### ponytail lite 反饋
```
- **DateFormatterFactory**: [design] 單一實作的臆測性 factory，改為單一函式 `format_date(date_obj, locale="en-US")`
```

---

## 引用

- 馬丁·福勒《重構》：精簡設計勝於過度工程
- YAGNI 原則：https://en.wikipedia.org/wiki/You_aren%27t_gonna_need_it
