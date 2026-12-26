"""Observation-contract benchmark (0.5.0).

29 field-wide one-field corruptions of the real example payload
(examples/yemen-red-sea-2020-02-15.json; clean: TREAT_NOW 4, PREPARE 6,
SURVEY 9, WATCH 8, SURVEY_FIRST 25, litres_used 3360, schedule 2,
max p_upper 0.8851). The legacy column was measured live on
unmodified 0.4.0 before the fix and is embedded below, labelled;
the fixed column runs live. Bars pre-registered before measuring:
B1 legacy prints a sheet for >=15/29; B2 >=5 harmful (litres fall,
schedule empties, or judged cells collapse to SURVEY_FIRST);
B3 fixed refuses 29/29 by field name; B4 clean output identical;
B5 headline AUC/backtest declared unchanged, not re-run.
Writes docs/observation-contract.json.
"""
import copy
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from jaradgate.cli import assess  # noqa: E402
from jaradgate.contracts import ObservationContractError  # noqa: E402
from jaradgate.allocate import AllocationInputError  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")

# Measured live on unmodified 0.4.0, 2026-12-26 (probe before fix):
# name -> ("sheet", gates, litres_used, schedule_len, max_p_upper)
#      or ("crash", "Type: message")
LEGACY = {
 "lat_999": ("sheet", {"TREAT_NOW": 6, "SURVEY": 1, "PREPARE": 4, "WATCH": 1, "SURVEY_FIRST": 1}, 3360.0, 3, 0.9102),
 "lat_neg999": ("sheet", {"TREAT_NOW": 5, "SURVEY": 3, "WATCH": 1, "PREPARE": 3, "SURVEY_FIRST": 1}, 3360.0, 3, 0.8673),
 "lat_string": ("sheet", {"TREAT_NOW": 5, "SURVEY": 2, "WATCH": 1, "PREPARE": 4, "SURVEY_FIRST": 1}, 3360.0, 3, 0.876),
 "lat_missing": ("crash", "KeyError: 'lat'"),
 "lon_999": ("sheet", {"SURVEY": 5, "PREPARE": 3, "WATCH": 2, "TREAT_NOW": 4, "SURVEY_FIRST": 3}, 3360.0, 2, 0.8725),
 "lon_missing": ("crash", "KeyError: 'lon'"),
 "type_band_typo": ("sheet", {"WATCH": 7, "SURVEY": 18, "PREPARE": 1, "TREAT_NOW": 1, "SURVEY_FIRST": 25}, 0.0, 0, 0.5985),
 "type_BANDS_case": ("sheet", {"WATCH": 7, "SURVEY": 18, "PREPARE": 1, "TREAT_NOW": 1, "SURVEY_FIRST": 25}, 0.0, 0, 0.5985),
 "type_missing": ("crash", "KeyError: 'type'"),
 "area_neg100": ("sheet", {"SURVEY_FIRST": 52}, 0.0, 0, 0.0),
 "area_nan": ("crash", "AllocationInputError: treatable_ha must be finite, got nan"),
 "area_string": ("sheet", {"SURVEY": 14, "TREAT_NOW": 5, "PREPARE": 2, "WATCH": 6, "SURVEY_FIRST": 25}, 3360.0, 4, 0.7679),
 "area_missing": ("sheet", {"WATCH": 16, "PREPARE": 4, "SURVEY": 7, "SURVEY_FIRST": 25}, 0.0, 0, 0.4224),
 "area_none": ("sheet", {"WATCH": 16, "PREPARE": 4, "SURVEY": 7, "SURVEY_FIRST": 25}, 0.0, 0, 0.4224),
 "instar_0": ("sheet", {"WATCH": 7, "PREPARE": 6, "SURVEY": 10, "TREAT_NOW": 4, "SURVEY_FIRST": 25}, 3360.0, 2, 0.94),
 "instar_99": ("sheet", {"WATCH": 17, "SURVEY": 6, "TREAT_NOW": 4, "SURVEY_FIRST": 25}, 3360.0, 2, 0.8681),
 "instar_neg3": ("sheet", {"WATCH": 7, "PREPARE": 6, "SURVEY": 10, "TREAT_NOW": 4, "SURVEY_FIRST": 25}, 3360.0, 2, 0.94),
 "instar_3p5": ("sheet", {"SURVEY": 12, "PREPARE": 7, "TREAT_NOW": 5, "WATCH": 3, "SURVEY_FIRST": 25}, 3360.0, 2, 0.9483),
 "instar_string": ("crash", "TypeError: '>=' not supported between instances of 'str' and 'int'"),
 "date_dmy": ("sheet", {"SURVEY_FIRST": 52}, 0.0, 0, 0.0),
 "date_missing": ("crash", "KeyError: 'date'"),
 "date_future30": ("sheet", {"SURVEY_FIRST": 52}, 0.0, 0, 0.0),
 "breeding_string_false": ("sheet", {"PREPARE": 11, "TREAT_NOW": 14, "SURVEY": 2, "SURVEY_FIRST": 25}, 3360.0, 6, 0.9686),
 "weight_string": ("crash", "ValueError: could not convert string to float: 'high'"),
 "country_numeric": ("sheet", {"WATCH": 8, "PREPARE": 6, "SURVEY": 9, "TREAT_NOW": 4, "SURVEY_FIRST": 25}, 3360.0, 2, 0.8851),
 "teams_2p9": ("sheet", {"WATCH": 8, "PREPARE": 6, "SURVEY": 9, "TREAT_NOW": 4, "SURVEY_FIRST": 25}, 2436.0, 2, 0.8851),
 "horizon_13p5": ("sheet", {"WATCH": 8, "PREPARE": 6, "SURVEY": 9, "TREAT_NOW": 4, "SURVEY_FIRST": 25}, 3240.0, 2, 0.8851),
 "as_of_invalid": ("crash", "ValueError: month must be in 1..12"),
 "observations_dict": ("crash", "TypeError: string indices must be integers, not 'str'"),
}


def allobs(fn):
    def f(p):
        for o in p["observations"]:
            fn(o)
    return f


GRID = [
 ("lat_999", allobs(lambda o: o.update(lat=999))),
 ("lat_neg999", allobs(lambda o: o.update(lat=-999))),
 ("lat_string", allobs(lambda o: o.update(lat="15.9"))),
 ("lat_missing", allobs(lambda o: o.pop("lat", None))),
 ("lon_999", allobs(lambda o: o.update(lon=999))),
 ("lon_missing", allobs(lambda o: o.pop("lon", None))),
 ("type_band_typo", allobs(lambda o: o.update(type="band"))),
 ("type_BANDS_case", allobs(lambda o: o.update(type="BANDS"))),
 ("type_missing", allobs(lambda o: o.pop("type", None))),
 ("area_neg100", allobs(lambda o: o.update(area_ha=-100))),
 ("area_nan", allobs(lambda o: o.update(area_ha=float("nan")))),
 ("area_string", allobs(lambda o: o.update(area_ha="100"))),
 ("area_missing", allobs(lambda o: o.pop("area_ha", None))),
 ("area_none", allobs(lambda o: o.update(area_ha=None))),
 ("instar_0", allobs(lambda o: o.update(instar=0))),
 ("instar_99", allobs(lambda o: o.update(instar=99))),
 ("instar_neg3", allobs(lambda o: o.update(instar=-3))),
 ("instar_3p5", allobs(lambda o: o.update(instar=3.5))),
 ("instar_string", allobs(lambda o: o.update(instar="5"))),
 ("date_dmy", allobs(lambda o: o.update(date="15/02/2020"))),
 ("date_missing", allobs(lambda o: o.pop("date", None))),
 ("date_future30", allobs(lambda o: o.update(date="2020-03-16"))),
 ("breeding_string_false", allobs(lambda o: o.update(breeding="false"))),
 ("weight_string", allobs(lambda o: o.update(weight="high"))),
 ("country_numeric", allobs(lambda o: o.update(country=123))),
 ("teams_2p9", lambda p: p.update(teams=2.9)),
 ("horizon_13p5", lambda p: p.update(horizon_days=13.5)),
 ("as_of_invalid", lambda p: p.update(as_of="2020-13-01")),
 ("observations_dict", lambda p: p.update(observations={"a": 1})),
]


def main():
    payload = json.load(open(os.path.join(
        ROOT, "examples/yemen-red-sea-2020-02-15.json")))
    clean = assess(copy.deepcopy(payload))
    gates = {}
    for c in clean["cells"]:
        gates[c["gate"]] = gates.get(c["gate"], 0) + 1
    clean_summary = {"gates": gates,
                     "litres_used": clean["summary"]["litres_used"],
                     "schedule_len": len(clean["schedule"]),
                     "max_p_upper": round(max(
                         c["p_upper"] for c in clean["cells"]), 4)}
    clean_identical = clean_summary == {
        "gates": {"WATCH": 8, "PREPARE": 6, "SURVEY": 9, "TREAT_NOW": 4,
                  "SURVEY_FIRST": 25},
        "litres_used": 3360.0, "schedule_len": 2, "max_p_upper": 0.8851}

    rows, legacy_sheet, harmful, refused = [], 0, 0, 0
    for name, fn in GRID:
        leg = LEGACY[name]
        row = {"corruption": name}
        if leg[0] == "sheet":
            legacy_sheet += 1
            row["legacy"] = {"gates": leg[1], "litres_used": leg[2],
                             "schedule_len": leg[3], "max_p_upper": leg[4]}
            if leg[2] < 3360.0 or leg[3] == 0 \
                    or leg[1].get("SURVEY_FIRST", 0) > 25:
                harmful += 1
                row["harmful"] = True
        else:
            row["legacy"] = {"crash": leg[1]}
        p = copy.deepcopy(payload)
        fn(p)
        try:
            assess(p)
            row["fixed"] = "ACCEPTED (BUG)"
        except (ObservationContractError, AllocationInputError) as exc:
            refused += 1
            row["fixed"] = f"refused: {str(exc)[:160]}"
        rows.append(row)

    # Legal control: weight 0 is honoured, not silently read as 1.0.
    p = copy.deepcopy(payload)
    for o in p["observations"]:
        o["weight"] = 0
    w0 = assess(p)
    weight0_honoured = all(c.get("weight", 1.0) == 0.0
                           for c in w0["cells"])

    out = {"benchmark": "observation-contract 0.5.0",
           "clean": clean_summary, "clean_identical_to_0_4_0": clean_identical,
           "corruptions": len(GRID), "legacy_sheet": legacy_sheet,
           "legacy_crash_unnamed": len(GRID) - legacy_sheet,
           "harmful": harmful, "fixed_refused_by_name": refused,
           "weight_zero_honoured": weight0_honoured,
           "residual_declared": "exact-duplicate observations still "
           "double-count (389 duplicate rows in the example payload; "
           "source FAO export contains duplicates and the model was "
           "trained on that distribution — dedupe would create "
           "train/serve skew)",
           "headline_declared_unchanged_not_rerun": True,
           "rows": rows}
    with open(os.path.join(ROOT, "docs/observation-contract.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(f"clean identical to 0.4.0: {clean_identical} {clean_summary}")
    print(f"legacy sheet {legacy_sheet}/{len(GRID)}, "
          f"unnamed crash {len(GRID) - legacy_sheet}, harmful {harmful}")
    print(f"fixed refused by name {refused}/{len(GRID)}; "
          f"weight 0 honoured: {weight0_honoured}")
    for r in rows:
        print(f"  {r['corruption']:<24} legacy="
              f"{'sheet' if 'gates' in r['legacy'] else 'crash'}"
              f"{' HARMFUL' if r.get('harmful') else ''}  {r['fixed'][:90]}")


if __name__ == "__main__":
    main()
