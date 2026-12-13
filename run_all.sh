#!/usr/bin/env bash
# 從原始資料重跑全部結果：清理 → 比較 → 測試
# 用法：bash run_all.sh [傳給 R 的參數，例如 --budget=120 --exclude=beef]
set -euo pipefail
cd "$(dirname "$0")"
python python/clean.py
Rscript R/compare.R "$@"
python python/export_web.py
python -m pytest tests -q
