# Changelog

## 0.8.0 — 2026-12-30
- Text door: the three JSON text doors (assess input, gate scenarios,
  model artifact) now decode strictly instead of plain `json.load` —
  duplicate keys at any depth (incl. escaped-key and identical-value
  duplicates), `NaN`/`Infinity`/`-Infinity` constants, float overflow
  (`1e999`), integers over 30 digits, nesting over 100, invalid UTF-8
  and lone surrogates are refused by name before any contract or
  scoring (assess exit 2, gate/model exit 3, existing conventions).
  Measured live on unmodified 0.7.0 with the Yemen/Red Sea FAO example
  (control treated_ha 4480, cells_allocated 2, max p_upper 0.8851):
  duplicate teams 4-then-1 cut treated_ha to 1120 exit 0, duplicate
  pesticide_litres 6000-then-1500 cut it to 2000, NaN/Infinity/1e999
  in `_`-metadata scored, 5000-digit integer / depth-10000 nesting /
  invalid UTF-8 / lone surrogate crashed with unnamed tracebacks,
  gate candidate with duplicate `no_safety` true-then-false passed,
  model.json with duplicate `safety_kappa` 1.0-then-shipped loaded.
  After: pre-registered bars B1-B5 all pass (assess duplicates,
  assess constants/oversized/deep/UTF-8, gate door, model door,
  controls byte-identical to 0.7.0 by stdout sha256). Residuals
  declared: identical-value duplicates refused; dict-API callers
  bypass the text door (parsed-dict contracts still apply);
  digit/depth limits apply inside `_`-metadata too. Headline metrics
  unchanged, not re-run. scripts/text_door_benchmark.py +
  docs/text-door.json; 5 new tests (44 total).

## 0.7.0 — 2026-12-30
- Gate assumption identity: the CI gate now enforces its own promise
  that only no_safety/teams/pesticide_litres/horizon_days may differ.
  `rate_l_per_ha` / `ha_per_team_day` are scenario identity (compared
  by effective value, so spelling out a default still passes) and
  unknown input keys are refused by name before scoring (CLI exit 3).
  Measured pre-registered on 0.6.0 with the real FAO example: 5/5
  tamper cases passed — including teams 4->1 + litres 6000->1500
  masked by throughput 80->800 ha/team-day and dose 0.75->0.075 L/ha
  (treated 4480 -> 11200 ha; honest cut fails at 1120 ha) — and a
  42-case rate x throughput grid was refused 0/42 (24 passed). After:
  5/5 and 42/42 refused by name, controls unchanged (identical /
  explicit-default / _note-only pass; no_safety and honest cut fail).
  Breaking: genuine dose/throughput changes require regenerating the
  baseline; scenario inputs with extra metadata keys are refused
  (only `_note` may differ). Declared residual: `assess` alone still
  ignores unknown top-level keys. `__version__` corrected (was stale
  at 0.5.0). Headline metrics not re-run; no model/allocation code
  touched (scripts/assumption_identity_benchmark.py,
  docs/assumption-identity.json).

## 0.6.0 — 2026-12-27
- CI locust-surge gate: `jaradgate gate --baseline B.json --candidate
  C.json` assesses both safety/capacity configurations on the identical
  observations and decision date and fails by name (exit 1) when
  protection weakens (safety bound removed, teams/litres/horizon
  lowered, cell gate downgrade, p_upper or treated-hectare regression);
  differing observations/as_of and malformed scenarios refused exit 3
  by name. Measured live on 0.5.0: `gate` invalid choice; `--no-safety`
  on the real FAO example downgraded [17,44] PREPARE->SURVEY
  (p_upper 0.3907->0.3482) while assess exited 0 either way. Composite
  GitHub Action gains baseline/candidate gate mode; assess unchanged.
  Headline metrics unchanged, declared not re-run
  (scripts/ci_gate_benchmark.py, docs/ci-gate.json).

## 0.5.0 — 2026-12-26
- Observation contract: payloads are validated whole and refused by
  field name (`ObservationContractError`; CLI exit 2, no sheet;
  unreadable/invalid input file also exit 2). Pre-registered
  benchmark, 29 field-wide one-field corruptions of the real example
  payload: 0.4.0 printed a sheet for 20/29 (9 harmful — type typo
  litres 3360 -> 0 with empty schedule; future/misformatted dates
  and negative area masked as all-SURVEY_FIRST) and crashed unnamed
  on 9. 0.5.0 refuses 29/29; fractional teams/horizon refused;
  weight 0 honoured. Clean output identical; headline metrics
  declared unchanged, not re-run. Declared residual: exact-duplicate
  observations still double-count (train/serve skew if deduped
  silently) (scripts/observation_contract_benchmark.py,
  docs/observation-contract.json).

## 0.4.0 — 2026-12-25
- Model artifact contract: `model.json` is validated whole on load
  (and when a caller passes a dict in) and refused by field name
  (`ModelContractError`; CLI exits 3, no sheet). Pre-registered
  benchmark, 26 one-field mutations on the real highest-risk example
  cell (clean p_upper 0.8851, TREAT_NOW): 0.3.0 silently scored 21/26
  (5 unnamed crashes), 9 harmful (swapped stump left/right ->
  p_upper 0.0393 WATCH; missing safety_kappa silently defaulted to
  1.0, removing the safety inflation). 0.4.0 refuses 26/26 — schema
  23 + embedded sha256 3, neither claimed to do the other's job.
  Sheet carries model fingerprint + assessment date. Model values
  unchanged (sha256 field added); headline metrics declared
  unchanged, not re-run (scripts/artifact_integrity_benchmark.py,
  docs/artifact-integrity.json).

## 0.3.0 — 2026-12-24
- Allocation input contract is now enforced with a named refusal
  (`AllocationInputError`, a `ValueError` subclass; CLI exits 2, no
  sheet). Pre-registered benchmark on a declared synthetic grid of
  21 impossible inputs: 0.2.0 silently accepted 21/21, 5 produced
  internally inconsistent output (negative `litres_used` −1350 L,
  uncovered risk 1350 ha on a 1000 ha cell / −180 ha, duplicate
  cell ids collapsing the schedule to 750 L against a 1500 L
  summary), and 5 were silent empty plans despite TREAT_NOW cells
  (sign-typo `teams: -4` read as "nothing to treat"). 0.3.0
  refuses 21/21 by field name; zero teams/litres/horizon stay
  legal; the valid control allocation is identical to 0.2.0
  (scripts/input_contract_benchmark.py, docs/input-contract.json).
  Model coefficients, features and headline metrics unchanged.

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
