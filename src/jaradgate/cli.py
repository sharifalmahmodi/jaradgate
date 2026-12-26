"""CLI: jaradgate assess input.json [--json] [--no-safety]

Input JSON: {"as_of": "2020-03-01", "teams": 4,
"pesticide_litres": 8000, "horizon_days": 14,
"rate_l_per_ha": 0.75, "ha_per_team_day": 80,
"observations": [{"date","lat","lon","type","area_ha","instar"?,
"location"?,"country"?,"breeding"?,"weight"?}...]}
``type`` is bands/hoppers/adults/swarms; ``instar`` 1-6, or 7 for
fledged.  ``weight`` (crop/people exposure of the cell) is optional.
"""
import argparse
import collections
import json
import sys

from .allocate import AllocationInputError, qafza_allocate
from .contracts import ObservationContractError, validate_payload
from .features import cell_key, derive
from .model import (ModelContractError, load_model,
                    model_fingerprint, predict_proba, safety_upper)
from .report import render


def assess(payload, use_safety=True):
    model = load_model()
    # 0.5.0: observations validated whole, refused by field name —
    # a type typo or future date must never print a plausible sheet.
    as_of, obs = validate_payload(payload)
    by_cell = collections.defaultdict(list)
    for o in obs:
        by_cell[cell_key(o["lat"], o["lon"])].append(o)

    judged, unjudged = [], []
    for cell in sorted(by_cell):
        cell_obs = by_cell[cell]
        neighbours = [o for dc in (-1, 0, 1) for dl in (-1, 0, 1)
                      if (dc, dl) != (0, 0)
                      for o in by_cell.get((cell[0] + dc, cell[1] + dl), [])]
        countries = [o.get("country") for o in cell_obs if o.get("country")]
        locations = [o.get("location") for o in cell_obs if o.get("location")]
        weights = [float(o["weight"]) for o in cell_obs
                   if o.get("weight") is not None]  # weight 0 honoured
        base = {"cell": list(cell),
                "region": (collections.Counter(countries).most_common(1)[0][0]
                           if countries else "-"),
                "location": locations[0] if locations else "",
                "weight": max(weights) if weights else 1.0}
        try:
            feats, extras = derive(cell_obs, neighbours, as_of,
                                   cell[0] + 0.5, cell[1] + 0.5)
        except ValueError as exc:
            unjudged.append({**base, "gate": "SURVEY_FIRST",
                             "p_surge": 0.0, "p_upper": 0.0,
                             "allocated": False, "reason": str(exc)})
            continue
        p = predict_proba(feats, model)
        p_upper = safety_upper(p, model) if use_safety else p
        judged.append({**base, "p_surge": p, "p_upper": p_upper,
                       "treatable_ha": extras["treatable_ha"],
                       "greg_area_42": extras["greg_area_42"],
                       "greg_area_14": extras["greg_area_14"],
                       "n_obs_42": extras["n_obs_42"],
                       "newest_age_days": extras["newest_age_days"],
                       "instar_max": extras["instar_max"],
                       "days_to_fledging": extras["days_to_fledging"],
                       "clock_score": extras["clock_score"],
                       "features": feats})
    alloc_input = [{**j, "cell": tuple(j["cell"]), "p_gate": j["p_upper"]}
                   for j in judged]
    schedule, allocated, summary = qafza_allocate(
        alloc_input, teams=payload.get("teams", 4),
        pesticide_litres=payload.get("pesticide_litres", 8000),
        horizon_days=payload.get("horizon_days", 14),
        rate_l_per_ha=payload.get("rate_l_per_ha", 0.75),
        ha_per_team_day=payload.get("ha_per_team_day", 80),
        as_of=as_of)
    by_cell_out = {tuple(a["cell"]): a for a in allocated}
    cells_out = []
    for j in judged:
        a = by_cell_out[tuple(j["cell"])]
        cells_out.append({**j, "gate": a["gate"], "score": a["score"],
                          "allocated": a["allocated"],
                          "litres": a["litres"], "team_days": a["team_days"]})
    return {"as_of": as_of.isoformat(),
            "model_fingerprint": model_fingerprint(model),
            "cells": cells_out + unjudged,
            "schedule": schedule, "summary": summary}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="jaradgate", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("assess", help="assess locust cells from a JSON file")
    a.add_argument("input")
    a.add_argument("--json", action="store_true",
                   help="print JSON instead of the sheet")
    a.add_argument("--no-safety", action="store_true",
                   help="gate on raw probability instead of the safety upper bound")
    args = parser.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            payload = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"jaradgate: cannot read input: {exc}", file=sys.stderr)
        return 2
    try:
        result = assess(payload, use_safety=not args.no_safety)
    except ModelContractError as exc:
        # Named refusal (0.4.0): a malformed/corrupt model artifact
        # must never score cells — no sheet at all.
        print(f"jaradgate: invalid model artifact: {exc}", file=sys.stderr)
        return 3
    except ObservationContractError as exc:
        print(f"jaradgate: {exc}", file=sys.stderr)
        return 2
    except AllocationInputError as exc:
        # Named refusal (0.3.0): no sheet for an impossible plan —
        # a sign typo must never read as "nothing to treat".
        print(f"jaradgate: invalid allocation input: {exc}",
              file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
