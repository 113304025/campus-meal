"""
校園餐費與營養選擇：資料清理與整合（Python）

輸入
  data/raw/nutrition.xlsx   各店家的營養標示（每店一張工作表，本組整理）
  data/raw/prices.csv       每個品項的價格、價格來源、營養來源網址（另一份資料，以店家＋品項合併）
  data/raw/survey.csv       自願、匿名的偏好問卷

輸出
  data/processed/meals_clean.csv     一列 = 一個「可點的份量」，營養與價格單位一致
  data/processed/quality_report.csv  每家店的缺值、估算、單位換算統計
  data/processed/survey_summary.csv  問卷各題比例與 95% Wilson 信賴區間
  data/processed/settings.csv        由問卷導出的預設預算與排序方式

執行
  python python/clean.py
"""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

NON_STORE_SHEETS = {"來源清單", "說明"}
MISSING_MARKERS = {"", "-", "NA", "N/A", "na", "—", "待補"}
NUTRIENTS = ["kcal", "protein_g", "fat_g", "carb_g"]

# 一份「論顆賣」的餐點要算幾顆。改這裡就能改換算假設。
PIECES_PER_MEAL = 10
# 營養標示只給每 100g、但價格是每顆時，假設每顆的重量（g）。
# 依據：同店「1顆(約30g)」的標示。
GRAMS_PER_PIECE_DEFAULT = 30

# nutrition.xlsx 每張工作表必須有的欄位
COLUMN_MAP = {
    "品項名稱": "item",
    "類別": "category",
    "份量單位": "nutrition_unit",
    "熱量 (kcal)": "kcal",
    "蛋白質 (g)": "protein_g",
    "脂質 (g)": "fat_g",
    "碳水化合物 (g)": "carb_g",
    "資料狀態與來源": "nutrition_status",
}
# prices.csv 必須有的欄位
PRICE_COLUMNS = ["store", "item", "price", "price_unit", "price_type", "nutrition_source_type"]


# ---------------------------------------------------------------- 讀取與缺值
def to_number(value) -> float:
    """把儲存格轉成數字；缺值標記（-、NA、空白…）一律變成 NaN。"""
    if value is None:
        return math.nan
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if text in MISSING_MARKERS:
        return math.nan
    try:
        return float(text.replace(",", ""))
    except ValueError:
        raise ValueError(f"無法轉成數字：{value!r}")


def read_store_sheets(path: Path) -> pd.DataFrame:
    """讀 nutrition.xlsx：每張工作表是一家店。"""
    sheets = pd.read_excel(path, sheet_name=None, dtype=object)
    frames = []
    for store, df in sheets.items():
        if store in NON_STORE_SHEETS:
            continue
        missing = [c for c in COLUMN_MAP if c not in df.columns]
        if missing:
            raise KeyError(f"工作表「{store}」缺少欄位：{missing}")
        df = df[list(COLUMN_MAP)].rename(columns=COLUMN_MAP)
        df = df[df["item"].notna()].copy()
        df.insert(0, "store", store)
        frames.append(df)
    data = pd.concat(frames, ignore_index=True)
    data["item"] = data["item"].astype(str).str.strip()
    for col in NUTRIENTS:
        data[col] = data[col].map(to_number)
    return data


def read_prices(path: Path) -> pd.DataFrame:
    """讀 prices.csv：價格與來源。找不到價格的品項也要有一列，價格留空。"""
    prices = pd.read_csv(path, dtype=object, encoding="utf-8-sig")
    missing = [c for c in PRICE_COLUMNS if c not in prices.columns]
    if missing:
        raise KeyError(f"prices.csv 缺少欄位：{missing}")
    prices["item"] = prices["item"].astype(str).str.strip()
    prices["price"] = prices["price"].map(to_number)
    prices["nutrition_source_type"] = prices["nutrition_source_type"].fillna("未知")
    prices["price_type"] = prices["price_type"].fillna("未找到")
    return prices


def merge_prices(nutrition: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    """
    以「店家＋品項」合併營養與價格，合併前後列數必須相同。

    兩邊名稱對不上（例如 Excel 改了品名、prices.csv 沒跟著改）就停止，
    不默默丟掉品項，也不讓一個品項變成兩列。
    """
    for name, df in (("nutrition.xlsx", nutrition), ("prices.csv", prices)):
        dup = df.duplicated(["store", "item"], keep=False)
        if dup.any():
            raise ValueError(f"{name} 店家＋品項重複：\n" + df.loc[dup, ["store", "item"]].to_string())
    keep = ["store", "item", "price", "price_unit", "price_type", "nutrition_source_type"]
    merged = nutrition.merge(prices[keep], on=["store", "item"], how="outer", indicator=True)
    only_nut = merged.loc[merged["_merge"] == "left_only", ["store", "item"]]
    only_price = merged.loc[merged["_merge"] == "right_only", ["store", "item"]]
    if len(only_nut) or len(only_price):
        msg = []
        if len(only_nut):
            msg.append("nutrition.xlsx 有、prices.csv 沒有：\n" + only_nut.to_string(index=False))
        if len(only_price):
            msg.append("prices.csv 有、nutrition.xlsx 沒有：\n" + only_price.to_string(index=False))
        raise ValueError("營養與價格的品項對不上，請先修正名稱：\n" + "\n".join(msg))
    merged = merged.drop(columns="_merge")
    if len(merged) != len(nutrition):
        raise AssertionError("合併後列數改變")
    # 依 nutrition.xlsx 原本的順序
    order = {k: i for i, k in enumerate(zip(nutrition["store"], nutrition["item"]))}
    merged["_order"] = [order[k] for k in zip(merged["store"], merged["item"])]
    merged = merged.sort_values("_order").drop(columns="_order").reset_index(drop=True)
    merged["is_estimated"] = merged["nutrition_source_type"].eq("估算")
    return merged


# ---------------------------------------------------------------- 單位換算
def parse_unit(text) -> dict:
    """
    解析份量單位文字。
    回傳 {"basis": "piece"|"100g"|"serving", "grams": 每單位克數或 None}
      "1顆(約30g)" -> piece, 30
      "100g"       -> 100g, 100
      "1份(186g)"  -> serving, 186
      "1盒"        -> serving, None
    """
    s = "" if text is None or (isinstance(text, float) and math.isnan(text)) else str(text)
    grams = re.search(r"(\d+(?:\.\d+)?)\s*g", s)
    g = float(grams.group(1)) if grams else None
    if re.fullmatch(r"\s*100\s*g\s*", s):
        return {"basis": "100g", "grams": 100.0}
    if "顆" in s and "份" not in s:
        return {"basis": "piece", "grams": g}
    return {"basis": "serving", "grams": g}


def to_meal_serving(row: pd.Series) -> pd.Series:
    """
    把營養與價格都換算成「一次點餐的份量」。
    - 價格以「元/顆」計、而且屬於主餐（鍋貼、水餃）：一份 = PIECES_PER_MEAL 顆。
    - 營養是每 100g、價格是每顆：先用 GRAMS_PER_PIECE_DEFAULT 換成每顆。
    其他情況（1份、1盒、1杯…）維持原樣。
    """
    unit = parse_unit(row["nutrition_unit"])
    price_unit = str(row["price_unit"] or "")
    factor = 1.0          # 營養要乘的倍數
    pieces = 1
    note = ""

    per_piece_price = price_unit == "元/顆"
    is_dumpling = any(k in str(row["category"]) for k in ("鍋貼", "水餃"))

    if per_piece_price and is_dumpling:
        pieces = PIECES_PER_MEAL
        if unit["basis"] == "piece":
            factor = PIECES_PER_MEAL
            note = f"營養每顆×{PIECES_PER_MEAL}"
        elif unit["basis"] == "100g":
            grams = GRAMS_PER_PIECE_DEFAULT
            factor = PIECES_PER_MEAL * grams / 100
            note = f"營養每100g→假設每顆{grams}g×{PIECES_PER_MEAL}顆"
        else:
            note = "單位無法判讀，未換算"
    elif unit["basis"] == "100g":
        note = "營養為每100g，但價格非每顆，未換算（排除於組合比較）"

    out = row.copy()
    for col in NUTRIENTS:
        out[col] = row[col] * factor
    out["price"] = row["price"] * pieces if per_piece_price else row["price"]
    out["pieces"] = pieces
    out["unit_note"] = note
    out["convertible"] = not note.startswith("營養為每100g") and not note.startswith("單位無法")
    return out


# ---------------------------------------------------------------- 分類與飲食標籤
ROLE_RULES = [
    ("drink", ("飲品",)),
    ("side", ("點心", "小菜", "湯品", "沙拉")),
    ("main", ("主餐", "漢堡", "早餐", "餐盒", "弁當", "舒浮", "特餐", "麵", "鍋貼",
              "水餃", "湯餃", "抄手", "雞肉飯", "高蛋白", "捲餅")),
]


def classify_role(category: str, item: str) -> str:
    cat = str(category)
    if cat == "早餐/點心":          # 薯餅
        return "side"
    for role, keys in ROLE_RULES:
        if any(k in cat for k in keys):
            return role
    return "side"


# 關鍵字只是初判；有疑慮的品項寫進 data/raw/tag_overrides.csv 由人工修正。
TAG_KEYWORDS = {
    "beef": ("牛",),
    "pork": ("豬", "培根", "火腿", "獅子頭", "餛飩", "肉絲", "抄手", "滿福堡"),
    "spicy": ("辣", "川", "麻椒", "花椒", "打拋", "紅油"),
    "seafood": ("魚", "蝦", "鮭", "鯖", "鱸", "魷", "海洋", "海陸", "鱈"),
}
PORK_DEFAULT_ITEMS = ("招牌鍋貼", "韭菜鍋貼", "韓式辣味鍋貼", "招牌水餃", "酸辣湯餃", "玉米湯餃")
MEATLESS_HINTS = ("蔬食", "時蔬", "沙拉", "薯條", "薯餅", "玉米", "毛豆", "豆腐", "泡菜",
                  "綠茶", "咖啡", "那堤", "滷蛋")


def diet_tags(item: str) -> dict:
    name = str(item)
    tags = {k: any(w in name for w in words) for k, words in TAG_KEYWORDS.items()}
    if name in PORK_DEFAULT_ITEMS:
        tags["pork"] = True
    has_meat = tags["beef"] or tags["pork"] or tags["seafood"] or any(
        w in name for w in ("雞", "肉", "堡", "鍋貼", "水餃", "餛飩"))
    tags["meatless"] = ((not has_meat) and any(w in name for w in MEATLESS_HINTS)) or "蔬食" in name
    return tags


def apply_overrides(df: pd.DataFrame, path: Path) -> pd.DataFrame:
    if not path.exists():
        return df
    ov = pd.read_csv(path, encoding="utf-8-sig")
    for _, r in ov.iterrows():
        mask = (df["store"] == r["store"]) & (df["item"] == r["item"])
        if not mask.any():
            raise KeyError(f"tag_overrides 找不到品項：{r['store']} / {r['item']}")
        df.loc[mask, r["tag"]] = str(r["value"]).lower() == "true"
    return df


# ---------------------------------------------------------------- 異常值
MIN_PROTEIN_PER_100G_WITH_MEAT = 4.0


def flag_implausible_protein(raw: pd.DataFrame, meatless: pd.Series) -> pd.Series:
    """
    合理範圍檢查：含肉或有餡（含植物肉）品項每 100g 的蛋白質若低於 4g，視為可疑。
    參考：白飯約 3g/100g、雞腿肉約 18g/100g，含肉餡的餃子應明顯高於白飯。
    只檢查標示了重量的品項（100g、1顆(約30g)、1份(186g)…），在單位換算前用原始值判斷。
    可疑品項不刪除，只排除在組合比較之外，列在品質報告等人工核對。
    例：八方雲集新蔬食、咖哩雞肉、鮮蝦水餃標示約 2g/100g → 可疑。
    """
    grams = raw["nutrition_unit"].map(lambda u: parse_unit(u)["grams"])
    per_100g = raw["protein_g"] / grams * 100
    has_filling = raw["item"].astype(str).str.contains("餃|鍋貼")   # 植物肉水餃也有蛋白質餡
    checked = ~meatless | has_filling
    return ((per_100g < MIN_PROTEIN_PER_100G_WITH_MEAT) & checked).fillna(False)


# ---------------------------------------------------------------- 主流程：餐點
def build_meals(xlsx: Path, prices_csv: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    nutrition = read_store_sheets(xlsx)
    raw = merge_prices(nutrition, read_prices(prices_csv or RAW / "prices.csv"))

    dup = raw.duplicated(["store", "item"], keep=False)
    if dup.any():
        raise ValueError("店家＋品項重複：\n" + raw.loc[dup, ["store", "item"]].to_string())

    meals = raw.apply(to_meal_serving, axis=1)
    meals["protein_per_100g_raw"] = (raw["protein_g"]
                                     / raw["nutrition_unit"].map(lambda u: parse_unit(u)["grams"]) * 100)
    meals["role"] = [classify_role(c, i) for c, i in zip(meals["category"], meals["item"])]
    tags = pd.DataFrame([diet_tags(i) for i in meals["item"]])
    meals = pd.concat([meals.reset_index(drop=True), tags], axis=1)
    meals = apply_overrides(meals, RAW / "tag_overrides.csv")

    meals["has_price"] = meals["price"].notna()
    meals["has_kcal"] = meals["kcal"].notna()
    meals["has_protein"] = meals["protein_g"].notna()
    meals["suspect"] = flag_implausible_protein(raw.reset_index(drop=True), meals["meatless"])
    meals["usable"] = (meals["has_price"] & meals["has_kcal"] & meals["has_protein"]
                       & meals["convertible"] & ~meals["suspect"])

    # Atwater 檢查：三大營養素齊全時，4P+4C+9F 應接近標示熱量（熱量太低的飲品不檢查）
    full = meals[NUTRIENTS].notna().all(axis=1) & (meals["kcal"] >= 50)
    atwater = 4 * meals["protein_g"] + 4 * meals["carb_g"] + 9 * meals["fat_g"]
    meals["atwater_gap_pct"] = ((atwater - meals["kcal"]).abs() / meals["kcal"] * 100).where(full)

    report = (meals.groupby("store")
              .agg(items=("item", "size"),
                   has_price=("has_price", "sum"),
                   has_kcal=("has_kcal", "sum"),
                   has_protein=("has_protein", "sum"),
                   estimated=("is_estimated", "sum"),
                   unit_converted=("unit_note", lambda s: (s != "").sum()),
                   suspect=("suspect", "sum"),
                   usable=("usable", "sum"),
                   atwater_gap_over_15pct=("atwater_gap_pct", lambda s: (s > 15).sum()))
              .reset_index())
    return meals, report


# ---------------------------------------------------------------- 問卷
def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """比例的 95% Wilson 信賴區間；小樣本時比常態近似穩定。"""
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


SURVEY_COLS = {
    1: "budget", 2: "usual_type", 3: "restriction", 4: "priority", 5: "veg_attitude", 6: "want_info",
}
MULTI = {"want_info"}
BUDGET_MID = {"100元以下": 80, "100元～150元": 125, "150元～200元": 175, "200元以上": 225}


def summarize_survey(csv: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(csv, encoding="utf-8-sig", dtype=str).fillna("")
    cols = list(df.columns)
    df = df.rename(columns={cols[i]: name for i, name in SURVEY_COLS.items()})
    n = len(df)
    rows = []
    for name in SURVEY_COLS.values():
        answers = df[name].str.split(";") if name in MULTI else df[name].map(lambda x: [x])
        counts = answers.explode().str.strip()
        counts = counts[counts != ""].value_counts()
        for option, k in counts.items():
            lo, hi = wilson_ci(int(k), n)
            rows.append({"question": name, "option": option, "count": int(k), "n": n,
                         "prop": round(k / n, 3), "ci_low": round(lo, 3), "ci_high": round(hi, 3)})
    summary = pd.DataFrame(rows)

    unknown = set(df["budget"]) - set(BUDGET_MID)
    if unknown:
        raise ValueError(f"問卷預算選項無法對應：{unknown}")
    mids = df["budget"].map(BUDGET_MID)
    default_budget = int(mids.median())

    info = summary[summary["question"] == "want_info"].set_index("option")["count"]
    protein_votes = int(info.get("估算蛋白質", 0))
    price_votes = int(info.get("價格", 0))
    default_rank = "protein_per_100" if protein_votes >= price_votes / 2 else "cheapest"

    settings = pd.DataFrame([
        {"key": "budget", "value": default_budget, "basis": "問卷預算區間中點的中位數"},
        {"key": "rank_by", "value": default_rank,
         "basis": f"想看價格 {price_votes} 人、蛋白質 {protein_votes} 人：在預算內比較每 100 元可得蛋白質"},
        {"key": "n_responses", "value": n, "basis": "自願填答，不代表全校"},
    ])
    return summary, settings


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    meals, report = build_meals(RAW / "nutrition.xlsx", RAW / "prices.csv")
    summary, settings = summarize_survey(RAW / "survey.csv")

    cols = ["store", "item", "category", "role", "pieces", "price", "price_unit", "price_type",
            *NUTRIENTS, "is_estimated", "nutrition_source_type", "unit_note",
            "beef", "pork", "spicy", "seafood", "meatless",
            "has_price", "has_kcal", "has_protein", "convertible", "suspect", "usable", "atwater_gap_pct"]
    meals[cols].to_csv(OUT / "meals_clean.csv", index=False, encoding="utf-8-sig")
    report.to_csv(OUT / "quality_report.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(OUT / "survey_summary.csv", index=False, encoding="utf-8-sig")
    settings.to_csv(OUT / "settings.csv", index=False, encoding="utf-8-sig")

    print(f"品項 {len(meals)}，可用於組合比較 {int(meals['usable'].sum())}")
    print(report.to_string(index=False))
    print(settings.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
