# FAQ

**Does WATCH mean the cell is locust-free?** No. Data are
presence-only; WATCH means similar reported cells surged ≤10% of the
time in validation. No observations never means no locusts — that is
why sparse/stale cells return SURVEY_FIRST instead of a guess.

**Why 1-degree cells and 42 days?** 1° matches how regional
commissions summarise breeding zones and keeps counts stable under
sparse reporting; 42 days spans a hopper generation (egg to fledging
is roughly 5–7 weeks), so the label asks "does this breeding cell
produce a surge before the next generation?".

**Why is prevalence so high (46.7%)?** Judged cells are already
active (≥3 recent reports) during an upsurge season. The gate is a
triage tool among active cells, not a map of all land.

**Can it replace DLIS/RAMSES/eLocust3?** No — it consumes their
observations and adds the allocation decision they do not make.
Feed it exports from those systems.

**Why does redundancy decay stay if it costs capture?** Because
bands straddle cell borders and a team sweeping one cell partly
covers its neighbours; the backtest prices the trade (capture
0.166→0.145, hot-region coverage 0.51→0.54). It is switchable in
code (`use_redundancy=False`) for centres that prefer pure capture.

**What does deployment need?** A centre's own observation export,
its real teams/litres/rate, and a local calibration check on one
past season. The core is MIT; calibration packs sustain the project.
