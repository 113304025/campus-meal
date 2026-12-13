"""
獨立檢核：用 Python 從 meals_clean.csv 重新暴力列舉組合，
和 R 的輸出（output/*.csv）逐項比對。兩邊程式由不同語言、不同寫法實作。
需先執行：python python/clean.py && Rscript R/compare.R
"""
import itertools
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
pytestmark = pytest.mark.skipif(not (OUT / "run_info.csv").exists(), reason="尚未執行 R/compare.R")

TAGS = {"beef", "pork", "spicy", "seafood"}


@pytest.fixture(scope="module")
def py_combos():
    m = pd.read_csv(ROOT / "data" / "processed" / "meals_clean.csv", encoding="utf-8-sig")
    m = m[m["usable"]]
    rows = []
    for store, d in m.groupby("store"):
        mains = d[d.role == "main"].to_dict("records")
        sides = [None] + d[d.role == "side"].to_dict("records")
        drinks = [None] + d[d.role == "drink"].to_dict("records")
        for a, b, c in itertools.product(mains, sides, drinks):
            parts = [x for x in (a, b, c) if x is not None]
            rows.append({
                "store": store,
                "label": " + ".join(x["item"] for x in parts),
                "price": sum(x["price"] for x in parts),
                "protein_g": sum(x["protein_g"] for x in parts),
                "tags": {t for x in parts for t in TAGS if x[t]},
                "all_meatless": all(x["meatless"] for x in parts),
            })
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def run():
    return pd.read_csv(OUT / "run_info.csv", encoding="utf-8-sig").iloc[0]


def test_same_number_of_combos(py_combos):
    r = pd.read_csv(OUT / "combos_all.csv", encoding="utf-8-sig")
    assert len(r) == len(py_combos)


def test_combo_totals_match(py_combos):
    r = pd.read_csv(OUT / "combos_all.csv", encoding="utf-8-sig")
    merged = r.merge(py_combos, on=["store", "label"], suffixes=("_r", "_py"))
    assert len(merged) == len(r), "R 和 Python 的組合名稱對不上"
    assert (merged["price_r"] - merged["price_py"]).abs().max() < 1e-9
    assert (merged["protein_g_r"] - merged["protein_g_py"]).abs().max() < 1e-9


def allowed(py_combos, run):
    ex = set(str(run["exclude"]).split(",")) - {"", "nan"}
    ok = ~py_combos["tags"].map(lambda t: bool(t & ex))
    if "meat" in ex:
        ok &= py_combos["all_meatless"]
    return ok


def test_top_combos_match(py_combos, run):
    ok = allowed(py_combos, run) & (py_combos["price"] <= run["budget"])
    cand = py_combos[ok].assign(score=lambda d: d.protein_g / d.price * 100)
    r = pd.read_csv(OUT / "top_combos.csv", encoding="utf-8-sig")
    n = int(run["top"])
    # 分數一致即可（同分組合的先後順序可能不同）
    if run["rank_by"] == "protein":
        expected = cand.sort_values(["protein_g", "price"], ascending=[False, True]).head(n)
        assert list(r["protein_g"]) == pytest.approx(list(expected["protein_g"]))
    else:
        expected = cand.sort_values(["score", "protein_g"], ascending=[False, False]).head(n)
        assert list(r["protein_per_100"]) == pytest.approx(list(expected["score"].round(1)), abs=0.05)
    assert (r["price"] <= run["budget"]).all()


def test_pareto_is_non_dominated(py_combos, run):
    p = pd.read_csv(OUT / "pareto.csv", encoding="utf-8-sig")
    pool = py_combos[allowed(py_combos, run)]
    for _, row in p.iterrows():
        better = pool[(pool.price <= row.price) & (pool.protein_g >= row.protein_g)
                      & ((pool.price < row.price) | (pool.protein_g > row.protein_g))]
        assert better.empty, f"{row.label} 被其他組合支配"


def test_rank_stability_probabilities_valid():
    s = pd.read_csv(OUT / "rank_stability.csv", encoding="utf-8-sig")
    assert s["prob_in_top"].between(0, 1).all()
    top = pd.read_csv(OUT / "top_combos.csv", encoding="utf-8-sig")
    # 每次模擬都選出同樣多個（可行組合足夠時 = --top；不足時 = 全部可行組合）→ 機率總和 = 名單長度
    assert s["prob_in_top"].sum() == pytest.approx(len(top), abs=0.01)
