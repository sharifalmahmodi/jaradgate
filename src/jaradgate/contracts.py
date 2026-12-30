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

Text door (0.8.0): every contract above validates an already-parsed
dict, but the three JSON text doors (assess input file, gate scenario
files, model artifact) used plain json.load — so the text could say
two things and only the last was scored. Measured live on unmodified
0.7.0 (Yemen/Red Sea FAO example control treated_ha 4480,
cells_allocated 2, max p_upper 0.8851): duplicate "teams" 4-then-1
(also via an escaped key) cut treated_ha to 1120 with exit 0,
duplicate "pesticide_litres" 6000-then-1500 cut it to 2000, a nested
duplicate observation "area_ha" changed the output; NaN/Infinity/1e999
in _-metadata scored; a 5000-digit integer, depth-10000 nesting,
invalid UTF-8 and a lone surrogate each crashed with an unnamed
traceback; a gate candidate with duplicate "no_safety" true-then-false
passed; model.json with duplicate "safety_kappa" 1.0-then-shipped
loaded (checksum sees only the parsed dict). strict_json_loads() now
decodes every text door: duplicate keys at any depth (identical
values too — the text is ambiguous), NaN/Infinity constants, float
overflow (1e999), integers over 30 digits, nesting over 100, invalid
UTF-8 and lone surrogates are refused by name before any contract or
scoring runs. Declared residuals: dict-API callers bypass the text
door by construction (the parsed-dict contracts still apply); the
digit/depth limits apply inside _-metadata too. See
docs/text-door.json.
"""
import datetime
import json
import math
import re

from .features import TYPES

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ObservationContractError(ValueError):
    """Refusal: an observation payload is impossible (0.5.0)."""


MAX_JSON_DEPTH = 100
MAX_JSON_INT_DIGITS = 30


def strict_json_loads(data, source="input"):
    """Decode JSON text at a text door, refusing ambiguity by name (0.8.0).

    `data` is bytes (decoded as strict UTF-8) or str. Raises
    ObservationContractError naming the defect; callers map it to their
    existing exit code (assess 2, gate 3, model artifact 3 via
    ModelContractError). Valid documents parse to exactly what
    json.loads produced before.
    """
    if isinstance(data, (bytes, bytearray)):
        try:
            text = bytes(data).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ObservationContractError(
                f"{source}: not valid UTF-8 ({exc}); re-save the file "
                "as UTF-8 JSON") from None
    else:
        text = data

    # Depth pre-scan (string-aware): json's own recursion limit would
    # otherwise crash unnamed on deeply nested text.
    depth = 0
    in_string = escaped = False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise ObservationContractError(
                    f"{source}: JSON nesting deeper than "
                    f"{MAX_JSON_DEPTH} levels refused (text door)")
        elif ch in "]}":
            depth -= 1

    def no_duplicates(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ObservationContractError(
                    f"{source}: duplicate key {key!r} — the file says "
                    "two things and only the last would be scored; "
                    "keep one value per key")
            obj[key] = value
        return obj

    def no_constant(name):
        raise ObservationContractError(
            f"{source}: {name} is not valid JSON and is refused at "
            "the text door (write a finite number)")

    def finite_float(token):
        value = float(token)
        if not math.isfinite(value):
            raise ObservationContractError(
                f"{source}: number {token[:32]} overflows to infinity "
                "and is refused at the text door")
        return value

    def bounded_int(token):
        if len(token.lstrip("-")) > MAX_JSON_INT_DIGITS:
            raise ObservationContractError(
                f"{source}: integer with more than "
                f"{MAX_JSON_INT_DIGITS} digits refused at the text "
                "door (oversized integer)")
        return int(token)

    try:
        parsed = json.loads(text, object_pairs_hook=no_duplicates,
                            parse_constant=no_constant,
                            parse_float=finite_float,
                            parse_int=bounded_int)
    except ObservationContractError:
        raise
    except json.JSONDecodeError as exc:
        raise ObservationContractError(
            f"{source}: not valid JSON ({exc})") from None
    except RecursionError:
        raise ObservationContractError(
            f"{source}: JSON nesting too deep (text door)") from None

    def check_strings(value):
        if isinstance(value, str):
            if any(0xD800 <= ord(c) <= 0xDFFF for c in value):
                raise ObservationContractError(
                    f"{source}: lone surrogate in a string refused at "
                    "the text door (it cannot be printed or encoded "
                    "as UTF-8)")
        elif isinstance(value, dict):
            for k, v in value.items():
                check_strings(k)
                check_strings(v)
        elif isinstance(value, list):
            for v in value:
                check_strings(v)

    check_strings(parsed)
    return parsed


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
