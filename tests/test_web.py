"""網頁資料檢查：web/data.js 要和清理後的資料一致。需先執行 python python/export_web.py"""
import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
DATA_JS = ROOT / "web" / "data.js"
pytestmark = pytest.mark.skipif(not DATA_JS.exists(), reason="尚未執行 export_web.py")


@pytest.fixture(scope="module")
def payload():
    text = DATA_JS.read_text(encoding="utf-8")
    start = text.index("window.MEAL_DATA = ") + len("window.MEAL_DATA = ")
    return json.loads(text[start:].rstrip().rstrip(";"))


def test_same_items_as_clean_data(payload):
    meals = pd.read_csv(ROOT / "data" / "processed" / "meals_clean.csv", encoding="utf-8-sig")
    assert len(payload["items"]) == len(meals)
    assert sum(i["usable"] for i in payload["items"]) == int(meals["usable"].sum())


def test_no_nan_in_json(payload):
    # NaN 不是合法 JSON；缺值必須是 null，網頁才會顯示「無資料」而不是當成 0
    assert "NaN" not in DATA_JS.read_text(encoding="utf-8")


def test_web_combo_count_matches_r(payload):
    # 網頁用 JavaScript 自己組合；這裡用同一規則計數，對照 R 的 combos_all.csv
    combos_csv = ROOT / "output" / "combos_all.csv"
    if not combos_csv.exists():
        pytest.skip("尚未執行 R/compare.R")
    usable = [i for i in payload["items"] if i["usable"]]
    total = 0
    for store in {i["store"] for i in usable}:
        d = [i for i in usable if i["store"] == store]
        n = lambda role: sum(i["role"] == role for i in d)
        total += n("main") * (n("side") + 1) * (n("drink") + 1)
    assert total == len(pd.read_csv(combos_csv, encoding="utf-8-sig"))


def test_usable_items_have_links(payload):
    missing = [i["item"] for i in payload["items"] if i["usable"] and not i["price_url"]]
    assert not missing, f"可比較的品項缺價格來源網址：{missing}"
