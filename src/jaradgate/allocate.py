"""QAFZA — the original allocation algorithm of JaradGate.

QAFZA (قفزة, 'the fledging leap'): Queueing Allocation by
Fledging-Zone Age, by Sharif Ahmed Mohammed Musaed AL-MAHMODI.

The unsolved constraint combination it targets: a national locust
centre has a handful of control teams and a finite stock of ULV
pesticide, dozens of 1-degree cells show breeding, each cell's hopper
bands fledge on their own instar clock (after fledging the target
flies away and ground treatment loses most of its value), treating a
cell partly covers its neighbours (bands straddle cell borders and
teams sweep across them), and a region must not be abandoned because
its cells are individually smaller.  Ranking by area or by surge
probability alone ignores the fledging deadline, the litre cap, the
neighbour redundancy and the equity floor.

QAFZA is a greedy marginal uncovered-risk allocation.  Each candidate
cell is scored by expected treatable value per unit of the binding
scarce resource:

    value = p_surge * (treatable_ha + 1000) * urgency(days_to_fledging)
            * people_crop_weight * redundancy_discount
    cost  = max(litres / litres_total, team_days / team_days_total)
    score = value / cost ** 0.8

The +1000 ha surge floor prices what a surging cell becomes, not only
what is treatable today (a pure treatable/cost ratio cancels area,
because litres and team-days are both proportional to it); the 0.8
cost exponent keeps large cells from being priced out entirely.
Urgency is a treatable-window function of the instar clock: it peaks
about a week before fledging (concentrated bands, still killable from
the ground), is lower for young instars (time remains) and lowest
once fledged (the target flies; ground teams lose it).  A plain
decay-toward-fledging urgency measured worse in the backtest and is
documented as rejected.  Litres = treatable_ha * rate_l_per_ha (ULV
0.5-1.0 L/ha), team_days = treatable_ha / ha_per_team_day.  Constants
(1000 ha, 0.8, window) were selected on the historical backtest in
scripts/train.py; ablations there price each term.  Selecting
a cell multiplies the remaining value of its 8 neighbours by 0.65 and
of the next ring by 0.85 (spatial redundancy decay).  An equity floor
first reserves the best TREAT_NOW cell of each region/country (in
score order, within an equity share of the litre stock) before pure
greedy order resumes.  Whatever risk is left is reported explicitly
as uncovered expected hectares with a revisit-by date (the fledging
deadline), never silently dropped.  Ablations (no urgency / no
redundancy / no equity / no litre cap) are switchable so the backtest
in scripts/train.py can price each term.
"""
import datetime
import math

class AllocationInputError(ValueError):
    """Refusal: an allocation input is impossible (0.3.0).

    Before 0.3.0 such values were silently clamped or accepted and
    produced a plausible-looking but wrong plan — a sign typo in
    ``teams`` yielded an empty schedule read as "nothing to treat",
    a negative application rate made litres_used negative, duplicate
    cell ids collapsed schedule rows so totals disagreed with the
    summary (measured on a declared synthetic grid:
    scripts/input_contract_benchmark.py, docs/input-contract.json).
    Zero teams/litres/horizon remain legal: that is a truthful
    "no resources" plan with the uncovered risk reported.
    """


def _require_number(name, value, lo=None, hi=None, lo_exclusive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise AllocationInputError(
            f"{name} must be a number, got {value!r}")
    v = float(value)
    if not math.isfinite(v):
        raise AllocationInputError(f"{name} must be finite, got {value!r}")
    if lo is not None and (v <= lo if lo_exclusive else v < lo):
        bound = f"> {lo:g}" if lo_exclusive else f">= {lo:g}"
        raise AllocationInputError(f"{name} must be {bound}, got {value!r}")
    if hi is not None and v > hi:
        raise AllocationInputError(f"{name} must be <= {hi:g}, got {value!r}")
    return v


GATE_AR = {
    "TREAT_NOW": "كافِح الآن - فرق ومبيد قبل التجنّح",
    "PREPARE": "جهّز - فرق ومبيد جاهزة للتحرك",
    "SURVEY": "امسح - فريق استكشاف خلال أيام",
    "WATCH": "راقب - متابعة دورية",
    "SURVEY_FIRST": "امسح أولًا - لا توجد مشاهدات كافية للحكم",
}


def gate_for(p_upper):
    if p_upper >= 0.55:
        return "TREAT_NOW"
    if p_upper >= 0.35:
        return "PREPARE"
    if p_upper >= 0.18:
        return "SURVEY"
    return "WATCH"


def urgency(days_to_fledging):
    """Treatable-window urgency on the instar clock (see module doc)."""
    d = float(days_to_fledging)
    if d <= 0:
        return 0.45
    return 0.5 + 0.5 * math.exp(-((d - 7.0) ** 2) / (2 * 12.0 ** 2))


def _ring(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def qafza_allocate(cells, teams=4, pesticide_litres=8000.0,
                   horizon_days=14, rate_l_per_ha=0.75,
                   ha_per_team_day=80.0, equity=True, use_urgency=True,
                   use_redundancy=True, use_litre_cap=True,
                   equity_share=0.10, as_of=None):
    """cells: dicts with cell (lat,lon), region, p_surge (raw
    probability; ranking on the safety upper saturates and measured
    worse), optional p_gate (safety upper, for the gate),
    treatable_ha, days_to_fledging, optional weight
    (crop/people, default 1).  Returns (schedule, results, summary).
    Only TREAT_NOW/PREPARE cells are allocated teams+litres.
    Impossible inputs raise AllocationInputError (see its docstring);
    zero teams/litres/horizon are legal."""
    _require_number("teams", teams, lo=0.0)
    _require_number("pesticide_litres", pesticide_litres, lo=0.0)
    _require_number("horizon_days", horizon_days, lo=0.0)
    for _name, _v in (("teams", teams), ("horizon_days", horizon_days)):
        if float(_v) != int(float(_v)):
            raise AllocationInputError(
                f"{_name} must be a whole number, got {_v!r} "
                f"(0.5.0: fractional teams/horizon silently resized "
                f"the plan)")
    _require_number("rate_l_per_ha", rate_l_per_ha, lo=0.0,
                    lo_exclusive=True)
    _require_number("ha_per_team_day", ha_per_team_day, lo=0.0,
                    lo_exclusive=True)
    _require_number("equity_share", equity_share, lo=0.0, hi=1.0)
    jobs = []
    seen_cells = set()
    for c in cells:
        job = dict(c)
        cell = job.get("cell")
        if (not isinstance(cell, (tuple, list)) or len(cell) != 2):
            raise AllocationInputError(
                f"cell must be a (lat, lon) pair, got {cell!r}")
        _require_number("cell lat", cell[0])
        _require_number("cell lon", cell[1])
        key = (float(cell[0]), float(cell[1]))
        if key in seen_cells:
            raise AllocationInputError(
                f"duplicate cell {list(cell)!r}: merge its "
                "observations into one entry before allocating")
        seen_cells.add(key)
        if "p_surge" not in job:
            raise AllocationInputError(
                f"cell {list(cell)!r} is missing p_surge")
        _require_number("p_surge", job["p_surge"], lo=0.0, hi=1.0)
        if "p_gate" in job:
            _require_number("p_gate", job["p_gate"], lo=0.0, hi=1.0)
        _require_number("treatable_ha", job.get("treatable_ha", 0.0),
                        lo=0.0)
        _require_number("weight", job.get("weight", 1.0), lo=0.0)
        _require_number("days_to_fledging",
                        job.get("days_to_fledging", 21.0))
        if "treated_ha" in job:
            _require_number("treated_ha", job["treated_ha"], lo=0.0)
        job["gate"] = gate_for(job.get("p_gate", job["p_surge"]))
        job["treatable_ha"] = float(job.get("treatable_ha", 0.0))
        job["litres"] = job["treatable_ha"] * rate_l_per_ha
        job["team_days"] = job["treatable_ha"] / ha_per_team_day
        job["allocated"] = False
        job["score"] = 0.0
        jobs.append(job)

    team_days_total = float(teams) * float(horizon_days)
    litres_total = float(pesticide_litres)
    litres_left = litres_total
    team_days_left = team_days_total
    discount = {id(j): 1.0 for j in jobs}
    schedule = []

    def score(job):
        urg = urgency(job.get("days_to_fledging", 21.0)) if use_urgency else 1.0
        remaining = job["treatable_ha"] - job.get("treated_ha", 0.0)
        value = (float(job["p_surge"]) * (remaining + 1000.0)
                 * urg * float(job.get("weight", 1.0)) * discount[id(job)])
        cost_l = (remaining * rate_l_per_ha / litres_total
                  if use_litre_cap and litres_total > 0 else 0.0)
        cost_t = ((remaining / ha_per_team_day) / team_days_total
                  if team_days_total > 0 and ha_per_team_day > 0 else 0.0)
        cost = max(cost_l, cost_t)
        return value / cost ** 0.8 if cost > 0 else value

    def treatable_now(job, litre_budget=None):
        """Hectares of this cell the remaining caps can actually treat.
        Partial treatment is real: a centre treats part of a huge cell
        rather than skipping it, so allocation is never all-or-nothing.
        Returns 0 when the remainder is below a viable chunk."""
        cap_ha = team_days_left * ha_per_team_day
        if use_litre_cap and rate_l_per_ha > 0:
            cap_l = litres_left if litre_budget is None else min(
                litres_left, litre_budget)
            cap_ha = min(cap_ha, cap_l / rate_l_per_ha)
        remaining = job["treatable_ha"] - job.get("treated_ha", 0.0)
        treated = min(remaining, cap_ha)
        if treated < min(100.0, remaining):
            return 0.0
        return treated

    def affordable(job, litre_budget=None):
        return treatable_now(job, litre_budget) > 0

    def select(job, phase, litre_budget=None):
        nonlocal litres_left, team_days_left
        treated = treatable_now(job, litre_budget)
        job["allocated"] = True
        job["treated_ha"] = job.get("treated_ha", 0.0) + treated
        job["litres"] = job["treated_ha"] * rate_l_per_ha
        job["team_days"] = (job["treated_ha"] / ha_per_team_day
                            if ha_per_team_day else 0.0)
        job["score"] = score(job)
        job["phase"] = phase
        litres_left -= treated * rate_l_per_ha
        team_days_left -= treated / ha_per_team_day if ha_per_team_day else 0.0
        for entry in schedule:  # merge greedy top-up into the same row
            if entry["cell"] == list(job["cell"]):
                entry["treated_ha"] = round(job["treated_ha"], 1)
                entry["litres"] = round(job["litres"], 1)
                entry["team_days"] = round(job["team_days"], 2)
                entry["phase"] += "+greedy" if "greedy" in phase else ""
                break
        else:
            schedule.append({
                "cell": list(job["cell"]), "region": job.get("region", "-"),
                "gate": job["gate"], "treatable_ha": job["treatable_ha"],
                "treated_ha": round(treated, 1),
                "litres": round(job["litres"], 1),
                "team_days": round(job["team_days"], 2),
                "p_surge": job["p_surge"], "phase": phase,
                "days_to_fledging": job.get("days_to_fledging", 21.0),
            })
        if use_redundancy and phase != "greedy-topup":
            for other in jobs:
                if other is job or other["allocated"]:
                    continue
                ring = _ring(job["cell"], other["cell"])
                if ring == 1:
                    discount[id(other)] *= 0.65
                elif ring == 2:
                    discount[id(other)] *= 0.85

    candidates = [j for j in jobs if j["gate"] in ("TREAT_NOW", "PREPARE")
                  and j["treatable_ha"] >= 50.0]  # no dispatch for a garden
    if equity and candidates:
        # Best TREAT_NOW cell per region first, score order, until the
        # equity share of the litre stock is spent.
        budget = equity_share * litres_total if use_litre_cap else None
        spent = 0.0
        best_by_region = {}
        for j in candidates:
            if j["gate"] != "TREAT_NOW":
                continue
            r = j.get("region", "-")
            if r not in best_by_region or score(j) > score(best_by_region[r]):
                best_by_region[r] = j
        for j in sorted(best_by_region.values(), key=score, reverse=True):
            room = None if budget is None else budget - spent
            if room is not None and room <= 0:
                break
            if affordable(j, room):
                select(j, "equity", room)
                spent += j["litres"]  # equity-phase litres
    while True:
        pool = [j for j in candidates if affordable(j)]
        if not pool:
            break
        best = max(pool, key=score)
        select(best, "greedy-topup" if best["allocated"] else "greedy")
    for j in jobs:
        if not j["allocated"]:
            j["score"] = score(j)

    uncovered = [j for j in candidates
                 if j["treatable_ha"] - j.get("treated_ha", 0.0) >= 50.0]
    uncovered_risk_ha = sum(
        (j["treatable_ha"] - j.get("treated_ha", 0.0)) * float(j["p_surge"])
        for j in candidates)
    revisit = []
    base = None
    if as_of is not None:
        base = (as_of if isinstance(as_of, datetime.date)
                else datetime.date.fromisoformat(str(as_of)[:10]))
    for j in sorted(uncovered, key=lambda x: -x["score"]):
        entry = {"cell": list(j["cell"]), "region": j.get("region", "-"),
                 "gate": j["gate"],
                 "expected_uncovered_ha": round(
                     (j["treatable_ha"] - j.get("treated_ha", 0.0))
                     * float(j["p_surge"]), 1),
                 "days_to_fledging": j.get("days_to_fledging", 21.0)}
        if base is not None:
            entry["revisit_by"] = (base + datetime.timedelta(
                days=int(round(float(j.get("days_to_fledging", 21.0)))))
            ).isoformat()
        revisit.append(entry)
    summary = {
        "teams": teams, "horizon_days": horizon_days,
        "pesticide_litres": pesticide_litres,
        "litres_used": round(litres_total - litres_left, 1),
        "litres_left": round(litres_left, 1),
        "team_days_used": round(team_days_total - team_days_left, 2),
        "team_days_left": round(team_days_left, 2),
        "cells_allocated": len(schedule),
        "uncovered_risk_ha": round(uncovered_risk_ha, 1),
        "uncovered_cells": len(uncovered),
        "treated_ha": round(sum(j.get("treated_ha", 0.0) for j in jobs), 1),
        "revisit": revisit,
    }
    return schedule, jobs, summary
