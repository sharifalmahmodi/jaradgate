"""Observation input contract (0.5.0).

Allocation parameters were validated in 0.3.0 and the model artifact
in 0.4.0, but the observations themselves were trusted: a type typo
("band" for "bands") silently dropped all gregarious area and printed
an empty schedule, lat=999 extrapolated the model, instar=99 read as
fledged, future or misformatted dates vanished into SURVEY_FIRST, and
string fields crashed unnamed. Measured pre-registered on field-wide
one-field corruptions of the real example payload: 0.4.0 printed a
sheet for 20/29 corruptions and crashed unnamed on 9
(scripts/observation_contract_benchmark.py,
docs/observation-contract.json).

validate_payload refuses impossible observations by field name
(ObservationContractError; CLI exit 2, no sheet). Exact-duplicate
observations are NOT refused or deduplicated: the source FAO export
contains duplicates and the model was trained on that distribution,
so silent dedupe at serve time would create train/serve skew. That
residual is declared, not claimed fixed.
"""
import datetime
import math
import re

from .features import TYPES

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ObservationContractError(ValueError):
    """Refusal: an observation payload is impossible (0.5.0)."""


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) \
        and math.isfinite(v)


def _parse_iso_date(value):
    if isinstance(value, datetime.datetime):
        return None
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str) and _DATE_RE.match(value):
        try:
            return datetime.date.fromisoformat(value)
        except ValueError:
            return None
    return None


def validate_payload(payload):
    """Return (as_of, observations) or raise ObservationContractError
    naming every offending field (first five, plus a count)."""
    problems = []

    def bad(field, msg):
        problems.append(f"{field}: {msg}")

    if not isinstance(payload, dict):
        raise ObservationContractError(
            f"payload: expected object, got {type(payload).__name__}")
    obs = payload.get("observations")
    if not isinstance(obs, list) or not obs:
        raise ObservationContractError(
            "observations: must be a non-empty list of observation objects")
    as_of = None
    if payload.get("as_of") is not None:
        as_of = _parse_iso_date(payload["as_of"])
        if as_of is None:
            bad("as_of", f"must be an ISO date YYYY-MM-DD, "
                         f"got {payload['as_of']!r}")
    dates = []
    for i, o in enumerate(obs):
        p = f"observations[{i}]"
        if not isinstance(o, dict):
            bad(p, f"expected object, got {type(o).__name__}")
            continue
        d = _parse_iso_date(o.get("date"))
        if d is None:
            bad(f"{p}.date", f"must be an ISO date YYYY-MM-DD, "
                              f"got {o.get('date')!r}")
        else:
            dates.append(d)
            if as_of is not None and d > as_of:
                bad(f"{p}.date", f"{d.isoformat()} is after as_of "
                                  f"{as_of.isoformat()} (future observation "
                                  f"must never silently vanish)")
        for field, lo, hi in (("lat", -90.0, 90.0), ("lon", -180.0, 180.0)):
            v = o.get(field)
            if not _is_number(v) or not lo <= float(v) <= hi:
                bad(f"{p}.{field}", f"must be a number in [{lo:g}, {hi:g}], "
                                    f"got {v!r}")
        if o.get("type") not in TYPES:
            bad(f"{p}.type", f"must be one of {list(TYPES)}, "
                             f"got {o.get('type')!r}")
        v = o.get("area_ha")
        if not _is_number(v) or float(v) < 0:
            bad(f"{p}.area_ha", f"must be a finite number >= 0 "
                                f"(missing area must never read as 0 ha), "
                                f"got {v!r}")
        instar = o.get("instar")
        if instar is not None and (isinstance(instar, bool)
                                   or not isinstance(instar, int)
                                   or not 1 <= instar <= 7):
            bad(f"{p}.instar", f"must be an integer 1-6 or 7 (fledged), "
                               f"got {instar!r}")
        if "breeding" in o and not isinstance(o["breeding"], bool):
            bad(f"{p}.breeding", f"must be true/false, got {o['breeding']!r}")
        if "weight" in o and (not _is_number(o["weight"])
                              or float(o["weight"]) < 0):
            bad(f"{p}.weight", f"must be a finite number >= 0, "
                               f"got {o['weight']!r}")
        for field in ("country", "location"):
            if field in o and o[field] is not None \
                    and not isinstance(o[field], str):
                bad(f"{p}.{field}", f"must be a string, got {o[field]!r}")
    if problems:
        shown = "; ".join(problems[:5])
        extra = (f"; and {len(problems) - 5} more"
                 if len(problems) > 5 else "")
        raise ObservationContractError(
            f"invalid observation payload: {shown}{extra}")
    if as_of is None:
        as_of = max(dates)
    return as_of, obs
