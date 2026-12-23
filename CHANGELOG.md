# Changelog

## 0.2.0 — 2026-12-24
- Fledging deadline is now age-adjusted: each recent instar
  observation contributes max(0, clock(instar) - age) instead of the
  un-aged clock value. Pre-registered benchmark on FAO 2020 snapshots
  (396 judged cells): deadline changed 50.8%, overestimated >=3d in
  41.7%, already fledged 10.6%, mean urgency error 0.101
  (scripts/fledging_benchmark.py, docs/fledging-clock.json).
- QAFZA backtest re-run under the corrected clock: captured share
  0.142 (0.1.0: 0.145), equity/redundancy trades re-printed honestly.
  Model coefficients unchanged (features untouched).

## 0.1.0 — 2026-12-20
- First release. Surge-probability model (GB stumps from scratch)
  trained on 12,475 FAO 2020 desert-locust observations / 1,200
  cell-snapshots; grouped-by-cell AUC 0.796, temporal holdout 0.745.
- Phenology stage-clock KDE adapted from static recency-decayed KDE,
  before/after measured (capture@20 0.465 -> 0.563).
- QAFZA allocation algorithm (original) with treatable-window
  urgency, spatial redundancy decay, equity floor, partial
  treatment and uncovered-risk reporting; historical policy
  backtest vs four coordinator-plausible orders.
- Arabic control sheet (ورقة المكافحة), SURVEY_FIRST refusal,
  GitHub Action, CI matrix.
