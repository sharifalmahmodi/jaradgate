# ADR 0003: Regional equity floor in QAFZA

Pure greedy allocation strands regions whose cells are individually
smaller (probability-only hot-region coverage 0.16). QAFZA reserves
the best TREAT_NOW cell of each region/country first, within 10% of
the litre stock (share selected on the backtest; 25% measured
worse). Result: coverage 0.54 and capture also improved vs no-equity
(0.145 vs 0.137) on 2020 snapshots. The floor is a values constraint
with a measured price, reported either way in benchmarks.
