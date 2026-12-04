#!/usr/bin/env bash
# Reproduce the early-signal pilot.
#   OFFLINE=1 ./run_all.sh data   rebuild every table from the versioned raw/*.min.json.gz (no network)
#   ./run_all.sh fetch            refresh raw CT.gov records (network; ~1 request/s)
#   ./run_all.sh models           run all Codex model experiments (needs `codex login`; resumable, reuses runs/*/results.jsonl)
#   ./run_all.sh score            recompute every metric from runs/ and data/
#   ./run_all.sh test             regression tests from the four QA rounds (+ offline rebuild check)
#   ./run_all.sh all              data + score (no model calls)
set -euo pipefail
cd "$(dirname "$0")"
PY=${PY:-python}
stage=${1:-all}
W=${WORKERS:-10}

fetch() {
  $PY scripts/s0_fetch_early.py
  $PY scripts/s1_build_early.py
  $PY scripts/s2_fetch_later.py
  $PY scripts/s0_trim_records.py
  $PY scripts/s29_pubmed.py fetch   # PubMed links for the trials (NCBI E-utilities; needs the full records)
}
data() {
  $PY scripts/s1_build_early.py
  OFFLINE=${OFFLINE:-1} $PY scripts/s2_fetch_later.py
  $PY scripts/s3_link.py
  $PY scripts/s4_analysis.py > /dev/null
  $PY scripts/s7_cards.py > /dev/null
  OFFLINE=${OFFLINE:-1} $PY scripts/s9_prospective.py
  $PY scripts/s10_build_m5.py
  $PY scripts/s5_build_tasks.py
}
models() {
  $PY scripts/codex_runner.py --tasks runs/m0_tasks.jsonl --out runs/m0 --workers "$W"
  $PY scripts/s5_build_tasks.py
  $PY scripts/m1a_build_tasks.py
  [ -f raw/later_records.json.gz ] && $PY scripts/s14_population.py build   # needs full records (eligibility text): run `fetch` first
  [ -f raw/later_records.json.gz ] && $PY scripts/s15_population_forecast.py build   # needs eligibility text from full records
  for m in m1a m1b m2 m3 m4 m5 m6 m7; do
    $PY scripts/codex_runner.py --tasks runs/${m}_tasks.jsonl --out runs/$m --workers "$W"
  done
  # M8 depends on M7 prompts; extraction must finish before the abstract-population forecasts are built
  $PY scripts/s16_m8.py build_recall && $PY scripts/s16_m8.py build_extract
  $PY scripts/codex_runner.py --tasks runs/m8r_tasks.jsonl --out runs/m8r --workers "$W"
  $PY scripts/codex_runner.py --tasks runs/m8x_tasks.jsonl --out runs/m8x --workers "$W"
  $PY scripts/s16_m8.py build_forecast && $PY scripts/s16_m8.py build_recall_abstract
  $PY scripts/codex_runner.py --tasks runs/m8f_tasks.jsonl --out runs/m8f --workers "$W"
  $PY scripts/codex_runner.py --tasks runs/m8ra_tasks.jsonl --out runs/m8ra --workers "$W"
  # M9: pre-registered factorial forecasts for the prospective registry (needs full prospective records)
  [ -f raw/prospective_records.json.gz ] && $PY scripts/s18_m5_factorial.py build_extract
  $PY scripts/codex_runner.py --tasks runs/m9x_tasks.jsonl --out runs/m9x --workers "$W"
  [ -f raw/prospective_records.json.gz ] && $PY scripts/s18_m5_factorial.py build_forecast
  $PY scripts/codex_runner.py --tasks runs/m9f_tasks.jsonl --out runs/m9f --workers "$W"
  $PY scripts/s20_leak_probe.py build
  $PY scripts/codex_runner.py --tasks runs/m10_tasks.jsonl --out runs/m10 --workers "$W"
  $PY scripts/s24_register_feature_baseline.py > /dev/null   # registered prospective feature baseline (deterministic)
  $PY scripts/s22_temporal.py build
  $PY scripts/codex_runner.py --tasks runs/m11_tasks.jsonl --out runs/m11 --workers "$W"
  $PY scripts/s25_retest.py build
  $PY scripts/codex_runner.py --tasks runs/m8f2_tasks.jsonl --out runs/m8f2 --workers "$W"
  $PY scripts/codex_runner.py --tasks runs/m7r2_tasks.jsonl --out runs/m7r2 --workers "$W"
  $PY scripts/codex_runner.py --tasks runs/m7r2b_tasks.jsonl --out runs/m7r2b --workers "$W"
  $PY scripts/s26_evidence_sensitivity.py build
  $PY scripts/codex_runner.py --tasks runs/m12_tasks.jsonl --out runs/m12 --workers "$W"
  $PY scripts/codex_runner.py --tasks runs/m12n_tasks.jsonl --out runs/m12n --workers "$W"
  $PY scripts/codex_runner.py --tasks runs/m12i_tasks.jsonl --out runs/m12i --workers "$W"
  $PY scripts/codex_runner.py --tasks runs/m12r_tasks.jsonl --out runs/m12r --workers "$W"
  $PY scripts/codex_runner.py --tasks runs/m12c_tasks.jsonl --out runs/m12c --workers "$W"
  $PY scripts/s27_response_function.py build
  $PY scripts/codex_runner.py --tasks runs/m13_tasks.jsonl --out runs/m13 --workers "$W"
  $PY scripts/codex_runner.py --tasks runs/m13p_tasks.jsonl --out runs/m13p --workers "$W"
  $PY scripts/s28_replication.py build
  $PY scripts/codex_runner.py --tasks runs/m14_tasks.jsonl --out runs/m14 --workers "$W"
}
score() {
  $PY scripts/m1a_score.py
  $PY scripts/s6_score.py > /dev/null
  $PY scripts/s8_selectivity.py > /dev/null
  $PY scripts/s11_extra.py > /dev/null
  $PY scripts/s12_m5_table.py
  $PY scripts/s14_population.py score > /dev/null
  [ -f runs/m7/results.jsonl ] && $PY scripts/s15_population_forecast.py score > /dev/null
  [ -f runs/m8f/results.jsonl ] && $PY scripts/s16_m8.py score > /dev/null
  [ -f runs/m8f/results.jsonl ] && $PY scripts/s17_transport.py > /dev/null
  [ -f runs/m9f/results.jsonl ] && $PY scripts/s18_m5_factorial.py table > /dev/null
  [ -f runs/m10/results.jsonl ] && $PY scripts/s20_leak_probe.py score > /dev/null
  $PY scripts/s19_review_checks.py > /dev/null
  [ -f runs/m11/results.jsonl ] && $PY scripts/s22_temporal.py score > /dev/null
  [ -f runs/m11/results.jsonl ] && $PY scripts/s23_strong_baseline.py > /dev/null
  [ -f runs/m8f2/results.jsonl ] && $PY scripts/s25_retest.py score > /dev/null
  [ -f runs/m12/results.jsonl ] && $PY scripts/s26_evidence_sensitivity.py score > /dev/null
  [ -f runs/m13/results.jsonl ] && $PY scripts/s27_response_function.py score > /dev/null
  [ -f runs/m14/results.jsonl ] && $PY scripts/s28_replication.py score > /dev/null
  [ -f data/pubmed_articles.tsv ] && $PY scripts/s29_pubmed.py score > /dev/null
  $PY scripts/s13_report.py
}
case "$stage" in
  fetch) fetch ;; data) data ;; models) models ;; score) score ;;
  test) $PY -m pytest -q tests ;;
  all) data; score ;;
  *) echo "usage: $0 {fetch|data|models|score|all}"; exit 2 ;;
esac
