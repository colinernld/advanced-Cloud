"""The nightly planner job: tomorrow's couriers per store and per hour, then shifts.

Steps (each one can stop the plan; then the fallback goes out, flagged):
  1. ingest      orders per day, store and hour (here: replayed from the course simulation, cached in /data)
  2. test input  every store present, and today's orders at least 70% of the same day last week
  3. forecast    seasonal naive and a model (gradient-boosted trees, Poisson loss, on lags, weekday, hour,
                 store); the gate picks the model only if it beats the naive on the last two weeks, for every
                 store, at lunch and in the evening (rolling: each week forecast from the weeks before it)
  4. test output no store above 2x the same day last week (a forecast 3 times the usual is held)
  5. couriers    Little's law: busy = orders per hour x hours per delivery (out and back); on duty = busy /
                 target utilisation (0.6, chosen on the backtest), at least 2 per store
  6. shifts      a set-covering integer program (shifts of 3 to 6 hours)
  7. check       tomorrow replayed in the simulation: today's flat schedule against the plan
  8. publish     /data/plans/plan-day<N>.json and /data/latest.json, with the model version and the source

Fallback: the schedule built from last week's orders for the same day (seasonal naive, no model), flagged.
"""
import json
import math
import os
import time
import traceback
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

from shifts import plan_shifts
from simworld import HOURS, MAX_ON_DUTY, STORES, World, ample, flat

WORLD = Path(os.environ.get("WORLD_DIR", "/world"))
DATA = Path(os.environ.get("DATA_DIR", "/data"))
HISTORY_DAYS = int(os.environ.get("HISTORY_DAYS", 42))   # six weeks of orders
SEED = int(os.environ.get("SIM_SEED", 7))
UTIL = float(os.environ.get("TARGET_UTIL", 0.6))         # the margin knob (backtest: 0.6)
MIN_ON_DUTY = 2
EVAL_SEEDS = (101, 102, 103)
MODEL_VERSION = "hgb-poisson-v1"
LUNCH, EVENING = (12, 13), (18, 19, 20, 21)
DRILLS = ("job_fails", "half_orders", "forecast_x3")


class Stop(Exception):
    """A data test stopped the plan."""


# ---------- 1. ingest ----------
def ingest():
    name = f"history-seed{SEED}-days{HISTORY_DAYS}.json"
    # The warehouse snapshot: in the volume if a previous run made it, else the one shipped with the code
    # (made by this same function), else replay the simulation (about a minute).
    for cache in (DATA / name, Path(__file__).parent / name):
        if cache.exists():
            h = json.loads(cache.read_text())
            return {tuple(k): n for *k, n in h["orders"]}, h["cycle_h"]
    cache = DATA / name
    w = World(WORLD, SEED).run(HISTORY_DAYS + 1, ample)
    orders = defaultdict(int)
    for d, st, hr in w.placed:
        if d < HISTORY_DAYS:
            orders[(d, st, hr)] += 1
    cyc = defaultdict(list)
    for r in w.delivered:
        if r["day"] < HISTORY_DAYS:
            cyc[r["store"]].append(r["cycle"])
    cycle_h = {st: sum(v) / len(v) / 60 for st, v in cyc.items()}
    DATA.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"orders": [[*k, n] for k, n in sorted(orders.items())], "cycle_h": cycle_h}))
    return dict(orders), cycle_h


def day_total(A, d, st):
    return sum(A.get((d, st, h), 0) for h in HOURS)


# ---------- 2. and 4. data tests ----------
def test_input(A, today):
    results = []
    for st in STORES:
        now, before = day_total(A, today, st), day_total(A, today - 7, st)
        ok = now > 0 and before > 0 and now >= 0.7 * before
        results.append({"test": f"orders of {st} today vs same day last week", "value": f"{now} vs {before}",
                        "rule": ">= 70%", "ok": ok})
    return results


def test_output(F, A, target):
    results = []
    for st in STORES:
        f, before = sum(F[(target, st, h)] for h in HOURS), day_total(A, target - 7, st)
        ok = f <= 2 * before
        results.append({"test": f"forecast of {st} vs same day last week", "value": f"{f:.0f} vs {before}",
                        "rule": "<= 2x", "ok": ok})
    return results


# ---------- 3. forecast ----------
def features(A, st, h, t, week_start):
    prev = [A.get((d, st, h), 0) for d in range(1, week_start)]
    return [STORES.index(st), h, t % 7, A.get((t - 7, st, h), 0), A.get((t - 14, st, h), 0),
            sum(prev) / max(1, len(prev))]


def forecast_days(A, first, days):
    """Forecast days first..first+days-1 using only days before `first`. Returns {"naive": {...}, "model": {...}}."""
    X, y = [], []
    for t in range(15, first):
        for st in STORES:
            for h in HOURS:
                X.append(features(A, st, h, t, 7 * (t // 7)))
                y.append(A.get((t, st, h), 0))
    model = HistGradientBoostingRegressor(loss="poisson", max_iter=100, learning_rate=0.1, max_depth=3,
                                          random_state=0).fit(X, y)
    keys = [(t, st, h) for t in range(first, first + days) for st in STORES for h in HOURS]
    pred = model.predict([features(A, st, h, t, first) for t, st, h in keys])
    return {"naive": {k: float(A.get((k[0] - 7, k[1], k[2]), 0)) for k in keys},
            "model": {k: max(0.0, float(p)) for k, p in zip(keys, pred)}}


def wape(F, A, keep):
    err = sum(abs(f - A.get(k, 0)) for k, f in F.items() if keep(k))
    tot = sum(A.get(k, 0) for k, f in F.items() if keep(k))
    return 100 * err / max(1, tot)


def gate(A, target):
    """Rolling backtest on the last two weeks: the model must beat the naive in every group."""
    naive, model = {}, {}
    for ws in (target - 14, target - 7):
        f = forecast_days(A, ws, 7)
        naive.update(f["naive"])
        model.update(f["model"])
    groups = {**{st: (lambda k, st=st: k[1] == st) for st in STORES},
              "lunch": lambda k: k[2] in LUNCH, "evening": lambda k: k[2] in EVENING}
    rows = [{"group": g, "naive": round(wape(naive, A, keep), 1), "model": round(wape(model, A, keep), 1)}
            for g, keep in groups.items()]
    for r in rows:
        r["model_wins"] = r["model"] < r["naive"]
    return all(r["model_wins"] for r in rows), rows


# ---------- 5. couriers, 6. shifts ----------
def couriers_needed(F, cycle_h, target):
    return {st: {h: int(min(MAX_ON_DUTY, max(MIN_ON_DUTY, math.ceil(F[(target, st, h)] * cycle_h[st] / UTIL))))
                 for h in HOURS} for st in STORES}


def build_shifts(need):
    out = {}
    for st in STORES:
        shifts, on_duty, hours = plan_shifts(need[st])
        out[st] = {"need": need[st], "on_duty": on_duty, "shifts": shifts, "courier_hours": hours}
    return out


# ---------- 7. check in the simulation ----------
def replay(plan):
    late = defaultdict(lambda: [0, 0])
    for seed in EVAL_SEEDS:
        w = World(WORLD, seed).run(2, plan)
        for r in w.delivered:
            if r["day"] != 0:
                continue
            keys = ["all", r["store"]] + (["lunch"] if r["hour"] in LUNCH else []) + (
                ["evening"] if r["hour"] in EVENING else [])
            for g in keys:
                late[g][0] += 1
                late[g][1] += r["took"] > 30
    return {g: round(100 * b / max(1, a), 1) for g, (a, b) in late.items()} | {
        "orders_per_day": round(late["all"][0] / len(EVAL_SEEDS))}


def check(stores):
    plan = lambda st, day, hour: stores[st]["on_duty"].get(hour, 0) if day == 0 else flat(st, day, hour)  # noqa: E731
    return {"flat": replay(flat), "plan": replay(plan),
            "courier_hours": {"flat": 10 * len(HOURS) * len(STORES),
                              "plan": sum(s["courier_hours"] for s in stores.values())}}


# ---------- the job ----------
def run(drill=None):
    """Run the whole job. Returns the published plan (a dict)."""
    t0 = time.time()
    steps, tests = [], []
    target = HISTORY_DAYS          # tomorrow
    today = target - 1
    source, reason, gate_rows = "model", None, []

    def step(name, ok=True, detail=""):
        steps.append({"step": name, "ok": ok, "detail": detail})

    A, cycle_h = ingest()
    if drill == "half_orders":
        for st in STORES:
            for h in HOURS:
                A[(today, st, h)] = A.get((today, st, h), 0) // 2
    step("ingest", True, f"{HISTORY_DAYS} days of orders, {sum(A.values())} orders")
    try:
        tests += test_input(A, today)
        if not all(t["ok"] for t in tests):
            step("test input", False, "orders missing or half arrived: the plan is stopped")
            raise Stop("today's orders are missing or half arrived (input data test)")
        step("test input", True, "3 stores present, volumes normal")

        if drill == "job_fails":
            step("forecast", False, "the forecast job crashed (drill)")
            raise RuntimeError("forecast job failed (drill)")
        model_wins, gate_rows = gate(A, target)
        F_all = forecast_days(A, target, 1)
        source = "model" if model_wins else "naive"
        F = F_all[source]
        step("forecast", True, f"gate: {'model beats naive everywhere' if model_wins else 'model loses somewhere'}"
                               f" -> {source}")
        if drill == "forecast_x3":
            F = {k: 3 * v for k, v in F.items()}
        out_tests = test_output(F, A, target)
        tests += out_tests
        if not all(t["ok"] for t in out_tests):
            step("test output", False, "forecast far above last week: held for the operations manager")
            raise Stop("the forecast is more than twice last week's (output data test): held for the operations manager")
        step("test output", True, "forecast within 2x of last week")
    except Exception as e:   # noqa: BLE001  any failure -> fallback, flagged
        reason = str(e) if isinstance(e, Stop) else f"{type(e).__name__}: {e}"
        if not isinstance(e, (Stop, RuntimeError)):
            traceback.print_exc()
        source = "fallback"
        F = {(target, st, h): float(A.get((target - 7, st, h), 0)) for st in STORES for h in HOURS}
        step("fallback", True, "last week's orders for the same day (seasonal naive, no model)")

    need = couriers_needed(F, cycle_h, target)
    step("couriers", True, f"Little's law, utilisation {UTIL}, at least {MIN_ON_DUTY} per store")
    stores = build_shifts(need)
    step("shifts", True, "set covering, shifts of 3 to 6 hours")
    result = check(stores)
    step("check", True, "tomorrow replayed in the simulation, flat vs plan")

    plan = {
        "target_day": target, "created_at": datetime.now().isoformat(timespec="seconds"),
        "source": source, "flagged": source == "fallback", "reason": reason, "drill": drill,
        "model_version": f"{MODEL_VERSION}-trained-to-day-{today}" if source == "model" else None,
        "target_utilisation": UTIL, "hours_per_delivery": {k: round(v, 3) for k, v in cycle_h.items()},
        "forecast": {st: {h: round(F[(target, st, h)], 1) for h in HOURS} for st in STORES},
        "stores": stores, "check": result, "gate": gate_rows, "tests": tests, "steps": steps,
        "seconds": round(time.time() - t0, 1),
    }
    (DATA / "plans").mkdir(parents=True, exist_ok=True)
    text = json.dumps(plan, indent=1)
    (DATA / "plans" / f"plan-day{target}-{datetime.now():%Y%m%d-%H%M%S}.json").write_text(text)
    (DATA / "latest.json").write_text(text)
    return plan


if __name__ == "__main__":
    import sys
    p = run(sys.argv[1] if len(sys.argv) > 1 else None)
    print(json.dumps({k: p[k] for k in ("source", "flagged", "reason", "check", "seconds")}, indent=1))
