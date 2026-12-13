# 資料字典

最後更新：2026-12-13（欄位有變動時請一併修改本檔）

## 1. 原始資料 `data/raw/`（唯讀，不要手動改程式產生的檔案）

### nutrition.xlsx（營養標示，本組整理）

每家店一個工作表（麥當勞、八方雲集、給力盒子、樂坡、麥味登、摩斯），共 117 個品項。

| 欄位 | 型態 | 說明 | 例子 |
|---|---|---|---|
| 品項名稱 | 文字 | 菜單上的名稱，必須和 prices.csv 的 item 完全相同 | 大麥克 |
| 類別 | 文字 | 店家分類，用來判斷主餐／配餐／飲品 | 主餐/漢堡 |
| 份量單位 | 文字 | 營養標示的單位 | 1份、1顆(約30g)、100g |
| 熱量 (kcal) | 數字 | 依「份量單位」；查不到填 `-` | 535 |
| 蛋白質 (g) | 數字 | 依「份量單位」 | 27 |
| 脂質 (g) | 數字 | 依「份量單位」 | 29 |
| 碳水化合物 (g) | 數字 | 依「份量單位」 | 42 |
| 資料狀態與來源 | 文字 | 數值從哪裡整理來的 | 台灣麥當勞公開營養標示整理 |

### prices.csv（價格與來源，以「店家＋品項」和 nutrition.xlsx 合併）

每個品項一列，共 117 列；找不到價格的品項也要有一列，價格留空。用 Excel 開啟、修改後請另存為「CSV UTF-8」。

| 欄位 | 說明 | 例子 |
|---|---|---|
| store、item | 店家、品項，需和 nutrition.xlsx 完全相同；對不上時程式會停止並列出是哪幾項 | 麥當勞、大麥克 |
| price | 單點價格（元）；找不到就留空 | 78 |
| price_unit | 元/份、元/顆（鍋貼水餃論顆賣，程式會乘以 10 顆） | 元/份 |
| price_type | 店家點餐頁／外送平台／第三方整理／未找到 | 第三方整理 |
| price_url、price_note | 價格來源網址與備註（調價、舊價等） | |
| nutrition_source_type | 營養數值的來源類型：官方／店家點餐頁／外送平台／第三方（模擬誤差依此設定） | 官方 |
| nutrition_url、nutrition_note | 營養數值的來源網址與核對備註 | |
| query_date | 查詢日期 | 2026-12-13 |

### survey.csv（偏好問卷，34 份，匿名）

| 欄位 | 說明 | 選項 |
|---|---|---|
| 時間戳記 | Google 表單送出時間 | |
| 1. 平均一餐的預算 | 單選 | 100元以下、100元～150元、150元～200元、200元以上 |
| 2. 最常吃哪一類 | 單選＋其他 | 健康餐盒、便當/自助餐、超商、早餐店、速食餐廳，及自填（韓式、義式、米線） |
| 3. 飲食限制或偏好 | 單選 | 沒有特別限制、不吃辣、不吃牛肉、不吃豬肉、素食（蛋奶素）、全素 |
| 4. 最在意什麼 | 單選 | 口味、價格、吃得飽、蔬菜量、熱量不要太高、蛋白質足夠、上餐速度 |
| 5. 對蔬菜的態度 | 單選 | 每餐都想吃、有的話會選、不特別在意 |
| 6. 最想看到哪些資訊 | 複選，以「;」分隔 | 價格、估算蛋白質、估算熱量、蔬菜份量 |
| 7. 其他想法 | 開放填答 | |

未蒐集姓名、學號、Email 或健康資料。

### tag_overrides.csv（人工修正的飲食標籤）

| 欄位 | 說明 |
|---|---|
| store、item | 店家與品項名稱，需和 nutrition.xlsx 完全相同 |
| tag | beef、pork、spicy、seafood、meatless |
| value | true／false |
| reason | 為什麼要人工修正（例：大麥克是牛肉，但品名沒有「牛」字） |

## 2. 清理後資料 `data/processed/meals_clean.csv`（由 `python/clean.py` 產生）

| 欄位 | 說明 |
|---|---|
| store、item、category | 店家、品項、原始類別 |
| role | main（主餐）、side（配餐）、drink（飲品） |
| pieces | 一份幾顆；鍋貼水餃 = 10，其餘 = 1 |
| price | 一份的價格（元），已乘上顆數 |
| price_unit、price_type | 原始價格單位、價格來源類型 |
| kcal、protein_g、fat_g、carb_g | 一份的營養（已做單位換算） |
| is_estimated | 是否為估算值（營養來源類型 = 估算；目前沒有） |
| nutrition_source_type | 營養來源類型 |
| unit_note | 做了什麼單位換算，例如「營養每100g→假設每顆30g×10顆」 |
| beef、pork、spicy、seafood、meatless | 飲食標籤（關鍵字判斷＋人工修正） |
| has_price、has_kcal、has_protein | 是否有該數值 |
| convertible | 單位能否換算成一份 |
| suspect | 數值可疑（含肉或有餡、每 100g 蛋白質 < 4g） |
| usable | 可以進入比較 = 有價格、有熱量與蛋白質、可換算、不可疑 |
| atwater_gap_pct | 4×蛋白質 + 4×碳水 + 9×脂質 與標示熱量的差距（%） |

其他產出：`quality_report.csv`（各店品項數、缺值數、可疑數）、`survey_summary.csv`（各題比例與 95% Wilson 信賴區間）、`settings.csv`（預設預算與排序方式及依據）。

## 3. R 輸出 `output/`（由 `R/compare.R` 產生）

| 檔案 | 內容 |
|---|---|
| combos_all.csv | 全部 158 個同店組合：main、side、drink 為品項編號（0 = 不選） |
| top_combos.csv | 預算內前 N 名，含模擬 95% 區間（蛋白質 protein_sim_low/high、每 100 元蛋白質 ppd_sim_low/high）、留在前 N 名的機率 prob_in_top |
| pareto.csv | Pareto 前緣上的組合 |
| budget_curve.csv | 各店在預算 60～400 元時可達到的最高蛋白質 |
| rank_stability.csv | 模擬中各組合進入前 N 名的次數 |
| run_info.csv | 這次執行的參數（預算、排除條件、種子、模擬次數） |
| pareto.png、budget_curve.png、top_combos.png | ggplot2 繪製的三張圖，網站首頁使用 |
