"""
資料清理的測試：python -m pytest tests -q
每個測試的預期值都由定義或手算決定，不是先跑程式再抄結果。
"""
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import clean  # noqa: E402


# ---------- T01 缺值標記統一 ----------
@pytest.mark.parametrize("value", ["-", "NA", "", "  ", None, "待補"])
def test_missing_markers_become_nan(value):
    assert math.isnan(clean.to_number(value))


def test_numbers_and_commas():
    assert clean.to_number("1,062") == 1062.0
    assert clean.to_number(7.5) == 7.5


def test_unparseable_value_raises():
    # 失敗情境：不能把奇怪的字默默變成 0
    with pytest.raises(ValueError):
        clean.to_number("約三百")


# ---------- T02 單位解析與換算 ----------
@pytest.mark.parametrize("text,basis,grams", [
    ("1顆(約30g)", "piece", 30.0),
    ("100g", "100g", 100.0),
    ("1份(186g)", "serving", 186.0),
    ("1盒", "serving", None),
    ("1份(6塊)", "serving", None),
])
def test_parse_unit(text, basis, grams):
    assert clean.parse_unit(text) == {"basis": basis, "grams": grams}


def make_row(**kw):
    base = dict(store="八方雲集", item="x", category="鍋貼", nutrition_unit="1顆(約30g)",
                price=7.0, price_unit="元/顆", kcal=64.0, protein_g=2.7, fat_g=4.5, carb_g=5.5)
    base.update(kw)
    return pd.Series(base)


def test_per_piece_dumpling_scaled_to_meal():
    # 手算：10 顆 × 64 kcal = 640；10 × 7 元 = 70
    out = clean.to_meal_serving(make_row())
    assert out["kcal"] == pytest.approx(640)
    assert out["protein_g"] == pytest.approx(27)
    assert out["price"] == pytest.approx(70)
    assert out["pieces"] == 10


def test_per_100g_dumpling_uses_assumed_piece_weight():
    # 手算：每 100g 195 kcal，每顆 30g，10 顆 = 300g → 585 kcal
    out = clean.to_meal_serving(make_row(category="水餃", nutrition_unit="100g", kcal=195.0))
    assert out["kcal"] == pytest.approx(585)
    assert "假設每顆30g" in out["unit_note"]


def test_per_100g_non_piece_item_is_excluded():
    # 邊界：營養每 100g、價格每份，無法換算 → 不可用於組合比較
    out = clean.to_meal_serving(make_row(category="小菜", nutrition_unit="100g", price_unit="元/份"))
    assert out["convertible"] is False
    assert out["price"] == 7.0


def test_ordinary_serving_untouched():
    out = clean.to_meal_serving(make_row(category="主餐/漢堡", nutrition_unit="1份", price=78.0,
                                         price_unit="元/份", kcal=535.0))
    assert out["kcal"] == 535.0 and out["price"] == 78.0 and out["unit_note"] == ""


# ---------- T03 異常值：蛋白質過低 ----------
def test_implausible_protein_flagged():
    raw = pd.DataFrame({
        "item": ["招牌水餃", "鮮蝦水餃", "薯條"],
        "nutrition_unit": ["1顆(約30g)", "100g", "1份"],
        "protein_g": [2.7, 2.1, 4.4],
    })
    meatless = pd.Series([False, False, True])
    # 招牌：2.7/30*100 = 9 g/100g 正常；鮮蝦：2.1 g/100g < 4 → 可疑；薯條無重量 → 不檢查
    assert clean.flag_implausible_protein(raw, meatless).tolist() == [False, True, False]


# ---------- T04 飲食標籤 ----------
@pytest.mark.parametrize("item,tag,expected", [
    ("胡麻牛老五弁當", "spicy", False),   # 胡麻是芝麻，不是麻辣
    ("川麻椒香雞胸弁當", "spicy", True),
    ("泰式酸甜魚弁當", "spicy", False),
    ("椒鹽梅花豬弁當", "spicy", False),
    ("椒鹽梅花豬弁當", "pork", True),
    ("十三香滷牛腱餐盒", "beef", True),
    ("招牌水餃", "pork", True),
    ("新蔬食水餃", "meatless", True),
    ("爐烤鮮時蔬餐盒", "meatless", True),
    ("威力雞胸弁當", "meatless", False),
])
def test_diet_tags(item, tag, expected):
    assert clean.diet_tags(item)[tag] is expected


# ---------- T05 問卷統計 ----------
def test_wilson_ci_known_values():
    # 手算 k=15, n=34, z=1.96：
    #   中心 = (p + z²/2n)/(1 + z²/n) = 0.4471；半寬 = 0.1583 → (0.289, 0.605)
    lo, hi = clean.wilson_ci(15, 34)
    assert lo == pytest.approx(0.289, abs=0.001)
    assert hi == pytest.approx(0.605, abs=0.001)


def test_wilson_ci_edges():
    assert clean.wilson_ci(0, 10)[0] == 0.0
    assert clean.wilson_ci(10, 10)[1] == 1.0
    assert all(math.isnan(x) for x in clean.wilson_ci(0, 0))


# ---------- T06 整份資料的整合檢查 ----------
@pytest.fixture(scope="module")
def built():
    return clean.build_meals(clean.RAW / "nutrition.xlsx", clean.RAW / "prices.csv")


def test_no_duplicate_keys(built):
    meals, _ = built
    assert not meals.duplicated(["store", "item"]).any()


def test_row_count_preserved(built):
    # 營養與價格合併前後列數一致：6 家店共 117 個品項，不因合併而膨脹或遺失
    meals, report = built
    assert len(meals) == 117
    assert report["items"].sum() == 117
    nutrition = clean.read_store_sheets(clean.RAW / "nutrition.xlsx")
    assert len(nutrition) == 117


# ---------- T07 營養與價格合併：失敗情境 ----------
def _tiny_nutrition():
    return pd.DataFrame({"store": ["A店", "A店"], "item": ["雞腿飯", "紅茶"],
                         "kcal": [700.0, 100.0]})


def _tiny_prices(items, prices=(100, 30)):
    return pd.DataFrame({"store": "A店", "item": list(items), "price": list(prices),
                         "price_unit": "元/份", "price_type": "店家點餐頁",
                         "nutrition_source_type": "官方"})


def test_merge_ok():
    merged = clean.merge_prices(_tiny_nutrition(), _tiny_prices(["雞腿飯", "紅茶"]))
    assert len(merged) == 2
    assert merged.loc[merged["item"] == "雞腿飯", "price"].item() == 100


def test_merge_name_mismatch_stops():
    # 價格表把「紅茶」打成「紅茶(中)」：不能默默丟掉，也不能讓紅茶變成沒有價格
    with pytest.raises(ValueError, match="對不上"):
        clean.merge_prices(_tiny_nutrition(), _tiny_prices(["雞腿飯", "紅茶(中)"]))


def test_merge_duplicate_price_rows_stop():
    # 同一品項在價格表出現兩次：合併會讓列數膨脹，必須停止
    with pytest.raises(ValueError, match="重複"):
        clean.merge_prices(_tiny_nutrition(), _tiny_prices(["雞腿飯", "雞腿飯"]))


def test_usable_rows_are_complete(built):
    meals, _ = built
    u = meals[meals["usable"]]
    assert u[["price", "kcal", "protein_g"]].notna().all().all()
    assert (u["price"] > 0).all()
    assert not u["suspect"].any()


def test_known_bad_dumplings_excluded(built):
    meals, _ = built
    bad = meals[meals["item"].isin(["新蔬食水餃", "咖哩雞肉水餃", "鮮蝦水餃"])]
    assert bad["suspect"].all() and not bad["usable"].any()


def test_survey_settings():
    summary, settings = clean.summarize_survey(clean.RAW / "survey.csv")
    s = settings.set_index("key")["value"]
    assert s["n_responses"] == 34
    # 中點：80×2、125×15、175×11、225×6，共 34 人
    # 排序後第 17 位 = 125、第 18 位 = 175 → 中位數 = (125+175)/2 = 150
    assert s["budget"] == 150
    budget = summary[summary["question"] == "budget"]
    assert budget["count"].sum() == 34


def test_overrides_applied(built):
    # 失敗案例回歸測試：品名沒有「牛」的牛肉漢堡，必須靠人工修正表標成 beef
    meals, _ = built
    beef = meals.set_index(["store", "item"])["beef"]
    assert beef[("麥當勞", "大麥克")]
    assert beef[("麥當勞", "吉事漢堡")]
    spicy = meals.set_index(["store", "item"])["spicy"]
    assert not spicy[("摩斯", "摩斯漢堡(原味/辣味)(牛)")]
