# Benchmarks

All numbers from `docs/evaluation.json`, reproducible via
`scripts/fetch_data.py` + `scripts/train.py --data-dir <csvs>`.
Data: FAO desert-locust observations 2020 (CC BY 4.0), 12,475
records (swarms 2,567, bands 1,852, hoppers 3,629, adults 4,427),
presence-only, Jan–May 2020. Snapshots weekly 2020-01-15 +11 weeks;
cell judged if ≥3 observations in prior 42 days and newest ≤21 days
old (1,200 judged, 3,612 refused); label ≥500 ha gregarious area in
same 1-degree cell in next 42 days; prevalence 46.7%. The final
snapshot's label window extends ~3 days beyond the data end.

## Grouped-by-cell 5-fold (215 cells)

| Model | AUC | AP | Brier |
|---|---:|---:|---:|
| GB stumps (shipped) | 0.796 | 0.781 | 0.181 |
| Logistic (from scratch) | 0.762 | 0.716 | 0.199 |
| Static KDE | 0.597 | 0.551 | 0.496 |
| Climatology | 0.500 | 0.531 | 0.249 |

Temporal holdout (train <2020-03-01, n=657; test n=543, prevalence
51.6%): AUC 0.745, AP 0.763, Brier 0.226.

Calibration (out-of-fold): predicted 0.075→realised 0.083 (n=48);
0.150→0.234 (154); 0.253→0.222 (225); 0.347→0.279 (154);
0.447→0.419 (105); 0.550→0.530 (100); 0.654→0.713 (122);
0.747→0.766 (111); 0.846→0.852 (122); 0.933→0.915 (59). Platt was fit
on pooled OOF scores, so calibration/Brier are mildly optimistic;
AUC/AP are not affected.

Safety κ=1.20: WATCH-cleared cells 10.5% of samples, realised surge
8.7% (declared tolerance 10%). Gate realised: TREAT_NOW 74.5%
(n=513), PREPARE 35.1% (239), SURVEY 25.8% (322), WATCH 8.7% (126).

## Stage-clock before/after

Static KDE (τ=21, unweighted): AUC 0.621, capture@20 0.465.
Stage-clock (shipped): AUC 0.655, capture@20 0.563. Full 32-point
grid in `evaluation.json`; shipped constants are the grid best on
capture@20 (tuning disclosed).

## QAFZA policy backtest

12 snapshots, caps 8 teams / 30,000 L / 14 days, partial treatment
allowed for every policy, out-of-fold probabilities. Captured share
of realised future gregarious area / hot-region coverage:

| Policy | Captured | Coverage | Mean cells |
|---|---:|---:|---:|
| **QAFZA** | **0.142** | 0.50 | 9.3 |
| QAFZA no redundancy | 0.146 | 0.49 | 9.3 |
| QAFZA no equity | 0.144 | 0.48 | 9.6 |
| QAFZA no urgency | 0.112 | 0.50 | 9.1 |
| QAFZA no litre cap | 0.079 | 0.49 | 5.1 |
| Probability-only | 0.089 | 0.16 | 2.0 |
| Largest-area | 0.073 | 0.11 | 1.2 |
| Random (50 seeds) | 0.062 | — | — |
| Static-density | 0.048 | 0.11 | 1.3 |

Honest reads (0.2.0, age-adjusted fledging clock; 0.1.0 QAFZA was
0.145 with the un-aged deadline): redundancy decay costs 0.004
capture and buys 0.01 coverage; the equity floor costs 0.002 capture
and buys 0.02 coverage — both kept as declared spread preferences,
switchable.
Probability/largest-area policies choose few huge cells and strand
regions (coverage 0.11–0.16). Captured share is same-cell future
area; prevented fledging landing elsewhere is not credited, which
penalises urgency — it still earns +0.029.

## Text door (0.8.0)
The parsed-dict contracts (0.3.0–0.7.0) never saw the raw text: all
three JSON doors used plain `json.load`, so duplicate keys resolved
silently last-wins. On unmodified 0.7.0 (Yemen/Red Sea FAO example
control treated_ha 4480, cells_allocated 2, max p_upper 0.8851),
duplicate teams 4-then-1 cut treated_ha to 1120 with exit 0 and
duplicate pesticide_litres 6000-then-1500 cut it to 2000;
NaN/Infinity/1e999 in `_`-metadata scored, and oversized/deep/
invalid-UTF-8 text crashed unnamed. 0.8.0 decodes every text door
strictly (duplicates at any depth, non-finite constants, overflow,
>30-digit integers, >100 nesting, invalid UTF-8, lone surrogates
refused by name); bars B1–B5 pass with valid controls byte-identical
to 0.7.0. Headline metrics unchanged, not re-run. Reproduce:
`scripts/text_door_benchmark.py` → `docs/text-door.json`.
