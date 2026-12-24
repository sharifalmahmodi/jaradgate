"""Allocation input-contract benchmark (0.3.0).

Pre-registered in jaradgate-contract-work/preregistration.md before
measuring.  Declared synthetic grid: 21 invalid inputs to
qafza_allocate on a two-cell base ((15,43) YE p=0.8 1000 ha,
(16,45) ER p=0.7 800 ha, days_to_fledging=7), plus valid and
zero-resource controls.  Bars: ship the fix if >=1 invalid case is
silently accepted, OR >=1 accepted case is internally inconsistent
(negative litres_used, schedule-vs-summary mismatch, uncovered risk
outside [0, treatable]), OR >=1 is a silent empty plan despite
TREAT_NOW cells.

The legacy_0_2_0 block below was captured by running this script
against unmodified 0.2.0 on 2026-12-24 and embedded verbatim, so
the shipped script stays reproducible after the fix: re-running it
re-measures the current code and rewrites docs/input-contract.json.
"""
import copy
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from jaradgate.allocate import qafza_allocate  # noqa: E402

NAN = float("nan")
INF = float("inf")


def cell(cid=(15, 43), region="YE", p=0.8, p_gate=None, treatable=1000.0,
         dtf=7.0, weight=1.0):
    return {"cell": cid, "region": region, "p_surge": p,
            "p_gate": p if p_gate is None else p_gate,
            "treatable_ha": treatable, "days_to_fledging": dtf,
            "weight": weight}


def base():
    return [cell(), cell((16, 45), "ER", 0.7, treatable=800.0)]


BASE_KW = {"teams": 4, "pesticide_litres": 8000.0, "horizon_days": 14}

# (name, cells, kwargs-overrides)
INVALID_CASES = [
    ("teams=-4", base(), {"teams": -4}),
    ("pesticide_litres=-8000", base(), {"pesticide_litres": -8000.0}),
    ("horizon_days=-14", base(), {"horizon_days": -14}),
    ("rate_l_per_ha=-0.75", base(), {"rate_l_per_ha": -0.75}),
    ("rate_l_per_ha=0 (10 L stock)", base(),
     {"rate_l_per_ha": 0.0, "pesticide_litres": 10.0}),
    ("ha_per_team_day=-80", base(), {"ha_per_team_day": -80.0}),
    ("ha_per_team_day=0", base(), {"ha_per_team_day": 0.0}),
    ("teams=NaN", base(), {"teams": NAN}),
    ("pesticide_litres=inf", base(), {"pesticide_litres": INF}),
    ("equity_share=1.5", base(), {"equity_share": 1.5}),
    ("p_surge=1.5", [cell(p=1.5)], {"pesticide_litres": 75.0}),
    ("p_surge=-0.2 (p_gate=0.8)", [cell(p=-0.2, p_gate=0.8)],
     {"pesticide_litres": 75.0}),
    ("p_surge=NaN", [cell(p=NAN), cell((16, 45), "ER", 0.7,
                                       treatable=800.0)], {}),
    ("p_gate=2.0", [cell(p_gate=2.0)], {}),
    ("treatable_ha=NaN", [cell(treatable=NAN),
                          cell((16, 45), "ER", 0.7, treatable=800.0)], {}),
    ("treatable_ha=-1000", [cell(treatable=-1000.0),
                            cell((16, 45), "ER", 0.7, treatable=800.0)],
     {}),
    ("weight=-1", [cell(weight=-1.0)], {}),
    ("weight=NaN", [cell(weight=NAN)], {}),
    ("days_to_fledging=NaN", [cell(dtf=NAN)], {}),
    ("cell=(NaN,43)", [cell(cid=(NAN, 43))], {}),
    ("duplicate cell ids", [cell(), cell()],
     {"teams": 10, "pesticide_litres": 100000.0}),
]

CONTROLS = [
    ("valid base", base(), {}),
    ("zero teams", base(), {"teams": 0}),
    ("zero litres", base(), {"pesticide_litres": 0.0}),
    ("zero horizon", base(), {"horizon_days": 0}),
]


def clean(x):
    if isinstance(x, float) and not math.isfinite(x):
        return str(x)  # "nan" / "inf" — keep JSON valid and honest
    return round(x, 2) if isinstance(x, float) else x


def run_case(cells, overrides):
    kw = {**BASE_KW, **overrides}
    total_treatable = sum(c["treatable_ha"] for c in cells
                          if isinstance(c.get("treatable_ha"), (int, float))
                          and math.isfinite(c["treatable_ha"])
                          and c["treatable_ha"] > 0)
    treat_now = any(isinstance(c.get("p_gate"), (int, float))
                    and math.isfinite(c["p_gate"]) and c["p_gate"] >= 0.55
                    for c in cells)
    try:
        schedule, _jobs, summary = qafza_allocate(
            copy.deepcopy(cells), **kw)
    except Exception as exc:  # noqa: BLE001 - refusal is the outcome
        return {"outcome": "refused", "error": type(exc).__name__,
                "message": str(exc)}
    sched_litres = sum(a["litres"] for a in schedule)
    sched_treated = sum(a["treated_ha"] for a in schedule)
    inconsistent = (
        (isinstance(summary["litres_used"], float)
         and not math.isfinite(summary["litres_used"]))
        or summary["litres_used"] < 0
        or abs(sched_litres - summary["litres_used"]) > 0.11
        or abs(sched_treated - summary["treated_ha"]) > 0.11
        or summary["uncovered_risk_ha"] < 0
        or summary["uncovered_risk_ha"] > total_treatable + 0.11)
    return {
        "outcome": "accepted",
        "schedule_rows": len(schedule),
        "cells_allocated": summary["cells_allocated"],
        "treated_ha": clean(summary["treated_ha"]),
        "schedule_treated_ha": clean(sched_treated),
        "litres_used": clean(summary["litres_used"]),
        "schedule_litres": clean(sched_litres),
        "uncovered_risk_ha": clean(summary["uncovered_risk_ha"]),
        "inconsistent": bool(inconsistent),
        "silent_empty_plan": bool(treat_now and not schedule),
    }


def measure():
    invalid = {name: run_case(cells, kw)
               for name, cells, kw in INVALID_CASES}
    controls = {name: run_case(cells, kw) for name, cells, kw in CONTROLS}
    # Full valid-control output, for the byte-identical check.
    schedule, _jobs, summary = qafza_allocate(base(), **BASE_KW)
    return {
        "invalid_cases": invalid,
        "controls": controls,
        "valid_control_schedule": schedule,
        "valid_control_summary": summary,
        "silently_accepted": sum(1 for r in invalid.values()
                                 if r["outcome"] == "accepted"),
        "inconsistent_cases": [n for n, r in invalid.items()
                               if r.get("inconsistent")],
        "silent_empty_plans": [n for n, r in invalid.items()
                               if r.get("silent_empty_plan")],
    }


# Captured verbatim from unmodified 0.2.0 on 2026-12-24 (see docstring).
LEGACY_0_2_0 = {'controls': {'valid base': {'cells_allocated': 2,
                             'inconsistent': False,
                             'litres_used': 1350.0,
                             'outcome': 'accepted',
                             'schedule_litres': 1350.0,
                             'schedule_rows': 2,
                             'schedule_treated_ha': 1800.0,
                             'silent_empty_plan': False,
                             'treated_ha': 1800.0,
                             'uncovered_risk_ha': 0.0},
              'zero horizon': {'cells_allocated': 0,
                               'inconsistent': False,
                               'litres_used': 0.0,
                               'outcome': 'accepted',
                               'schedule_litres': 0,
                               'schedule_rows': 0,
                               'schedule_treated_ha': 0,
                               'silent_empty_plan': True,
                               'treated_ha': 0.0,
                               'uncovered_risk_ha': 1360.0},
              'zero litres': {'cells_allocated': 0,
                              'inconsistent': False,
                              'litres_used': 0.0,
                              'outcome': 'accepted',
                              'schedule_litres': 0,
                              'schedule_rows': 0,
                              'schedule_treated_ha': 0,
                              'silent_empty_plan': True,
                              'treated_ha': 0.0,
                              'uncovered_risk_ha': 1360.0},
              'zero teams': {'cells_allocated': 0,
                             'inconsistent': False,
                             'litres_used': 0.0,
                             'outcome': 'accepted',
                             'schedule_litres': 0,
                             'schedule_rows': 0,
                             'schedule_treated_ha': 0,
                             'silent_empty_plan': True,
                             'treated_ha': 0.0,
                             'uncovered_risk_ha': 1360.0}},
 'inconsistent_cases': ['rate_l_per_ha=-0.75',
                        'pesticide_litres=inf',
                        'p_surge=1.5',
                        'p_surge=-0.2 (p_gate=0.8)',
                        'duplicate cell ids'],
 'invalid_cases': {'cell=(NaN,43)': {'cells_allocated': 1,
                                     'inconsistent': False,
                                     'litres_used': 750.0,
                                     'outcome': 'accepted',
                                     'schedule_litres': 750.0,
                                     'schedule_rows': 1,
                                     'schedule_treated_ha': 1000.0,
                                     'silent_empty_plan': False,
                                     'treated_ha': 1000.0,
                                     'uncovered_risk_ha': 0.0},
                   'days_to_fledging=NaN': {'cells_allocated': 1,
                                            'inconsistent': False,
                                            'litres_used': 750.0,
                                            'outcome': 'accepted',
                                            'schedule_litres': 750.0,
                                            'schedule_rows': 1,
                                            'schedule_treated_ha': 1000.0,
                                            'silent_empty_plan': False,
                                            'treated_ha': 1000.0,
                                            'uncovered_risk_ha': 0.0},
                   'duplicate cell ids': {'cells_allocated': 1,
                                          'inconsistent': True,
                                          'litres_used': 1500.0,
                                          'outcome': 'accepted',
                                          'schedule_litres': 750.0,
                                          'schedule_rows': 1,
                                          'schedule_treated_ha': 1000.0,
                                          'silent_empty_plan': False,
                                          'treated_ha': 2000.0,
                                          'uncovered_risk_ha': 0.0},
                   'equity_share=1.5': {'cells_allocated': 2,
                                        'inconsistent': False,
                                        'litres_used': 1350.0,
                                        'outcome': 'accepted',
                                        'schedule_litres': 1350.0,
                                        'schedule_rows': 2,
                                        'schedule_treated_ha': 1800.0,
                                        'silent_empty_plan': False,
                                        'treated_ha': 1800.0,
                                        'uncovered_risk_ha': 0.0},
                   'ha_per_team_day=-80': {'cells_allocated': 0,
                                           'inconsistent': False,
                                           'litres_used': 0.0,
                                           'outcome': 'accepted',
                                           'schedule_litres': 0,
                                           'schedule_rows': 0,
                                           'schedule_treated_ha': 0,
                                           'silent_empty_plan': True,
                                           'treated_ha': 0.0,
                                           'uncovered_risk_ha': 1360.0},
                   'ha_per_team_day=0': {'cells_allocated': 0,
                                         'inconsistent': False,
                                         'litres_used': 0.0,
                                         'outcome': 'accepted',
                                         'schedule_litres': 0,
                                         'schedule_rows': 0,
                                         'schedule_treated_ha': 0,
                                         'silent_empty_plan': True,
                                         'treated_ha': 0.0,
                                         'uncovered_risk_ha': 1360.0},
                   'horizon_days=-14': {'cells_allocated': 0,
                                        'inconsistent': False,
                                        'litres_used': 0.0,
                                        'outcome': 'accepted',
                                        'schedule_litres': 0,
                                        'schedule_rows': 0,
                                        'schedule_treated_ha': 0,
                                        'silent_empty_plan': True,
                                        'treated_ha': 0.0,
                                        'uncovered_risk_ha': 1360.0},
                   'p_gate=2.0': {'cells_allocated': 1,
                                  'inconsistent': False,
                                  'litres_used': 750.0,
                                  'outcome': 'accepted',
                                  'schedule_litres': 750.0,
                                  'schedule_rows': 1,
                                  'schedule_treated_ha': 1000.0,
                                  'silent_empty_plan': False,
                                  'treated_ha': 1000.0,
                                  'uncovered_risk_ha': 0.0},
                   'p_surge=-0.2 (p_gate=0.8)': {'cells_allocated': 1,
                                                 'inconsistent': True,
                                                 'litres_used': 75.0,
                                                 'outcome': 'accepted',
                                                 'schedule_litres': 75.0,
                                                 'schedule_rows': 1,
                                                 'schedule_treated_ha': 100.0,
                                                 'silent_empty_plan': False,
                                                 'treated_ha': 100.0,
                                                 'uncovered_risk_ha': -180.0},
                   'p_surge=1.5': {'cells_allocated': 1,
                                   'inconsistent': True,
                                   'litres_used': 75.0,
                                   'outcome': 'accepted',
                                   'schedule_litres': 75.0,
                                   'schedule_rows': 1,
                                   'schedule_treated_ha': 100.0,
                                   'silent_empty_plan': False,
                                   'treated_ha': 100.0,
                                   'uncovered_risk_ha': 1350.0},
                   'p_surge=NaN': {'cells_allocated': 1,
                                   'inconsistent': False,
                                   'litres_used': 600.0,
                                   'outcome': 'accepted',
                                   'schedule_litres': 600.0,
                                   'schedule_rows': 1,
                                   'schedule_treated_ha': 800.0,
                                   'silent_empty_plan': False,
                                   'treated_ha': 800.0,
                                   'uncovered_risk_ha': 0.0},
                   'pesticide_litres=-8000': {'cells_allocated': 0,
                                              'inconsistent': False,
                                              'litres_used': 0.0,
                                              'outcome': 'accepted',
                                              'schedule_litres': 0,
                                              'schedule_rows': 0,
                                              'schedule_treated_ha': 0,
                                              'silent_empty_plan': True,
                                              'treated_ha': 0.0,
                                              'uncovered_risk_ha': 1360.0},
                   'pesticide_litres=inf': {'cells_allocated': 2,
                                            'inconsistent': True,
                                            'litres_used': 'nan',
                                            'outcome': 'accepted',
                                            'schedule_litres': 1350.0,
                                            'schedule_rows': 2,
                                            'schedule_treated_ha': 1800.0,
                                            'silent_empty_plan': False,
                                            'treated_ha': 1800.0,
                                            'uncovered_risk_ha': 0.0},
                   'rate_l_per_ha=-0.75': {'cells_allocated': 2,
                                           'inconsistent': True,
                                           'litres_used': -1350.0,
                                           'outcome': 'accepted',
                                           'schedule_litres': -1350.0,
                                           'schedule_rows': 2,
                                           'schedule_treated_ha': 1800.0,
                                           'silent_empty_plan': False,
                                           'treated_ha': 1800.0,
                                           'uncovered_risk_ha': 0.0},
                   'rate_l_per_ha=0 (10 L stock)': {'cells_allocated': 2,
                                                    'inconsistent': False,
                                                    'litres_used': 0.0,
                                                    'outcome': 'accepted',
                                                    'schedule_litres': 0.0,
                                                    'schedule_rows': 2,
                                                    'schedule_treated_ha': 1800.0,
                                                    'silent_empty_plan': False,
                                                    'treated_ha': 1800.0,
                                                    'uncovered_risk_ha': 0.0},
                   'teams=-4': {'cells_allocated': 0,
                                'inconsistent': False,
                                'litres_used': 0.0,
                                'outcome': 'accepted',
                                'schedule_litres': 0,
                                'schedule_rows': 0,
                                'schedule_treated_ha': 0,
                                'silent_empty_plan': True,
                                'treated_ha': 0.0,
                                'uncovered_risk_ha': 1360.0},
                   'teams=NaN': {'cells_allocated': 2,
                                 'inconsistent': False,
                                 'litres_used': 1350.0,
                                 'outcome': 'accepted',
                                 'schedule_litres': 1350.0,
                                 'schedule_rows': 2,
                                 'schedule_treated_ha': 1800.0,
                                 'silent_empty_plan': False,
                                 'treated_ha': 1800.0,
                                 'uncovered_risk_ha': 0.0},
                   'treatable_ha=-1000': {'cells_allocated': 1,
                                          'inconsistent': False,
                                          'litres_used': 600.0,
                                          'outcome': 'accepted',
                                          'schedule_litres': 600.0,
                                          'schedule_rows': 1,
                                          'schedule_treated_ha': 800.0,
                                          'silent_empty_plan': False,
                                          'treated_ha': 800.0,
                                          'uncovered_risk_ha': 0.0},
                   'treatable_ha=NaN': {'cells_allocated': 1,
                                        'inconsistent': False,
                                        'litres_used': 600.0,
                                        'outcome': 'accepted',
                                        'schedule_litres': 600.0,
                                        'schedule_rows': 1,
                                        'schedule_treated_ha': 800.0,
                                        'silent_empty_plan': False,
                                        'treated_ha': 800.0,
                                        'uncovered_risk_ha': 0.0},
                   'weight=-1': {'cells_allocated': 1,
                                 'inconsistent': False,
                                 'litres_used': 750.0,
                                 'outcome': 'accepted',
                                 'schedule_litres': 750.0,
                                 'schedule_rows': 1,
                                 'schedule_treated_ha': 1000.0,
                                 'silent_empty_plan': False,
                                 'treated_ha': 1000.0,
                                 'uncovered_risk_ha': 0.0},
                   'weight=NaN': {'cells_allocated': 1,
                                  'inconsistent': False,
                                  'litres_used': 750.0,
                                  'outcome': 'accepted',
                                  'schedule_litres': 750.0,
                                  'schedule_rows': 1,
                                  'schedule_treated_ha': 1000.0,
                                  'silent_empty_plan': False,
                                  'treated_ha': 1000.0,
                                  'uncovered_risk_ha': 0.0}},
 'silent_empty_plans': ['teams=-4',
                        'pesticide_litres=-8000',
                        'horizon_days=-14',
                        'ha_per_team_day=-80',
                        'ha_per_team_day=0'],
 'silently_accepted': 21,
 'valid_control_schedule': [{'cell': [15, 43],
                             'days_to_fledging': 7.0,
                             'gate': 'TREAT_NOW',
                             'litres': 750.0,
                             'p_surge': 0.8,
                             'phase': 'equity',
                             'region': 'YE',
                             'team_days': 12.5,
                             'treatable_ha': 1000.0,
                             'treated_ha': 1000.0},
                            {'cell': [16, 45],
                             'days_to_fledging': 7.0,
                             'gate': 'TREAT_NOW',
                             'litres': 600.0,
                             'p_surge': 0.7,
                             'phase': 'greedy',
                             'region': 'ER',
                             'team_days': 10.0,
                             'treatable_ha': 800.0,
                             'treated_ha': 800.0}],
 'valid_control_summary': {'cells_allocated': 2,
                           'horizon_days': 14,
                           'litres_left': 6650.0,
                           'litres_used': 1350.0,
                           'pesticide_litres': 8000.0,
                           'revisit': [],
                           'team_days_left': 33.5,
                           'team_days_used': 22.5,
                           'teams': 4,
                           'treated_ha': 1800.0,
                           'uncovered_cells': 0,
                           'uncovered_risk_ha': 0.0}}


def main():
    current = measure()
    if LEGACY_0_2_0 is None:
        print(json.dumps(current, indent=2, ensure_ascii=False))
        return
    legacy = LEGACY_0_2_0
    bars = {
        "bar1_silently_accepted_ge1": legacy["silently_accepted"] >= 1,
        "bar2_inconsistent_ge1": len(legacy["inconsistent_cases"]) >= 1,
        "bar3_silent_empty_ge1": len(legacy["silent_empty_plans"]) >= 1,
    }
    out = {
        "data": "declared synthetic grid (21 invalid inputs, 2-cell "
                "base; see scripts/input_contract_benchmark.py)",
        "preregistered_bars": "ship fix if >=1 silently accepted OR "
                              ">=1 internally inconsistent OR >=1 "
                              "silent empty plan on 0.2.0",
        "bars_tripped_on_0_2_0": bars,
        "legacy_0_2_0": legacy,
        "current": current,
        "valid_control_identical_to_0_2_0": (
            current["valid_control_schedule"]
            == legacy["valid_control_schedule"]
            and current["valid_control_summary"]
            == legacy["valid_control_summary"]),
        "verdict": "all bars tripped on 0.2.0; named refusal shipped "
                   "in 0.3.0" if all(bars.values()) else
                   "see bars_tripped_on_0_2_0",
    }
    path = os.path.join(os.path.dirname(__file__), "..", "docs",
                        "input-contract.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(json.dumps({k: out[k] for k in
                      ("bars_tripped_on_0_2_0",
                       "valid_control_identical_to_0_2_0", "verdict")},
                     indent=2))
    print("legacy silently accepted:", legacy["silently_accepted"],
          "/ 21; current silently accepted:",
          current["silently_accepted"], "/ 21")
    print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
