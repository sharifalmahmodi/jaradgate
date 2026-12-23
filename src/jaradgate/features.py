"""Cell features and the phenology stage-clock kernel-density score.

Observations are aggregated into 1-degree cells.  For a cell judged at
``as_of`` every feature uses only observations dated in the 42 days up
to and including ``as_of`` (the same window scripts/train.py builds
training snapshots from, so train and serve cannot drift apart).

Adapted known algorithm — stage-clock KDE.  The ready-made form is a
recency-decayed area kernel-density score, ``sum(area * exp(-age/tau))``
over all observations alike.  Desert locusts are not alike: a fifth-
instar hopper band fledges (becomes a flying swarm) in about a week,
a first-instar band in about five weeks, and a swarm that is already
flying may simply leave.  The adaptation weights each observation by
type and by proximity to fledging on an instar clock
(``days_to_fledging`` below), so the score estimates *imminent
gregarious area*, not just recent area.  Before/after is measured on
identical snapshots in scripts/train.py (AUC and capture@20 of future
gregarious area); constants were selected on a small disclosed grid.
"""
import datetime
import math

TYPES = ("bands", "hoppers", "adults", "swarms")
GREGARIOUS = ("bands", "hoppers", "swarms")

# Stage-clock constants (grid-selected on the 2020 snapshots, disclosed
# in docs/algorithms.md; the static baseline is tau=21, all weights 1).
CLOCK_TAU = 14.0
TYPE_WEIGHT = {"bands": 1.0, "hoppers": 0.7, "swarms": 0.85, "adults": 0.35}
# Instar -> weight multiplier: late instars are days from fledging.
INSTAR_WEIGHT = {1: 0.725, 2: 0.8, 3: 0.9, 4: 1.025, 5: 1.175, 6: 1.175}
FLEDGED_WEIGHT = 1.1
STATIC_TAU = 21.0

FEATURES = [
    "log_area_bands_42", "log_area_hoppers_42", "log_area_adults_42",
    "log_area_swarms_42", "log_area_greg_42", "log_area_greg_14",
    "n_obs_42", "n_obs_14", "trend_log", "recency_days",
    "recency_greg_days", "instar_max", "instar_mean", "fledging_share",
    "breeding_share", "lat_c", "lon_c", "sin_doy", "cos_doy",
    "log_max_area_42", "log_clock", "log_static_kde",
    "log_neighbour_greg_42", "n_neighbour_obs_42",
]


def cell_key(lat, lon):
    """1-degree cell containing a point, as (lat_floor, lon_floor)."""
    return (math.floor(float(lat)), math.floor(float(lon)))


def parse_date(value):
    if isinstance(value, datetime.date):
        return value
    return datetime.date.fromisoformat(str(value)[:10])


def days_to_fledging(instar):
    """Instar clock: ~6 days per instar; instar 5 fledges in ~6 days.

    Returns None when the instar is unknown.  Fledged is 0.
    """
    if instar is None:
        return None
    if instar >= 7:            # sentinel used for 'fledged'
        return 0.0
    return max(0.0, (6 - int(instar)) * 6.0)


def _obs_weight(obs, clock=True):
    if not clock:
        return 1.0
    w = TYPE_WEIGHT.get(obs["type"], 0.5)
    instar = obs.get("instar")
    if instar is not None:
        w *= FLEDGED_WEIGHT if instar >= 7 else INSTAR_WEIGHT.get(int(instar), 1.0)
    return w


def kde_score(obs, as_of, clock=True):
    """Recency-decayed area score; clock=True is the adapted form."""
    tau = CLOCK_TAU if clock else STATIC_TAU
    total = 0.0
    for o in obs:
        age = (as_of - parse_date(o["date"])).days
        if 0 <= age <= 42:
            total += (float(o.get("area_ha") or 0.0)
                      * _obs_weight(o, clock) * math.exp(-age / tau))
    return total


def derive(obs, neighbour_obs, as_of, lat_c, lon_c):
    """Features + extras for one cell.

    ``obs`` are the cell's observations (any dates; the 42-day window
    is applied here), ``neighbour_obs`` those of the 8 surrounding
    cells.  Raises ValueError when the cell cannot be judged: fewer
    than 3 observations in 42 days, or the newest is over 21 days old.
    Presence-only data can never prove a cell is locust-free, so the
    gate refuses (SURVEY_FIRST) instead of guessing.
    """
    as_of = parse_date(as_of)
    win = [o for o in obs if 0 <= (as_of - parse_date(o["date"])).days <= 42]
    if len(win) < 3:
        raise ValueError(
            f"only {len(win)} observation(s) in 42 days (need >=3)")
    newest_age = min((as_of - parse_date(o["date"])).days for o in win)
    if newest_age > 21:
        raise ValueError(
            f"newest observation is {newest_age} days old (stale, >21)")

    def area(types, days):
        return sum(float(o.get("area_ha") or 0.0) for o in win
                   if o["type"] in types
                   and (as_of - parse_date(o["date"])).days <= days)

    def count(days):
        return sum(1 for o in win
                   if (as_of - parse_date(o["date"])).days <= days)

    greg42 = area(GREGARIOUS, 42)
    greg14 = area(GREGARIOUS, 14)
    greg_prior = max(greg42 - greg14, 0.0)
    trend = math.log1p(greg14) - math.log1p(greg_prior / 2.0)

    greg_ages = [(as_of - parse_date(o["date"])).days for o in win
                 if o["type"] in GREGARIOUS]
    instars = [int(o["instar"]) for o in win
               if o.get("instar") is not None and int(o["instar"]) <= 6]
    fledged = sum(1 for o in win
                  if o.get("instar") is not None and int(o["instar"]) >= 7)
    breeding = sum(1 for o in win if o.get("breeding"))
    clock = kde_score(win, as_of, clock=True)
    static = kde_score(win, as_of, clock=False)
    neigh = [o for o in neighbour_obs
             if 0 <= (as_of - parse_date(o["date"])).days <= 42]
    neigh_greg = sum(float(o.get("area_ha") or 0.0) for o in neigh
                     if o["type"] in GREGARIOUS)
    doy = as_of.timetuple().tm_yday
    ang = 2 * math.pi * doy / 365.25

    feats = {
        "log_area_bands_42": math.log1p(area(("bands",), 42)),
        "log_area_hoppers_42": math.log1p(area(("hoppers",), 42)),
        "log_area_adults_42": math.log1p(area(("adults",), 42)),
        "log_area_swarms_42": math.log1p(area(("swarms",), 42)),
        "log_area_greg_42": math.log1p(greg42),
        "log_area_greg_14": math.log1p(greg14),
        "n_obs_42": float(len(win)),
        "n_obs_14": float(count(14)),
        "trend_log": trend,
        "recency_days": float(newest_age),
        "recency_greg_days": float(min(greg_ages)) if greg_ages else 42.0,
        "instar_max": float(max(instars)) if instars else 0.0,
        "instar_mean": (sum(instars) / len(instars)) if instars else 0.0,
        "fledging_share": fledged / len(win),
        "breeding_share": breeding / len(win),
        "lat_c": float(lat_c), "lon_c": float(lon_c),
        "sin_doy": math.sin(ang), "cos_doy": math.cos(ang),
        "log_max_area_42": math.log1p(max(
            (float(o.get("area_ha") or 0.0) for o in win), default=0.0)),
        "log_clock": math.log1p(clock),
        "log_static_kde": math.log1p(static),
        "log_neighbour_greg_42": math.log1p(neigh_greg),
        "n_neighbour_obs_42": float(len(neigh)),
    }
    # Fledging deadline from the most advanced recent hopper/band,
    # aged by each observation's own age: an instar-5 band seen 14
    # days ago has already fledged on this clock (0.2.0 fix; the
    # un-aged form overestimated the deadline in 41.7% of judged
    # 2020 cells by >=3 days — docs/fledging-clock.json).
    recent = [(int(o["instar"]), (as_of - parse_date(o["date"])).days)
              for o in win if o.get("instar") is not None
              and (as_of - parse_date(o["date"])).days <= 14]
    if recent:
        dtf = min(max(0.0, days_to_fledging(i) - age) for i, age in recent)
    elif any(o["type"] == "swarms" for o in win):
        dtf = 0.0
    else:
        dtf = 21.0
    extras = {
        "n_obs_42": len(win), "newest_age_days": newest_age,
        "greg_area_42": greg42, "greg_area_14": greg14,
        "treatable_ha": greg14 if greg14 > 0 else 0.5 * greg42,
        "clock_score": clock, "static_kde": static,
        "days_to_fledging": dtf,
        "instar_max": max(instars) if instars else None,
    }
    return feats, extras
