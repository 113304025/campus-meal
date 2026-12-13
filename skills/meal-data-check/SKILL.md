---
name: meal-data-check
description: 在跑組合比較之前，檢查餐點營養與價格資料的缺值、單位、異常值與飲食標籤。用於每次更新 nutrition.xlsx 或 prices.csv 之後。
---

# 餐點資料合併檢查

## 用途

每次有人修改 `data/raw/nutrition.xlsx`（改營養數值、加店家）或 `data/raw/prices.csv`（補價格）之後，先用這個技能檢查，再跑 `R/compare.R`。
它只負責**找出問題並停下來**，不會自己判斷統計結論是否正確，也不會自動修改原始資料。

## 使用時機

- 補上或修改價格、營養數值之後
- 新增店家或品項之後
- 交件前的最後一次重跑之前

## 輸入

| 欄位 | 說明 |
|---|---|
| `data/raw/nutrition.xlsx` | 營養標示，每店一張工作表，欄位名稱需與 `python/clean.py` 的 `COLUMN_MAP` 一致 |
| `data/raw/prices.csv` | 價格與來源，每個品項一列；店家＋品項必須和 nutrition.xlsx 完全相同 |
| `data/raw/tag_overrides.csv` | 人工修正的飲食標籤（store, item, tag, value, reason） |

## 執行步驟

1. 執行 `python python/clean.py`。
2. 打開 `data/processed/quality_report.csv`，逐店確認以下欄位：
   - `items`：品項數和上一版相比有沒有異常增減。
   - `suspect`：被標為「蛋白質不合理」的品項數。
   - `usable`：可進入組合比較的品項數。
   - `atwater_gap_over_15pct`：4P+4C+9F 與標示熱量差超過 15% 的品項數。
3. 對 `suspect > 0` 或 `atwater_gap_over_15pct > 0` 的店家，回到來源網址逐項核對，把結果寫進「核對狀態與備註」欄。
4. 抽查 `meals_clean.csv` 的 `beef`、`pork`、`spicy`、`meatless` 欄。品名沒有寫出肉類的品項（例如「大麥克」）要加進 `tag_overrides.csv`。
5. 執行 `python -m pytest tests/test_clean.py -q`，全部通過才進下一步。

## 輸出

- `quality_report.csv` 的檢查結果
- 一段文字紀錄：日期、修改了什麼、發現幾個問題、各自怎麼處理

## 必須停止的情況

- 店家＋品項重複（`clean.py` 會直接報錯）：合併後列數會膨脹，不可繼續。
- nutrition.xlsx 與 prices.csv 的品項對不上（`clean.py` 會列出是哪幾項並停止）：不可為了讓程式跑完而刪掉對不上的品項，要先確認是哪一邊的名稱改了。
- 數值欄出現無法轉成數字的文字（例如「約三百」）：不可默默當成 0 或缺值。
- `tag_overrides.csv` 指到不存在的品項：代表品名被改過，要先確認。
- 測試失敗：先找原因，不可為了讓測試通過而修改預期值。

## 禁止事項

- 不可直接修改 `data/raw/` 的原始數值來「修正」異常；應在來源核對後，由負責人更新並記錄理由。
- 不可把估算值（`is_estimated = True`）當成官方標示呈現。
- 不可宣稱任何組合有健康或醫療效果。

## 驗證方式

- `tests/test_clean.py` 的 T01–T06 涵蓋缺值、單位換算、異常值、標籤、問卷統計與合併列數。
- 使用紀錄要附上執行前後的 `quality_report.csv` 差異。

## 使用紀錄（至少兩次，其中一次為異常案例）

| 日期 | 情境 | 發現 | 處理 | 紀錄人 |
|---|---|---|---|---|
| 2026-12-13 | 第一次整合 7 家店 | 新蔬食、咖哩雞肉、鮮蝦水餃換算後每 10 顆只有約 6g 蛋白質，`suspect = 3` | 標為可疑、排除於比較；待組員回官方 LINE 頁核對 | （填寫） |
| 2026-12-13 | 測試「排除牛肉」條件 | 大麥克、吉事漢堡沒被排除，因為品名沒有「牛」 | 加入 `tag_overrides.csv` 並補測試 | （填寫） |
| 2026-12-13 | 營養資料換成新版 `nutrition.xlsx`（價格拆到 `prices.csv`） | 品項數由 121 變 117（新檔沒有雞肉本家）；摩斯「野球牛肉堡」蛋白質由 18.1 變成缺值；兩份資料的 117 個品項名稱完全對得上 | 雞肉本家不納入比較；野球牛肉堡原本就缺價格，不影響結果；新增「品名對不上要停止」的測試 | （填寫） |
| | | | | |
