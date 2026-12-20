"""Train JaradGate from scratch (numpy only) and write the auditable model.

Data: FAO desert-locust observations 2020 (CC BY 4.0), four CSVs
(swarms/bands/hoppers/adults) fetched by scripts/fetch_data.py.
Presence-only: a cell with no reports is unobserved, not locust-free,
and every metric below is conditional on reporting.

Task: at weekly snapshots (2020-01-15, +11 weeks), for each 1-degree
cell judged from its prior 42 days of observations, predict whether
>=500 ha of gregarious area (bands+hoppers+swarms) is reported in the
same cell in the next 42 days.  Validation: grouped-by-cell 5-fold
(every snapshot of a cell in one fold), temporal holdout
(train <2020-03-01), logistic-from-scratch and static-KDE baselines,
calibration, feature-group ablations, stage-clock before/after,
safety-kappa calibration, and a QAFZA policy backtest on the same
snapshots.  Writes src/jaradgate/data/model.json + docs/evaluation.json.

Usage: python3 scripts/train.py --data-dir /path/to/csvs
"""
import argparse
import collections
import csv
import datetime
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from jaradgate import features as F  # noqa: E402
from jaradgate.allocate import gate_for, qafza_allocate  # noqa: E402

RNG = np.random.default_rng(20261220)
FILES = {"swarms": "swarms_2020.csv", "bands": "bands_2020.csv",
         "hoppers": "hoppers_2020.csv", "adults": "adults_2020.csv"}
SNAPSHOTS = [datetime.date(2020, 1, 15) + datetime.timedelta(weeks=i)
             for i in range(12)]


def load_obs(data_dir):
    obs = []
    for typ, fname in FILES.items():
        with open(os.path.join(data_dir, fname), encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                try:
                    lat, lon = float(r["Lat"]), float(r["Lon"])
                    area = float(r["Impacted Area (ha)"] or 0)
                    date = datetime.date.fromisoformat(
                        r["Observation Date"][:10].replace("/", "-"))
                except (ValueError, KeyError):
                    continue
                instar = None
                for prefix in ("GHPMAT", "SHPMAT"):
                    for i in range(1, 7):
                        if r.get(f"{prefix}INS{i}") in ("1", "3"):
                            instar = max(instar or 0, i)
                    if r.get(f"{prefix}FLED") in ("1", "3"):
                        instar = 7
                obs.append({"date": date, "lat": lat, "lon": lon,
                            "type": typ, "area_ha": area,
                            "instar": instar,
                            "breeding": r.get("BREEDING") == "1",
                            "country": r.get("Country ISO2 Code") or "-",
                            "location": r.get("Location Name") or ""})
    return obs


def build_snapshots(obs):
    by_cell = collections.defaultdict(list)
    for o in obs:
        by_cell[F.cell_key(o["lat"], o["lon"])].append(o)
    rows, refused = [], 0
    for snap in SNAPSHOTS:
        for cell in sorted(by_cell):
            cell_obs = by_cell[cell]
            neighbours = [o for dc in (-1, 0, 1) for dl in (-1, 0, 1)
                          if (dc, dl) != (0, 0)
                          for o in by_cell.get((cell[0] + dc, cell[1] + dl), [])]
            try:
                feats, extras = F.derive(cell_obs, neighbours, snap,
                                         cell[0] + 0.5, cell[1] + 0.5)
            except ValueError:
                refused += 1
                continue
            future = sum(o["area_ha"] for o in cell_obs
                         if o["type"] in F.GREGARIOUS
                         and 0 < (o["date"] - snap).days <= 42)
            countries = [o["country"] for o in cell_obs
                         if 0 <= (snap - o["date"]).days <= 42]
            rows.append({
                "snapshot": snap, "cell": cell, "feats": feats,
                "extras": extras, "future_greg_ha": future,
                "label": int(future >= 500),
                "region": collections.Counter(countries).most_common(1)[0][0],
            })
    return rows, refused


# ---------- metrics / models from scratch (numpy only) ----------
def auc(y, s):
    order = np.argsort(s)
    ranks = np.empty(len(s), float)
    ranks[order] = np.arange(1, len(s) + 1)
    sv, r = s[order], ranks[order]
    i = 0
    while i < len(sv):
        j = i
        while j + 1 < len(sv) and sv[j + 1] == sv[i]:
            j += 1
        if j > i:
            r[i:j + 1] = r[i:j + 1].mean()
        i = j + 1
    ranks[order] = r
    pos, neg = y == 1, y == 0
    return float((ranks[pos].sum() - pos.sum() * (pos.sum() + 1) / 2)
                 / (pos.sum() * neg.sum()))


def ap(y, s):
    order = np.argsort(-s)
    yy = y[order]
    tp = np.cumsum(yy)
    return float(((tp / np.arange(1, len(yy) + 1)) * yy).sum() / yy.sum())


def metrics(y, p):
    return {"auc": auc(y, p), "ap": ap(y, p),
            "brier": float(np.mean((p - y) ** 2))}


def train_stumps(X, y, n_trees=350, lr=0.06, bins=32, lam=1.0):
    edges = [np.unique(np.quantile(X[:, j], np.linspace(0, 1, bins + 1)[1:-1]))
              for j in range(X.shape[1])]
    Xb = np.column_stack([np.searchsorted(edges[j], X[:, j])
                          for j in range(X.shape[1])]).astype(np.int32)
    init = float(np.log(y.mean() / (1 - y.mean())))
    score = np.full(len(y), init)
    stumps = []
    for _ in range(n_trees):
        p = 1 / (1 + np.exp(-score))
        g, h = p - y, np.maximum(p * (1 - p), 1e-6)
        best = None
        for j in range(X.shape[1]):
            nb = len(edges[j]) + 1
            gs = np.bincount(Xb[:, j], weights=g, minlength=nb)
            hs = np.bincount(Xb[:, j], weights=h, minlength=nb)
            gl, hl = np.cumsum(gs)[:-1], np.cumsum(hs)[:-1]
            gr, hr = gs.sum() - gl, hs.sum() - hl
            gain = gl ** 2 / (hl + lam) + gr ** 2 / (hr + lam) \
                - gs.sum() ** 2 / (hs.sum() + lam)
            b = int(np.argmax(gain))
            if best is None or gain[b] > best[0]:
                best = (float(gain[b]), j, b, float(-gl[b] / (hl[b] + lam)),
                        float(-gr[b] / (hr[b] + lam)))
        _, j, b, left, right = best
        thr = float(edges[j][b]) if b < len(edges[j]) else float(X[:, j].max())
        stumps.append({"f": int(j), "thr": thr, "left": left, "right": right})
        score += lr * np.where(Xb[:, j] <= b, left, right)
    return {"init": init, "lr": lr, "stumps": stumps}


def predict_stumps(model, X):
    score = np.full(len(X), model["init"], float)
    for s in model["stumps"]:
        score += model["lr"] * np.where(X[:, s["f"]] <= s["thr"],
                                        s["left"], s["right"])
    return score


def train_logistic(X, y, iters=1500, lr=0.5, l2=1e-4):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    w = np.zeros(X.shape[1])
    b = float(np.log(y.mean() / (1 - y.mean())))
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(Z @ w + b)))
        w -= lr * (Z.T @ (p - y) / len(y) + l2 * w)
        b -= lr * float((p - y).mean())
    return w, b, mu, sd


def platt_fit(score, y):
    a, b = 1.0, 0.0
    for _ in range(300):
        p = 1 / (1 + np.exp(-(a * score + b)))
        a -= 0.5 * float(((p - y) * score).mean())
        b -= 0.5 * float((p - y).mean())
    return a, b


def sigmoid(z):
    return 1 / (1 + np.exp(-np.clip(z, -35, 35)))


# ---------- stage-clock before/after ----------
def clock_variant(obs_win, snap, tau, type_w, instar_scale):
    total = 0.0
    for o in obs_win:
        age = (snap - o["date"]).days
        if not (0 <= age <= 42):
            continue
        w = F.TYPE_WEIGHT[o["type"]] if type_w else 1.0
        if o["instar"] is not None and instar_scale:
            base = (F.FLEDGED_WEIGHT if o["instar"] >= 7
                    else F.INSTAR_WEIGHT.get(o["instar"], 1.0))
            w *= 1.0 + instar_scale * (base - 1.0)
        total += o["area_ha"] * w * math.exp(-age / tau)
    return total


def capture_at_k(rows, scores, k=20):
    """Share of realised future gregarious area in the top-k cells,
    per snapshot, area-weighted across snapshots."""
    num = den = 0.0
    for snap in SNAPSHOTS:
        idx = [i for i, r in enumerate(rows) if r["snapshot"] == snap]
        if not idx:
            continue
        top = sorted(idx, key=lambda i: -scores[i])[:k]
        num += sum(rows[i]["future_greg_ha"] for i in top)
        den += sum(rows[i]["future_greg_ha"] for i in idx)
    return num / den if den else 0.0


# ---------- QAFZA policy backtest ----------
def policy_backtest(rows, p_raw, p_upper):
    caps = {"teams": 8, "pesticide_litres": 30000.0, "horizon_days": 14}
    strategies = ["qafza", "qafza_no_urgency", "qafza_no_redundancy",
                  "qafza_no_equity", "qafza_no_litre_cap", "largest_area",
                  "prob_only", "static_density", "random"]
    totals = {s: [0.0, 0.0, 0, 0.0, 0] for s in strategies}
    # captured ha, future ha, cells chosen, region-coverage sum, snapshots
    rng = np.random.default_rng(7)
    for snap in SNAPSHOTS:
        idx = [i for i, r in enumerate(rows) if r["snapshot"] == snap]
        future_total = sum(rows[i]["future_greg_ha"] for i in idx)
        if future_total <= 0:
            continue
        cells = [{"cell": rows[i]["cell"], "region": rows[i]["region"],
                  "p_surge": float(p_raw[i]), "p_gate": float(p_upper[i]),
                  "treatable_ha": rows[i]["extras"]["treatable_ha"],
                  "days_to_fledging": rows[i]["extras"]["days_to_fledging"],
                  "weight": 1.0, "_i": i} for i in idx]
        hot_regions = {rows[i]["region"] for i in idx
                       if rows[i]["future_greg_ha"] >= 500}

        def record(name, chosen_idx):
            t = totals[name]
            t[0] += sum(rows[i]["future_greg_ha"] for i in chosen_idx)
            t[1] += future_total
            t[2] += len(chosen_idx)
            covered = {rows[i]["region"] for i in chosen_idx} & hot_regions
            t[3] += len(covered) / len(hot_regions) if hot_regions else 0.0
            t[4] += 1

        variants = {"qafza": {}, "qafza_no_urgency": {"use_urgency": False},
                    "qafza_no_redundancy": {"use_redundancy": False},
                    "qafza_no_equity": {"equity": False},
                    "qafza_no_litre_cap": {"use_litre_cap": False}}
        for name, kw in variants.items():
            _, jobs, _ = qafza_allocate([dict(c) for c in cells],
                                        as_of=snap, **caps, **kw)
            record(name, [j["_i"] for j in jobs if j["allocated"]])

        def greedy(rank_key):
            litres = caps["pesticide_litres"]
            team_days = caps["teams"] * caps["horizon_days"]
            chosen = []
            for c in sorted(cells, key=rank_key, reverse=True):
                treated = min(c["treatable_ha"], litres / 0.75,
                              team_days * 80.0)
                if treated >= min(100.0, c["treatable_ha"]) \
                        and c["treatable_ha"] > 0:
                    chosen.append(c["_i"])
                    litres -= treated * 0.75
                    team_days -= treated / 80.0
            return chosen

        record("largest_area",
               greedy(lambda c: rows[c["_i"]]["extras"]["greg_area_42"]))
        record("prob_only", greedy(lambda c: c["p_surge"]))
        record("static_density",
               greedy(lambda c: rows[c["_i"]]["extras"]["static_kde"]))
        rand_caps = []
        for _ in range(50):
            order = list(cells)
            rng.shuffle(order)
            litres, team_days, chosen = caps["pesticide_litres"], \
                caps["teams"] * caps["horizon_days"], []
            for c in order:
                treated = min(c["treatable_ha"], litres / 0.75,
                              team_days * 80.0)
                if c["treatable_ha"] > 0 and treated >= min(
                        100.0, c["treatable_ha"]):
                    chosen.append(c["_i"])
                    litres -= treated * 0.75
                    team_days -= treated / 80.0
            rand_caps.append(sum(rows[i]["future_greg_ha"] for i in chosen)
                             / future_total)
        t = totals["random"]
        t[0] += float(np.mean(rand_caps)) * future_total
        t[1] += future_total
        t[4] += 1
    out = {"caps": caps}
    for s in strategies:
        cap, fut, n, cov, snaps = totals[s]
        out[s] = {"captured_share": cap / fut if fut else 0.0,
                  "mean_cells_chosen": (n / snaps) if snaps and s != "random"
                  else None,
                  "hot_region_coverage": (cov / snaps) if snaps
                  and s != "random" else None}
    return out


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument("--data-dir", required=True)
    args = ap_.parse_args()
    obs = load_obs(args.data_dir)
    rows, refused = build_snapshots(obs)
    X = np.array([[r["feats"][name] for name in F.FEATURES] for r in rows])
    y = np.array([r["label"] for r in rows], float)
    cells = sorted({r["cell"] for r in rows})
    fold_of = {c: i % 5 for i, c in enumerate(
        [cells[i] for i in RNG.permutation(len(cells))])}
    folds = np.array([fold_of[r["cell"]] for r in rows])
    print(f"obs {len(obs)} rows {len(rows)} cells {len(cells)} "
          f"prevalence {y.mean():.3f} refused cell-snapshots {refused}")

    # grouped OOF: GB, logistic, static-KDE (Platt on train folds)
    oof = {k: np.zeros(len(y)) for k in ("gb", "logistic", "static")}
    oof_raw = np.zeros(len(y))
    static_raw = np.array([r["feats"]["log_static_kde"] for r in rows])
    for f in range(5):
        tr, te = folds != f, folds == f
        m = train_stumps(X[tr], y[tr])
        oof_raw[te] = predict_stumps(m, X[te])
        w, bb, mu, sd = train_logistic(X[tr], y[tr])
        oof["logistic"][te] = sigmoid(((X[te] - mu) / sd) @ w + bb)
        a, b = platt_fit(static_raw[tr], y[tr])
        oof["static"][te] = sigmoid(a * static_raw[te] + b)
    # Platt fit on pooled out-of-fold raw scores (the shipped params);
    # AUC/AP are unaffected, calibration/Brier are mildly optimistic.
    platt_a, platt_b = platt_fit(oof_raw, y)
    oof["gb"] = sigmoid(platt_a * oof_raw + platt_b)
    grouped = {"gb_stumps": metrics(y, oof["gb"]),
               "logistic": metrics(y, oof["logistic"]),
               "static_kde": metrics(y, oof["static"]),
               "climatology": metrics(y, np.full(len(y), y.mean()))}

    # temporal holdout
    tr = np.array([r["snapshot"] < datetime.date(2020, 3, 1) for r in rows])
    m = train_stumps(X[tr], y[tr])
    a, b = platt_fit(predict_stumps(m, X[tr]), y[tr])
    temporal = {"train_lt_2020-03-01": metrics(
        y[~tr], sigmoid(a * predict_stumps(m, X[~tr]) + b)),
        "n_train": int(tr.sum()), "n_test": int((~tr).sum()),
        "test_prevalence": float(y[~tr].mean())}

    # feature-group ablations (grouped OOF AUC)
    groups = {"clock_instar": ["log_clock", "instar_max", "instar_mean",
                               "fledging_share"],
              "neighbour": ["log_neighbour_greg_42", "n_neighbour_obs_42"],
              "type_split": ["log_area_bands_42", "log_area_hoppers_42",
                             "log_area_adults_42", "log_area_swarms_42"],
              "recency_trend": ["recency_days", "recency_greg_days",
                                "trend_log", "n_obs_14"],
              "geo_season": ["lat_c", "lon_c", "sin_doy", "cos_doy"]}
    ablations = {}
    for gname, drop in groups.items():
        keep = [j for j, n in enumerate(F.FEATURES) if n not in drop]
        p = np.zeros(len(y))
        for f in range(5):
            trf, tef = folds != f, folds == f
            mm = train_stumps(X[trf][:, keep], y[trf])
            aa, bb = platt_fit(predict_stumps(mm, X[trf][:, keep]), y[trf])
            p[tef] = sigmoid(aa * predict_stumps(mm, X[tef][:, keep]) + bb)
        ablations[gname] = metrics(y, p)

    # calibration bins on OOF
    cal = []
    for lo in np.arange(0, 1, 0.1):
        sel = (oof["gb"] >= lo) & (oof["gb"] < lo + 0.1)
        if sel.sum():
            cal.append({"bin_lo": float(lo), "n": int(sel.sum()),
                        "pred": float(oof["gb"][sel].mean()),
                        "realised": float(y[sel].mean())})

    # safety kappa: cleared = upper < 0.18 (below SURVEY); declared
    # tolerance 10% realised surge among cleared (prevalence ~47% on
    # judged cells, presence-only data — a 2%-style tolerance would
    # clear almost nothing and is not claimed)
    kappa, kappa_info = None, None
    for k in np.arange(1.0, 8.01, 0.05):
        odds = k * oof["gb"] / (1 - oof["gb"])
        upper = odds / (1 + odds)
        cleared = upper < 0.18
        if cleared.sum() >= 30 and y[cleared].mean() <= 0.10:
            kappa = float(k)
            kappa_info = {"cleared_share": float(cleared.mean()),
                          "cleared_realised": float(y[cleared].mean()),
                          "n_cleared": int(cleared.sum())}
            break
    if kappa is None:  # report honestly: tightest achievable
        kappa = 8.0
        odds = kappa * oof["gb"] / (1 - oof["gb"])
        cleared = odds / (1 + odds) < 0.18
        kappa_info = {"cleared_share": float(cleared.mean()),
                      "cleared_realised": float(y[cleared].mean())
                      if cleared.sum() else None,
                      "n_cleared": int(cleared.sum()),
                      "tolerance_met": False}
    else:
        kappa_info["tolerance_met"] = True
    odds = kappa * oof["gb"] / (1 - oof["gb"])
    p_upper = odds / (1 + odds)
    gates = collections.Counter(gate_for(float(p)) for p in p_upper)
    gate_realised = {g: (float(y[[i for i in range(len(y))
                                  if gate_for(float(p_upper[i])) == g]].mean())
                         if gates[g] else None) for g in gates}

    # stage-clock before/after + disclosed grid
    by_cell = collections.defaultdict(list)
    for o in obs:
        by_cell[F.cell_key(o["lat"], o["lon"])].append(o)
    grid = []
    for tau in (14, 21, 28, 42):
        for type_w in (False, True):
            for scale in (0.0, 0.5, 1.0, 1.5):
                scores = np.array([
                    clock_variant(by_cell[r["cell"]], r["snapshot"], tau,
                                  type_w, scale) for r in rows])
                grid.append({"tau": tau, "type_weights": type_w,
                             "instar_scale": scale, "auc": auc(y, scores),
                             "capture20": capture_at_k(rows, scores)})
    clock_scores = np.array([r["extras"]["clock_score"] for r in rows])
    static_scores = np.array([r["extras"]["static_kde"] for r in rows])
    clock_eval = {
        "static_tau21": {"auc": auc(y, static_scores),
                         "capture20": capture_at_k(rows, static_scores)},
        "stage_clock_shipped": {"auc": auc(y, clock_scores),
                                "capture20": capture_at_k(rows, clock_scores)},
        "grid": grid,
        "shipped_constants": {"tau": F.CLOCK_TAU,
                              "type_weight": F.TYPE_WEIGHT,
                              "instar_weight": F.INSTAR_WEIGHT},
    }

    backtest = policy_backtest(rows, oof["gb"], p_upper)

    # final model on all rows; Platt from OOF scores (honest calibration)
    final = train_stumps(X, y)
    pa, pb = platt_a, platt_b
    model_out = {**final, "platt": {"a": pa, "b": pb},
                 "safety_kappa": kappa, "features": F.FEATURES,
                 "label": ">=500ha gregarious area same 1-degree cell "
                          "within 42 days",
                 "trained_on": "FAO desert-locust observations 2020 "
                               "(CC BY 4.0), weekly snapshots"}
    root = os.path.join(os.path.dirname(__file__), "..")
    with open(os.path.join(root, "src/jaradgate/data/model.json"), "w") as fh:
        json.dump(model_out, fh)
    ev = {"n_obs": len(obs), "n_rows": len(rows), "n_cells": len(cells),
          "n_snapshots": len(SNAPSHOTS), "prevalence": float(y.mean()),
          "refused_cell_snapshots": refused,
          "grouped_oof": grouped, "temporal_holdout": temporal,
          "feature_ablations": ablations, "calibration": cal,
          "safety_kappa": kappa, "kappa_info": kappa_info,
          "gate_counts_oof": dict(gates), "gate_realised_oof": gate_realised,
          "stage_clock": clock_eval, "policy_backtest": backtest}
    with open(os.path.join(root, "docs/evaluation.json"), "w") as fh:
        json.dump(ev, fh, indent=1)
    print(json.dumps({k: ev[k] for k in
                      ("grouped_oof", "temporal_holdout", "safety_kappa",
                       "kappa_info", "gate_counts_oof",
                       "gate_realised_oof")}, indent=1))
    print("clock", clock_eval["static_tau21"], clock_eval["stage_clock_shipped"])
    print("best grid", max(grid, key=lambda g: g["capture20"]))
    print("backtest", json.dumps(backtest, indent=1))
    print("ablations", {k: round(v["auc"], 3) for k, v in ablations.items()})


if __name__ == "__main__":
    main()
