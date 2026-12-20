# Changelog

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
