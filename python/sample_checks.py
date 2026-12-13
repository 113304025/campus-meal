"""
抽出要「人工回原始來源核對」的品項，印成 Markdown 表格。

為什麼要抽樣：117 個品項無法全部人工核對，但每家店至少抽 2 個可比較品項，
回到來源網頁逐一比對價格與蛋白質，就能估計資料表的抄錄錯誤率，並留下人工檢查紀錄。

抽樣規則：可比較品項（usable）依店家分層，每家隨機抽 2 個，亂數種子 115。
同一份資料、同一個種子，每次抽到的品項都一樣，所以別人可以重現抽樣結果。

執行（需先跑 clean.py）
  python python/sample_checks.py            # 每家 2 個
  python python/sample_checks.py 3          # 每家 3 個
把輸出貼到 web/docs/manual_checks.md 的「資料抽查」表，再由組員填右邊的欄位。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
import export_web  # noqa: E402

SEED = 115


def main() -> int:
    per_store = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    meals = pd.read_csv(ROOT / "data" / "processed" / "meals_clean.csv", encoding="utf-8-sig")
    links = export_web.read_links(ROOT / "data" / "raw" / "prices.csv")
    usable = meals[meals["usable"]].merge(links, on=["store", "item"], how="left")

    picks = []
    for _, group in usable.groupby("store", sort=False):
        picks.append(group.sample(min(per_store, len(group)), random_state=SEED))
    sample = pd.concat(picks, ignore_index=True)

    print(f"<!-- 由 python/sample_checks.py 產生：每家 {per_store} 個，seed {SEED}，共 {len(sample)} 個 -->")
    print("| # | 店家 | 品項 | 表上價格 | 表上蛋白質 (g) | 營養來源 | 價格來源 | 來源顯示價格 | 來源顯示蛋白質 | 一致？ | 核對人 | 日期 | 備註 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for i, r in sample.iterrows():
        price = f"{r['price']:g} 元" + (f"（{int(r['pieces'])} 顆）" if r["pieces"] > 1 else "")
        n_url = f"[{r['nutrition_source_type']}]({r['nutrition_url']})" if isinstance(r["nutrition_url"], str) else r["nutrition_source_type"]
        p_url = f"[{r['price_type']}]({r['price_url']})" if isinstance(r["price_url"], str) else r["price_type"]
        print(f"| {i + 1} | {r['store']} | {r['item']} | {price} | {r['protein_g']:g} | {n_url} | {p_url} |  |  |  |  |  |  |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
