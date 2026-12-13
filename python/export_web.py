"""
把清理後的資料轉成網頁可直接讀的 web/data.js。

網頁用 <script src="data.js"> 載入資料，而不是 fetch()：
這樣直接雙擊 index.htm（file://）、或放在任何靜態主機上都能用，不需要伺服器。

執行（需先跑 clean.py）
  python python/export_web.py
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"
WEB = ROOT / "web"

sys.path.insert(0, str(ROOT / "python"))
import clean  # noqa: E402


def clean_value(v):
    """NaN → None，numpy 型別 → Python 型別，讓 json 可以序列化。"""
    if v is None:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float):
        return round(v, 2)
    return v


def read_links(prices_csv: Path) -> pd.DataFrame:
    """從 prices.csv 讀出每個品項的來源網址與備註（clean.py 不需要這些欄位，所以另外讀）。"""
    cols = ["store", "item", "nutrition_url", "nutrition_note", "price_url", "price_note"]
    links = pd.read_csv(prices_csv, dtype=object, encoding="utf-8-sig")[cols]
    links["item"] = links["item"].astype(str).str.strip()
    for col in ("nutrition_url", "price_url"):
        links[col] = links[col].where(links[col].astype(str).str.startswith("http"), None)
    return links


def not_usable_reason(r) -> str | None:
    if r["usable"]:
        return None
    if r["suspect"]:
        return "數值可疑，待核對"
    if not r["has_price"]:
        return "缺價格"
    if not r["has_protein"]:
        return "缺蛋白質"
    if not r["has_kcal"]:
        return "缺熱量"
    if not r["convertible"]:
        return "單位無法換算"
    return "其他"


def main() -> int:
    meals = pd.read_csv(PROC / "meals_clean.csv", encoding="utf-8-sig")
    links = read_links(RAW / "prices.csv")
    meals = meals.merge(links, on=["store", "item"], how="left", validate="one_to_one")
    if len(meals) != len(links):
        raise ValueError("來源網址與清理後資料的列數不一致")

    meals["reason"] = meals.apply(not_usable_reason, axis=1)
    keep = ["store", "item", "category", "role", "pieces", "price", "price_unit", "price_type",
            "kcal", "protein_g", "fat_g", "carb_g", "is_estimated", "nutrition_source_type",
            "unit_note", "beef", "pork", "spicy", "seafood", "meatless", "usable", "reason",
            "nutrition_url", "nutrition_note", "price_url", "price_note"]
    items = [{k: clean_value(r[k]) for k in keep} for _, r in meals.iterrows()]
    for i, it in enumerate(items):
        it["id"] = i

    settings = pd.read_csv(PROC / "settings.csv", encoding="utf-8-sig").set_index("key")["value"]
    survey = pd.read_csv(PROC / "survey_summary.csv", encoding="utf-8-sig")
    survey_rows = [{k: clean_value(r[k]) for k in survey.columns} for _, r in survey.iterrows()]

    payload = {
        "generated": date.today().isoformat(),
        "default_budget": int(settings["budget"]),
        "default_rank": str(settings["rank_by"]),
        "n_responses": int(settings["n_responses"]),
        "pieces_per_meal": clean.PIECES_PER_MEAL,
        "items": items,
        "survey": survey_rows,
    }
    WEB.mkdir(exist_ok=True)
    js = "// 由 python/export_web.py 產生，請勿手動修改\nwindow.MEAL_DATA = " + \
         json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (WEB / "data.js").write_text(js, encoding="utf-8")
    print(f"web/data.js：{len(items)} 個品項，其中 {sum(i['usable'] for i in items)} 個可比較")

    # 首頁用的 R 圖表（需先跑 R/compare.R）
    assets = WEB / "assets"
    assets.mkdir(exist_ok=True)
    for name in ("pareto.png", "budget_curve.png", "top_combos.png"):
        src = ROOT / "output" / name
        if src.exists():
            shutil.copy2(src, assets / name)
        else:
            print(f"提醒：找不到 output/{name}，請先執行 Rscript R/compare.R")
    return 0


if __name__ == "__main__":
    sys.exit(main())
