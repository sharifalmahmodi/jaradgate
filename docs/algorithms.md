# Algorithms

## 1. Adapted known: phenology stage-clock KDE

**Ready-made form.** A recency-decayed area kernel-density score,
`S = Σ area_i · exp(-age_i / τ)` over recent observations — the
standard "recent density" heuristic behind hotspot maps.

**Why it is not enough here.** A fifth-instar hopper band fledges in
about a week; a first-instar band in about five weeks; a swarm is
already flying and may leave; scattered adults may never gregarise.
Static KDE prices them by area alone.

**Adaptation.** Each observation is weighted by type
(bands 1.0, swarms 0.85, hoppers 0.7, adults 0.35) and by an instar
clock (instar 1→0.725 … 5/6→1.175, fledged 1.1), with τ=14 days
instead of the static τ=21. The score estimates imminent gregarious
area, not just recent area. It is also a model feature (`log_clock`).

**Before/after, same 1,200 snapshots** (`docs/evaluation.json`):
AUC 0.621 → 0.655; capture@20 (share of realised future gregarious
area in the top-20 cells per snapshot) 0.465 → 0.563. Constants were
selected on a disclosed grid (τ ∈ {14,21,28,42} × type weights on/off
× instar scale {0, 0.5, 1, 1.5} around the shipped weights); the
shipped cell is the grid best on capture@20. That is tuning on the
evaluation snapshots — the margin is real on this season but should
be re-measured on a second season before being quoted as general.
Where it does not help: as a standalone probability it is
uncalibrated (Brier 0.496 after Platt) — it ranks, it does not
forecast; that is the GB model's job.

## 2. Original: QAFZA (قفزة)

**QAFZA — Queueing Allocation by Fledging-Zone Age**, designed from
scratch by Sharif Ahmed Mohammed Musaed AL-MAHMODI for the constraint
combination no searched system handles: scarce teams *and* litres,
each cell on its own instar clock, partial treatment of huge cells,
neighbour redundancy, a regional equity floor, and an explicit
uncovered-risk remainder — offline, from presence-only reports.

### Formulation

For candidate cell *j* (gate TREAT_NOW/PREPARE, treatable ≥50 ha):

```
value_j = p_j · (remaining_ha_j + 1000) · urgency(dtf_j) · weight_j · discount_j
cost_j  = max(litres_j / litres_total, team_days_j / team_days_total)
score_j = value_j / cost_j^0.8
urgency(d) = 0.45 if d ≤ 0 (fledged)
             0.5 + 0.5·exp(-(d-7)² / (2·12²)) otherwise
```

- `p_j` raw surge probability (ranking on the safety upper saturates
  and measured worse); the gate itself uses the safety upper.
- `+1000 ha` surge floor: prices what a surging cell becomes. A pure
  treatable/cost ratio cancels area entirely, because litres and
  team-days are both proportional to treatable hectares.
- Treatable-window urgency peaks ~7 days before fledging
  (concentrated bands, still killable from the ground), lower for
  young instars (time remains) and lowest once fledged. A plain
  decay-toward-fledging urgency measured worse (rejected, below).
- Selecting a cell multiplies neighbours' value by 0.65 (ring 1) /
  0.85 (ring 2): bands straddle cell borders and teams sweep across.
- Equity floor: the best TREAT_NOW cell of each region/country is
  reserved first, in score order, within 10% of the litre stock.
- Partial treatment: a cell larger than remaining caps is treated
  partially (≥100 ha chunk) and can be topped up greedily; marginal
  value is recomputed on remaining hectares.
- Remainder: uncovered expected hectares per cell with a revisit-by
  date = as-of + days-to-fledging. Nothing is silently dropped.

### Pseudocode

```
candidates = cells with gate in {TREAT_NOW, PREPARE}, treatable >= 50
for region in regions sorted by best TREAT_NOW score:   # equity floor
    select best cell of region within equity litre budget (partial ok)
while caps remain and some candidate affordable:        # greedy
    select argmax score_j (recomputed; discounts applied)
report schedule, caps used, uncovered risk + revisit-by dates
```

Complexity: O(R·C + S·C) for R regions, C candidates, S selections
(each selection rescans candidates and updates ring discounts);
trivially fast for national scale (hundreds of cells).

### Edge cases

- Zero teams/litres → empty schedule, full uncovered risk reported.
- Cell treatable <50 ha → never dispatched (survey instead).
- Unknown instar → days-to-fledging defaults to 21 (mid-window).
- Already fledged/swarm cells → urgency 0.45, still allocatable.
- Weight (crop/people) absent → 1.0; present → multiplies value.

### Measured proof (12 weekly snapshots, 8 teams, 30,000 L, 14 days)

Captured share of realised future gregarious area: **QAFZA 0.142**,
probability-only 0.089, largest-area 0.073, random 0.062,
static-density 0.048. Ablations: no urgency 0.112 (urgency earns its
place), no equity 0.144 with hot-region coverage 0.48 vs 0.50
(equity costs a little capture, buys spread), no redundancy 0.146
but coverage 0.49 vs 0.50 (same declared trade), no litre cap
0.079 (the cap term in the score improves choices even before it
binds). Constants (1000 ha, 0.8, window, 10% equity) were selected
on this backtest; 12 snapshots is a small sample and margins should
be re-measured per region/season. Rejected forms, measured worse:
decay urgency, ranking on safety-upper p, all-or-nothing treatment,
equity share 25%.

### Defence explanation (for the author to present)

"Monitoring systems tell a centre where locusts are. QAFZA answers
the harder question: with four teams and six thousand litres, which
cells do you treat *before the bands fledge*, and what risk are you
knowingly leaving uncovered, by when must you revisit it? It scores
each cell by expected surge value on its instar clock — peak value
just before fledging, because after that the target flies — prices
both scarce resources, discounts neighbours a team will partly cover
anyway, guarantees every region its best cell first, treats huge
cells partially instead of skipping them, and prints the uncovered
remainder in Arabic. On the 2020 upsurge snapshots it captured 0.142
of realised future gregarious area against 0.089 for
probability-only ranking under identical caps."

## 3. Model: GB stumps from scratch

Histogram gradient-boosted stumps (350 trees, lr 0.06, λ=1),
implemented in numpy in `scripts/train.py`, shipped as auditable JSON,
evaluated with the standard library only. 24 features: log area by
type (42d), gregarious area 42d/14d, counts, trend, recency, instar
max/mean, fledging/breeding share, cell lat/lon, season, max area,
stage-clock and static-KDE scores, neighbour gregarious area/count.
Platt calibration fit on pooled out-of-fold raw scores; safety κ=1.20
calibrated to the declared 10% cleared-cell tolerance. Feature-group
ablations (grouped OOF AUC, full 0.796): no recency/trend 0.779,
no clock/instar 0.794, no type split 0.794, no neighbour 0.799,
no geo/season 0.799 — neighbour/geo removal *improving* AUC slightly
is reported, not hidden; they are kept for transfer plausibility and
flagged for re-measurement.
