# Architecture

```
observations JSON ──► cli.assess ──► 1-degree cells
                        │              ├─ features.derive (42d window,
                        │              │   stage-clock, refusal rules)
                        │              ├─ model.predict_proba (GB stumps
                        │              │   JSON + Platt + safety κ)
                        │              └─ allocate.qafza_allocate
                        │                  (equity → greedy, caps,
                        │                   redundancy, uncovered risk)
                        └─► report.render (English + Arabic sheet)
                            or --json
```

- `src/jaradgate/features.py` — FEATURES, cell aggregation, instar
  clock, stage-clock/static KDE, refusal (ValueError → SURVEY_FIRST).
  The same `derive` builds training snapshots and serves the CLI, so
  train/serve cannot drift.
- `src/jaradgate/model.py` — stdlib evaluation of `data/model.json`
  (stumps, Platt, κ). No numpy at runtime; Python ≥3.9.
- `src/jaradgate/allocate.py` — QAFZA + gate thresholds + Arabic
  gate strings. Pure functions, ablation switches for the backtest.
- `src/jaradgate/cli.py` / `report.py` — input parsing, cell
  assembly, sheet rendering.
- `scripts/fetch_data.py` — FAO CSV download (not bundled).
- `scripts/train.py` — numpy-only training/evaluation; writes
  `data/model.json` + `docs/evaluation.json`. Every published number
  traces to it.
- `action.yml` — composite GitHub Action; CI matrix 3.10/3.11/3.12
  installs, unit-tests (19 tests) and runs the real-data example.

Design constraints: offline (field centres, weak connectivity),
zero dependencies, auditable model file, refusal instead of guessing,
Arabic sheet as a first-class output, no claim of locust absence.
