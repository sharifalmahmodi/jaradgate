# JaradGate — desert-locust surge gate & control allocation

**When locusts are breeding, the scarce resource is not a probability
map. It is control teams and litres of pesticide before the hopper
bands fledge — and which valley gets them first.**

JaradGate is an offline, zero-dependency tool for national locust
centres and regional commissions. Given presence-only field
observations (date, lat/lon, type, area, instar), it aggregates them
into 1-degree cells, estimates the probability of a **≥500 ha
gregarious surge in the cell within 42 days**, converts it into a
gate (`TREAT_NOW / PREPARE / SURVEY / WATCH / SURVEY_FIRST`), allocates
scarce teams and ULV pesticide with the original **QAFZA** algorithm,
reports the uncovered risk it could not cover with revisit-by dates,
and prints an Arabic control sheet (ورقة المكافحة) a coordinator can
read aloud.

![Real CLI output on real FAO Yemen/Red Sea observations](docs/screenshots/01-cli-assess.png)

## Why this problem

In the 2019–21 desert-locust upsurge, **2.5 million people were
affected in 2020** and control operations protected the livelihoods
of **more than 40 million people** (FAO); the World Bank estimated
damages and losses of up to **$8.5 billion** in East Africa and Yemen
in 2020 alone. A single 1 km² swarm eats roughly the food of
**35,000 people per day** (FAO). About 50 countries are
locust-affected; Yemen and the Red Sea coast are a classic breeding
zone, which is why the field sheet is Arabic-first. Existing systems
monitor and map — FAO DLIS/SWARMS/RAMSES/eLocust3, Locust-PMS for
pesticide stock, ML presence models (SVM AUC 0.767, RNN-MaxEnt 0.862,
Prithvi 87.7% in published studies). None of the searched systems
allocates scarce teams+litres before fledging, offline, with an
Arabic sheet. See `docs/prior-art-and-market.md`.

## Measured results (not promises)

Validated on **12,475 real FAO observations** (2020, CC BY 4.0;
swarms/bands/hoppers/adults), **1,200 cell-snapshots** over 215
1-degree cells at 12 weekly snapshots, **grouped-by-cell 5-fold** —
every snapshot of a cell stays in one fold. Prevalence of a ≥500 ha
surge within 42 days among judged cells is 46.7% (judged = ≥3
observations in 42 days, newest ≤21 days old; 3,612 cell-snapshots
were refused as SURVEY_FIRST). Presence-only data: every number is
conditional on reporting, and **no output ever claims a cell is
locust-free**.

| Model | AUC | AP | Brier |
|---|---:|---:|---:|
| **JaradGate GB stumps (shipped)** | **0.796** | **0.781** | **0.181** |
| Logistic regression (from scratch) | 0.762 | 0.716 | 0.199 |
| Static KDE score | 0.597 | 0.551 | 0.496 |
| Climatology | 0.500 | 0.531 | 0.249 |

Temporal holdout (train <2020-03-01, test after): AUC **0.745**.
The safety odds-inflation κ=1.20 is calibrated so cells the gate
clears as WATCH realised a surge at most 10% of the time on held-out
cells (measured 8.7%, 10.5% of samples cleared). Gate realised rates:
TREAT_NOW 74.5%, PREPARE 35.1%, SURVEY 25.8%, WATCH 8.7%.

**Adapted known algorithm:** phenology stage-clock kernel-density
score — static recency-decayed area KDE adapted with type weights and
instar-proximity-to-fledging weights, so it estimates *imminent*
gregarious area. Before/after on identical snapshots: AUC
**0.621 → 0.655**, capture@20 of future gregarious area
**0.465 → 0.563**. Constants were selected on a disclosed 32-point
grid (`docs/algorithms.md`); the shipped cell is the grid best on
capture@20, so treat the margin as tuning-set, not untouched-test.

**Original algorithm — QAFZA** (قفزة, the fledging leap; Queueing
Allocation by Fledging-Zone Age), by Sharif Ahmed Mohammed Musaed
AL-MAHMODI: greedy marginal uncovered-risk allocation scoring
`p × (remaining treatable ha + 1000) × treatable-window urgency ×
weight / cost^0.8`, subject to team-day and pesticide-litre caps
(partial treatment of huge cells), spatial redundancy decay, and an
equity floor per region/country, with explicit uncovered-risk
remainder and revisit-by dates. Backtested on the 12 historical
weekly snapshots (8 teams, 30,000 L, 14 days; share of realised
future gregarious area captured): **QAFZA 0.142** vs probability-only
0.089, largest-area 0.073, random 0.062, static-density 0.048.
Ablations are printed honestly in `docs/benchmarks.md` — redundancy
decay costs capture and buys regional coverage; that trade is
declared, not buried.

![Measured skill and calibration](docs/screenshots/02-measured-skill.png)
![QAFZA policy backtest](docs/screenshots/03-policy-backtest.png)

## 0.2.0 — the fledging clock now ages

The fledging deadline was computed from the most advanced instar seen
in the last 14 days **without subtracting that observation's age** —
an instar-5 band seen 14 days ago was reported as fledging in 6 days
although the clock says it already fledged. Pre-registered, then
measured on the real FAO 2020 snapshots (396 judged cells):
deadline changed in **50.8%** of cells, overestimated by ≥3 days in
**41.7%**, already fledged in **10.6%**, mean error 3.09 days, mean
urgency error 0.101 (`scripts/fledging_benchmark.py`,
`docs/fledging-clock.json`). The deadline is now age-adjusted;
QAFZA's backtest under the corrected clock is 0.142 (was 0.145 with
the flattering un-aged deadline) — still ahead of every baseline,
printed honestly.

![Fledging-clock age benchmark](docs/screenshots/04-fledging-clock.png)

## 0.3.0 — impossible allocation inputs are refused, not clamped

The QAFZA input contract was unenforced: impossible values were
silently clamped or accepted and produced a plausible-looking but
wrong plan. Pre-registered, then measured on a declared synthetic
grid of 21 invalid inputs (negative/NaN/inf teams, litres, horizon,
rates; probabilities outside [0, 1]; NaN area/weight/clock/coordinate;
duplicate cell ids): 0.2.0 silently accepted **21/21**. Five outputs
were internally inconsistent — `rate_l_per_ha=-0.75` reported
`litres_used` **−1350 L** (stock grows by spraying), `p_surge=1.5`
reported **1350 ha** uncovered risk on a 1000 ha cell, duplicate cell
ids collapsed the schedule to **750 L** against a **1500 L** summary —
and five were silent empty plans despite TREAT_NOW cells, so a sign
typo (`teams: -4`) printed "(no TREAT_NOW/PREPARE cells — survey and
re-check)". 0.3.0 raises a named refusal (`AllocationInputError`,
CLI exit 2, no sheet) for **21/21**, naming the field; zero
teams/litres/horizon stay legal (a truthful no-resources plan with
uncovered risk reported), and the valid control allocation is
identical to 0.2.0, so no headline number moved
(`scripts/input_contract_benchmark.py`, `docs/input-contract.json`).

![Input-contract benchmark: legacy vs 0.3.0](docs/screenshots/05-input-contract.png)

## 0.4.0 — the model artifact is validated whole, or refused by name

The shipped `model.json` was loaded unvalidated: the features list was
never compared with the code, and a missing `safety_kappa` silently
defaulted to 1.0 — removing the safety inflation without a word.
Pre-registered, then measured with 26 one-field mutations of the
shipped artifact on the real highest-risk example cell (ER
16..17N 39..40E, clean p=0.8652, p_upper=0.8851, TREAT_NOW): 0.3.0
silently scored **21/26** (5 unnamed crashes), **9 harmful** — swapped
stump left/right read the TREAT_NOW cell as WATCH (p_upper 0.0393),
as did init=-20, negative lr and negated Platt a. 0.4.0 refuses
**26/26 by field name** (`ModelContractError`, CLI exit 3, no sheet):
schema catches 23, the embedded sha256 catches the 3 schema-valid-but-
wrong values — neither is claimed to do the other's job. The sheet now
carries the model fingerprint (`22d468d3e35dc8b2`) and its assessment
date, so a stale sheet is distinguishable. Clean p/p_upper/gate are
identical; model values unchanged (sha256 field added), headline
AUC/backtest declared unchanged, not re-run
(`scripts/artifact_integrity_benchmark.py`,
`docs/artifact-integrity.json`).

![Artifact-integrity benchmark: legacy vs 0.4.0](docs/screenshots/06-artifact-integrity.png)

## 0.5.0 — observations are validated whole, or refused by name

Allocation parameters (0.3.0) and the model artifact (0.4.0) were
validated; the observations themselves were trusted. Pre-registered,
then measured with 29 field-wide one-field corruptions of the real
example payload (clean: TREAT_NOW 4, litres_used 3360, schedule 2):
0.4.0 printed a plausible sheet for **20/29** and crashed unnamed on
9; **9 were harmful** — a type typo (`band` for `bands`) silently
dropped all gregarious area (litres 3360 → 0, empty schedule), and
future/misformatted dates and negative area collapsed all 52 cells
to SURVEY_FIRST, masking corruption as insufficient data. 0.5.0
refuses **29/29 by field name** (`ObservationContractError`, CLI
exit 2, no sheet; fractional teams/horizon refused too; weight 0
honoured instead of read as 1.0). Clean output is identical to
0.4.0; headline AUC/backtest declared unchanged, not re-run.
Declared residual: exact-duplicate observations still double-count
(389 duplicate rows in the example; the source FAO export contains
duplicates and the model trained on that distribution, so silent
serve-time dedupe would create train/serve skew)
(`scripts/observation_contract_benchmark.py`,
`docs/observation-contract.json`).

![Observation-contract benchmark: legacy vs 0.5.0](docs/screenshots/07-observation-contract.png)

## 0.6.0 — CI locust-surge gate

`jaradgate gate --baseline B.json --candidate C.json` assesses both
safety/capacity configurations on the identical observations and
decision date and fails by name (exit 1) when protection weakens:
safety upper bound removed, teams/litres lowered, horizon shortened, a
cell gate downgrades, p_upper drops, or treated hectares fall beyond
thresholds. Measured live on 0.5.0: `gate` was an invalid choice, and
dropping safety on the real FAO example downgraded cell [17, 44]
PREPARE → SURVEY (p_upper 0.3907 → 0.3482) while `assess` exited 0
either way; the fixed gate FAILs that candidate with named violations
and PASSes the identical pair (`scripts/ci_gate_benchmark.py`,
`docs/ci-gate.json`; bars pre-registered). The composite GitHub Action
gains baseline/candidate gate mode; assess mode is unchanged. Declared
residual: a policy gate over one locust scenario with operator
thresholds. Headline metrics unchanged, declared not re-run.

![CI locust-surge gate benchmark](docs/screenshots/08-ci-gate.png)

## 0.7.0 — gate assumption identity

The 0.6.0 gate promised that only safety/capacity may differ between
baseline and candidate, but it only enforced identical observations
and `as_of`. The physical assumptions that turn capacity into treated
hectares — `rate_l_per_ha` (ULV dose) and `ha_per_team_day` (team
throughput) — could differ silently, as could unknown/typo'd input
keys (ignored in favour of defaults). Measured pre-registered on the
real FAO example (`scripts/assumption_identity_benchmark.py`, bars
B1–B4): on 0.6.0 all 5 tamper cases **passed**, including a teams
4→1, litres 6000→1500 cut masked by throughput 80→800 and dose
0.75→0.075 L/ha (treated 4480 → 11200 ha on paper; the honest same
cut fails at 1120 ha, −75%), and a 42-case rate×throughput grid was
refused 0/42 (24 passed silently). 0.7.0 refuses any assumption
difference or unknown input key by field name before scoring (CLI
exit 3): tamper 5/5 refused, grid 42/42 refused, controls unchanged
(identical and explicit-default pairs pass, `no_safety` and the
honest cut still fail by name). Declared breaking change: a genuine
dose/throughput change now requires regenerating the baseline, and
scenario inputs carrying extra metadata keys are refused (only
`_note` may differ). `assess` itself still ignores unknown keys —
declared residual. Headline metrics not re-run; no model or
allocation code touched (`docs/assumption-identity.json`).

![Assumption-identity benchmark (PIL rendering of real benchmark output)](docs/screenshots/09-assumption-identity.png)

## 0.8.0 — text door

Every contract above validates an already-parsed dict, but the three
JSON text doors — assess input, gate scenarios, model artifact — used
plain `json.load`, so a file could say two things and only the last
was scored. Measured live on unmodified 0.7.0 (Yemen/Red Sea FAO
example control treated_ha 4480, cells_allocated 2, max p_upper
0.8851): a duplicate `teams` 4-then-1 (also via an escaped key)
silently cut treated_ha to 1120 with exit 0, duplicate
`pesticide_litres` 6000-then-1500 cut it to 2000, and a nested
duplicate observation `area_ha` changed the output; `NaN`/`Infinity`/
`1e999` in `_`-metadata scored; a 5000-digit integer, depth-10000
nesting, invalid UTF-8 and a lone surrogate each crashed with an
unnamed traceback; a gate candidate with duplicate `no_safety`
true-then-false **passed**; `model.json` with duplicate
`safety_kappa` 1.0-then-shipped loaded (the checksum sees only the
parsed dict). Now all three doors decode strictly: duplicate keys at
any depth, `NaN`/`Infinity` constants, float overflow, integers over
30 digits, nesting over 100, invalid UTF-8 and lone surrogates are
refused by name before any contract or scoring (assess exit 2,
gate/model exit 3 — the existing conventions). All five
pre-registered bars pass and valid controls are byte-identical to
0.7.0 (example assess and gate stdout sha256 unchanged). Declared
residuals: identical-value duplicates are refused too (the text is
ambiguous even when both copies agree); dict-API callers bypass the
text door by construction, with the parsed-dict contracts still
applying; the digit/depth limits apply inside `_`-metadata too.
Headline metrics unchanged, not re-run. Protocol:
`scripts/text_door_benchmark.py` → `docs/text-door.json`.

![Text door: duplicate teams and NaN refused by name, bars B1-B5 (PIL rendering of real benchmark output)](docs/screenshots/10-text-door.png)

## Quick start

```bash
pip install .
jaradgate assess examples/yemen-red-sea-2020-02-15.json          # human sheet
jaradgate assess examples/yemen-red-sea-2020-02-15.json --json   # machine output
```

Input is one JSON file: `observations` (date, lat, lon, type in
bands/hoppers/adults/swarms, area_ha, optional instar 1–6 or 7=fledged,
location, country, breeding, weight), plus `teams`,
`pesticide_litres`, `horizon_days` and optional `rate_l_per_ha`
(ULV 0.5–1.0) and `ha_per_team_day`. See `docs/cli-reference.md` and
`examples/` (real FAO Yemen/Red Sea observations; teams/litres there
are labelled illustrative). Cells with <3 observations in 42 days or
a newest observation >21 days old return `SURVEY_FIRST` — the gate
refuses to guess.

No internet, no account, no dependencies: Python ≥3.9 standard library
only. The model is an auditable JSON file
(`src/jaradgate/data/model.json`); every number in a report traces to
it. A GitHub Action (`action.yml`) runs the gate in CI.

## Algorithm provenance

| Component | Source | What changed |
|---|---|---|
| GB stumps, logistic, Platt | Ready-made methods, implemented from scratch | Histogram stumps, numpy-only training, stdlib inference |
| Stage-clock score | Recency-decayed area KDE | **Adapted**: type + instar-clock weights; before/after measured, grid disclosed |
| Safety κ | Odds-space inflation (author's earlier gates) | Calibrated to a declared 10% cleared-cell tolerance |
| **QAFZA allocation** | **Original, from scratch** | Treatable-window urgency + surge floor + cost exponent + redundancy decay + equity floor + partial treatment + uncovered-risk/revisit reporting |

No claim of world-first anything: the gap is documented against the
searched sources in `docs/prior-art-and-market.md`, with its limits.

## Honest limits

- One upsurge season (Jan–May 2020), presence-only reporting.
  Transfer to other seasons/regions is a **pilot hypothesis**;
  local calibration with a centre's own eLocust3/RAMSES history is
  the intended first deployment step.
- The last snapshot's 42-day label window extends ~3 days past the
  data end (10 May 2020) — mild censoring, disclosed.
- The backtest caps (8 teams, 30,000 L) are illustrative national
  scale, and captured share is same-cell future area — prevented
  fledging that would have landed elsewhere is not credited.
- Decision support only. Pesticide is applied only by licensed
  operators with PPE under the national locust centre; JaradGate
  allocates, it never prescribes spraying.

## Docs

`docs/algorithms.md` (formulation, complexity, defence explanation) ·
`docs/benchmarks.md` · `docs/prior-art-and-market.md` ·
`docs/operations-and-safety.md` · `docs/architecture.md` ·
`docs/cli-reference.md` · `docs/faq.md` · `docs/adr/` ·
`docs/scorecard-and-harsh-judge.md`

Built with AI assistance, disclosed plainly: the author designed the
problem, algorithms and gates; AI helped implement and measure. Every
number above is reproducible from `scripts/fetch_data.py` +
`scripts/train.py`. MIT licence.
