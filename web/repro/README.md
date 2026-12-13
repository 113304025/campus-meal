# 重現說明

- GitHub repo：＿＿（網址）
- 交件版本：tag `final-v1.0`，commit SHA：＿＿
- 完整操作步驟見 repo 的 `README.md`。

## 最小重跑

```bash
pip install -r requirements.txt
Rscript -e 'install.packages("ggplot2", repos = "https://cloud.r-project.org")'
bash run_all.sh
```

預期結果：測試全部通過；`output/top_combos.csv` 第 1 名為八方雲集咖哩雞肉鍋貼（70 元、29 g、每 100 元 41.4 g）；預算 150 元內有 85 個可行組合。蒙地卡羅結果使用種子 115，同一版 R 會得到相同數字。

## 公開示例資料

`data/raw/` 的四個檔案都可公開：營養標示 nutrition.xlsx、價格與來源 prices.csv（皆為公開資料整理）、匿名問卷 survey.csv（無個資）、人工修正表 tag_overrides.csv。
