# 人工檢查紀錄

> **怎麼填**：做完一項就在 GitHub 網頁上編輯這個檔案（右上角鉛筆圖示），填入結果後按 Commit。
> GitHub 會自動記下**誰、什麼時候**改了哪一格，這就是人工檢查的痕跡。不要事後一次補完，也不要替別人填。
> 發現錯誤時，不要直接改掉：先在「備註」寫下原本的值與來源的值，再到 GitHub 開一個 Issue，修正後在 Issue 寫上修正的 commit。

## 1. 資料抽查（回原始來源核對）

抽樣方式：`python python/sample_checks.py`，可比較品項依店家分層、每家隨機抽 2 個，亂數種子 115。重跑會抽到同樣的品項。

核對方法：點「營養來源」「價格來源」連結，找到同一個品項，把網頁上的數字填進「來源顯示」欄。

- 八方雲集的鍋貼：表上是 **10 顆**的合計，來源網頁通常是**每顆**或每 100g，要先換算（每顆 × 10；每 100g 則 × 0.3 × 10）。
- 「一致？」填：一致／不一致／來源找不到。價格差 5 元以內、蛋白質差 1g 以內可算一致（價格會隨時間與門市變動）。
- 營養數值以 `data/raw/nutrition.xlsx` 為準，價格與來源網址在 `data/raw/prices.csv`。發現錯誤時改這兩個檔案，再跑 `bash run_all.sh`。

<!-- 由 python/sample_checks.py 產生：每家 2 個，seed 115，共 12 個 -->
| # | 店家 | 品項 | 表上價格 | 表上蛋白質 (g) | 營養來源 | 價格來源 | 來源顯示價格 | 來源顯示蛋白質 | 一致？ | 核對人 | 日期 | 備註 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 麥當勞 | 滿福香雞堡加蛋 | 58 元 | 20 | [官方](https://www.mcdonalds.com/tw/zh-tw/sustainability/good-food/nutrition-calculator.html) | [第三方整理](https://dailydietitian.com.tw/%E9%BA%A5%E7%95%B6%E5%8B%9E%E8%8F%9C%E5%96%AE-%E5%83%B9%E7%9B%AE%E8%A1%A8-%E6%9C%80%E6%96%B0%E6%B4%BB%E5%8B%95-app%E5%84%AA%E6%83%A0-%E6%9C%9F%E9%96%93%E6%96%B0%E5%93%81/) |  |  |  |  |  |  |
| 2 | 麥當勞 | 原味麥脆雞(腿) | 68 元 | 17 | [官方](https://www.mcdonalds.com/tw/zh-tw/sustainability/good-food/nutrition-calculator.html) | [第三方整理](https://kikinote.net/160952) |  |  |  |  |  |  |
| 3 | 八方雲集 | 韭菜鍋貼 | 70 元（10 顆） | 27 | [官方](https://page.line.me/clc2378m/showcase/77912195930954) | [第三方整理](https://roo.cash/blog/8way-menu/) |  |  |  |  |  |  |
| 4 | 八方雲集 | 咖哩雞肉鍋貼 | 70 元（10 顆） | 29 | [官方](https://page.line.me/clc2378m/showcase/77912195930954) | [第三方整理](https://roo.cash/blog/8way-menu/) |  |  |  |  |  |  |
| 5 | 給力盒子 | 南加州烤雞腿餐盒 | 250 元 | 48 | [外送平台](https://www.foodpanda.com.tw/restaurant/v09f/get-power-gei-li-he-zi-dun-nan-dian) | [外送平台](https://www.ubereats.com/tw/store/get-power-%E7%B5%A6%E5%8A%9B%E7%9B%92%E5%AD%90-%E5%90%88%E6%B1%9F%E5%BA%97/zELxUO9EX1yGQ7N4JlKX_g) |  |  |  |  |  |  |
| 6 | 給力盒子 | 椒鹽水煮雞胸餐盒 | 208 元 | 43 | [外送平台](https://www.foodpanda.com.tw/restaurant/v09f/get-power-gei-li-he-zi-dun-nan-dian) | [外送平台](https://www.ubereats.com/tw/store/get-power-%E7%B5%A6%E5%8A%9B%E7%9B%92%E5%AD%90-%E6%96%B0%E5%9F%94%E5%BA%97/x61vZkmoWyeElIFWriSs7g) |  |  |  |  |  |  |
| 7 | 樂坡 | 海陸白肉蛋白(無飯) | 299 元 | 53 | [店家點餐頁](https://shop.ichefpos.com/store/GKLWCweL/ordering) | [外送平台](https://www.ubereats.com/tw/store/%E6%A5%BD%E5%9D%A1-bon-box-%E5%8D%97%E4%BA%AC%E4%B8%89%E6%B0%91%E5%BA%97/RiXQiVduTAaiaZtebw7yxQ) |  |  |  |  |  |  |
| 8 | 樂坡 | 檸香巴沙魚弁當 | 198 元 | 25 | [店家點餐頁](https://shop.ichefpos.com/store/GKLWCweL/ordering) | [外送平台](https://www.ubereats.com/tw/store/%E6%A5%BD%E5%9D%A1-bon-box-%E4%BF%A1%E7%BE%A9%E6%B0%B8%E6%98%A5%E5%BA%97/r2rEZOt7WwOtv1Bq65U6DA) |  |  |  |  |  |  |
| 9 | 麥味登 | 原塊嫩雞起司蛋白堡 | 115 元 | 43 | [官方](https://www.mwd.com.tw/index.php?code=list&ids=15) | [第三方整理](https://roo.cash/blog/mywarmday-menu-article/) |  |  |  |  |  |  |
| 10 | 麥味登 | 陽光嫩雞餐 | 95 元 | 31.8 | [官方](https://www.mwd.com.tw/index.php?code=list&ids=13) | [第三方整理](https://roo.cash/blog/mywarmday-menu-article/) |  |  |  |  |  |  |
| 11 | 摩斯 | 摩斯豬排堡 | 65 元 | 14.7 | [第三方](https://dailydietitian.com.tw/%E6%91%A9%E6%96%AFmos%E7%87%9F%E9%A4%8A%E6%88%90%E5%88%86-%E7%86%B1%E9%87%8F-%E8%9B%8B%E7%99%BD%E8%B3%AA/) | [第三方整理](https://www.money101.com.tw/blog/%E6%9C%80%E6%96%B0%E6%91%A9%E6%96%AF%E6%BC%A2%E5%A0%A1%E8%8F%9C%E5%96%AE-%E6%97%A9%E9%A4%90-%E7%8F%8D%E7%8F%A0%E5%A0%A1-%E8%92%9F%E8%92%BB%E5%83%B9%E9%8C%A2) |  |  |  |  |  |  |
| 12 | 摩斯 | 薯條(小) | 35 元 | 2.4 | [第三方](https://dailydietitian.com.tw/%E6%91%A9%E6%96%AFmos%E7%87%9F%E9%A4%8A%E6%88%90%E5%88%86-%E7%86%B1%E9%87%8F-%E8%9B%8B%E7%99%BD%E8%B3%AA/) | [第三方整理](https://twcoupon.com/bmenu-%E6%91%A9%E6%96%AF%E6%BC%A2%E5%A0%A1-menu%E8%8F%9C%E5%96%AE%E5%83%B9%E6%A0%BC.html) |  |  |  |  |  |  |

**抽查結果摘要**（全部填完後寫）：抽查 ＿ 項，一致 ＿ 項，不一致 ＿ 項，來源找不到 ＿ 項。不一致的處理：＿＿＿＿

## 2. 可疑數值的人工判斷

程式只會標記可疑，要不要排除、怎麼修正，由組員決定並寫下理由。

| 品項 | 程式發現什麼 | 人工查證結果 | 決定 | 決定人 | 日期 |
|---|---|---|---|---|---|
| 八方雲集 鮮蝦水餃 | 每 100g 蛋白質 < 4g（含餡品項不合理） | | 排除／修正為＿＿ | | |
| 八方雲集 咖哩雞肉水餃 | 同上 | | | | |
| 八方雲集 新蔬食水餃 | 同上 | | | | |
| 大麥克、吉事漢堡、漢堡、辣摩斯漢堡 | 品名沒有「牛」，排除牛肉時沒被排除 | 查官網確認肉的種類： | 已加入 tag_overrides.csv，請確認 | | |

## 3. 網頁驗收（指引第 15 頁）

由**不是網站主要作者**的組員做。用解壓縮後的資料夾，直接雙擊 `index.htm` 開啟。

| 檢查項目 | 電腦 Chrome／Edge | 手機 | 檢查人 | 日期 | 問題與處理 |
|---|---|---|---|---|---|
| 首頁 8 個區塊都看得到，沒有留下【】待填文字 | | | | | |
| 首頁每一個連結都點過，能打開 | | | | | |
| 「開啟餐點比較工具」能進入比較頁 | | | | | |
| 比較頁：拉預算、按排除、選店家，數字會變 | | | | | |
| 比較頁：勾 3 個組合能並排比較，第 4 個勾不了 | | | | | |
| 圖片都有顯示，滑鼠移到圖上有說明文字 | | | | | |
| 上傳到老師主機後再全部點一次 | | | | | |
| 用另一個帳號（或無痕視窗）開影片、文件連結，確認有權限 | | | | | |

## 4. AI 產出的人工審查

AI 寫的程式、整理的來源與價格、畫的圖，都要有人看過並決定接受、修改或拒絕。詳細的提示與修正過程寫在 `ai_log.md`。

| 日期 | AI 產出的內容 | 審查人 | 怎麼檢查 | 決定（接受／修改／拒絕）與理由 |
|---|---|---|---|---|
| | 價格與來源網址（`data/raw/prices.csv`） | | 抽查第 1 節的連結是否真的有該品項、價格是否相同 | |
| | `python/clean.py` 的單位換算 | | 看測試 T02 的手算值是否正確 | |
| | `R/compare.R` 的組合規則 | | 手算一家店的組合數 | |
| | `R/compare.R` 的 ggplot2 圖表 | | 圖上的數字（例如預算 150 元時麥當勞 51 g）和 `output/budget_curve.csv` 是否一致 | |
| | 網站文字（摘要、限制） | | 數字和報告、R 結果是否一致；有沒有醫療宣稱 | |

## 5. 獨立重跑驗收（指引第 10 頁）

由**不是程式主要作者**的組員，用全新資料夾下載 GitHub 上的 `final-v1.0` 版本，只照 README 操作。

| 欄位 | 填寫 |
|---|---|
| 測試者 | |
| 日期 | |
| 作業系統、Python 版本、R 版本 | |
| 下載的版本（tag 與 commit SHA） | |
| 執行的指令 | |
| 結果（測試通過數、預設結果是否為 85 個組合、41.4 g） | |
| 遇到的問題與怎麼解決 | |
| README 哪裡看不懂、已改進 | |
