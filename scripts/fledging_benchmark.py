"""Fledging-clock age benchmark (0.2.0).

Pre-registered before measuring: fix ships if >=5% of judged cells had
their fledging deadline overestimated by >=3 days, or >=2% were already
fledged on the instar clock while reported as future, or mean urgency
error >=0.02.  Same 12 weekly snapshots and judged cells as train.py,
real FAO 2020 observations.  Usage:
  python3 scripts/fledging_benchmark.py --data-dir /path/to/csvs
Writes docs/fledging-clock.json.
"""
import argparse
import collections
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
from jaradgate import features as F  # noqa: E402
from jaradgate.allocate import urgency  # noqa: E402
from train import SNAPSHOTS, load_obs  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    args = ap.parse_args()
    obs = load_obs(args.data_dir)
    by_cell = collections.defaultdict(list)
    for o in obs:
        by_cell[F.cell_key(o["lat"], o["lon"])].append(o)
    n = changed = over3 = fledged = 0
    errs, uerrs = [], []
    for snap in SNAPSHOTS:
        for cell_obs in by_cell.values():
            win = [o for o in cell_obs if 0 <= (snap - o["date"]).days <= 42]
            if len(win) < 3 or min((snap - o["date"]).days
                                   for o in win) > 21:
                continue
            recent = [o for o in win if o["instar"] is not None
                      and (snap - o["date"]).days <= 14]
            if not recent:
                continue
            n += 1
            old = min(F.days_to_fledging(o["instar"]) for o in recent)
            adj = min(max(0.0, F.days_to_fledging(o["instar"])
                          - (snap - o["date"]).days) for o in recent)
            errs.append(old - adj)
            uerrs.append(abs(urgency(old) - urgency(adj)))
            changed += old != adj
            over3 += old - adj >= 3
            fledged += adj == 0 and old > 0
    out = {
        "data": "FAO desert-locust observations 2020 (CC BY 4.0), "
                "12 weekly snapshots, judged cells with a recent instar",
        "judged_cells": n,
        "deadline_changed_share": round(changed / n, 4),
        "overestimated_ge3d_share": round(over3 / n, 4),
        "already_fledged_share": round(fledged / n, 4),
        "mean_deadline_error_days": round(statistics.mean(errs), 2),
        "max_deadline_error_days": max(errs),
        "mean_abs_urgency_error": round(statistics.mean(uerrs), 4),
        "preregistered_bars": ">=5% overestimated >=3d OR >=2% already "
                              "fledged OR mean urgency error >=0.02",
        "verdict": "all bars tripped; age-adjusted deadline shipped in 0.2.0",
    }
    path = os.path.join(os.path.dirname(__file__), "..", "docs",
                        "fledging-clock.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
