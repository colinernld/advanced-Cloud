"""Honest backtest of the courier planner, in the course simulation (world/sim.py).

    python3 -I courier_backtest.py [path/to/world]        needs numpy and scikit-learn
    BACKTEST_QUICK=1 python3 -I courier_backtest.py ...   a short run to check that it works

What it does, in order:
 1. Replays the simulation for 85 days with plenty of couriers, to get the demand: orders per day, store and hour
    (this is our "history").
 2. For each of the last 4 weeks (days 56 to 83), forecasts orders per store and hour using ONLY the weeks
    before it (rolling backtest, weekly refit):
      - "naive": the same weekday and hour, one week earlier (the fallback in PLAN.md);
      - "model": gradient-boosted trees (Poisson loss) on lags, weekday, hour, store and the average so far;
      - "oracle": the true orders of that day (the best a forecast could do: it separates forecast error from
        the staffing rule).
 3. Turns orders into couriers with Little's law: couriers busy = orders per hour x hours a courier is busy
    per order (out and back); on duty = busy / target utilisation, at least 2 per store, at most 25.
 4. Replays the 4 test weeks in the simulation with each schedule and counts late deliveries (over 30 min)
    and courier-hours. The orders are nearly the same for every schedule: arrivals and rides use separate random
    generators (in the course simulation they share one, so a different schedule would change the orders).
    Not identical in rare cases: a customer who still has an order on the way cannot order again, and that
    depends on the schedule. The number of orders per schedule was not compared.

Compared: "flat" (10 per store all day, today), "hand" (the schedule of the first test, drawn knowing the
orders), and the forecast schedules at three utilisation targets (a knob: how much margin).
Course files are only read.
"""
import copy
import math
import os
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

HERE = Path(__file__).resolve().parent
WORLD = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("COURSE_WORLD", HERE.parents[1] / "world"))
sys.path.insert(0, str(WORLD))
import sim as simmod  # noqa: E402  (the course simulation)

QUICK = bool(os.environ.get("BACKTEST_QUICK"))
STEP = 0.25
STORES = ("S1", "S2", "S3")
HOURS = range(11, 24)                  # the simulation sells from 11:00 to midnight
TEST_START = 28 if QUICK else 56       # test weeks start here (a multiple of 7)
TEST_WEEKS = 1 if QUICK else 4
TEST_END = TEST_START + 7 * TEST_WEEKS
RUN_DAYS = TEST_END + 1                # one more day so the last evening's orders get delivered
SEEDS = [1] if QUICK else [1, 2, 3]
UTILS = (0.5, 0.6, 0.7)
MIN_ON_DUTY, MAX_ON_DUTY = 2, 25
COMPLAINT_LATE, COMPLAINT_ONTIME = 0.126, 0.014   # from complaints_vs_late.py (history file)


class World(simmod.Sim):
    """The course simulation, with arrivals and rides on separate random generators, and records."""

    def __init__(self, world, seed):
        self.placed, self.rec = [], []
        self._seed, self._arrivals = seed, 0
        self.ride_rng = random.Random(seed + 99991)
        super().__init__(world, seed=seed, warmup_min=0)

    def _new_order(self):
        self._arrivals += 1
        saved, self.rng = self.rng, random.Random(self._seed * 1_000_003 + self._arrivals)
        try:
            super()._new_order()
        finally:
            self.rng = saved

    def _start_ride(self, k, path):
        saved, self.rng = self.rng, self.ride_rng
        try:
            super()._start_ride(k, path)
        finally:
            self.rng = saved

    def _event(self, o, kind, detail):
        if kind == "placed":
            self.placed.append((int(o["placed_at"] // 1440), o["store"], int(o["placed_at"] // 60) % 24))
        elif kind == "delivered":
            self.rec.append({"day": int(o["placed_at"] // 1440), "store": o["store"],
                             "hour": int(o["placed_at"] // 60) % 24, "took": o["delivered_at"] - o["placed_at"],
                             "cycle": 2 * (o["delivered_at"] - o["picked_at"])})
        super()._event(o, kind, detail)


def run(seed, plan):
    """plan(store, day, hour) -> couriers on duty. Couriers are cloned up to 25 per store."""
    s = World(WORLD, seed)
    by_store = defaultdict(list)
    for k in s.couriers:
        by_store[k["store"]].append(k)
    for st, ks in by_store.items():
        i = len(ks)
        while len(ks) < MAX_ON_DUTY:
            i += 1
            c = copy.deepcopy(ks[len(ks) % 10])
            c["id"] = f"{st}-X{i}"
            ks.append(c)
    s.couriers = [k for ks in by_store.values() for k in ks]
    for k in s.couriers:
        k["state"] = "off"
    while s.clock < RUN_DAYS * 1440:
        day, hour = int(s.clock // 1440), int(s.clock // 60) % 24
        for st, ks in by_store.items():
            n = plan(st, day, hour)
            for idx, k in enumerate(ks):
                if idx < n and k["state"] == "off":
                    k["state"] = "idle"
                elif idx >= n and k["state"] == "idle":
                    k["state"] = "off"
        s._advance(STEP)
    return s


def flat_plan(st, day, hour):
    return 10 if hour in HOURS else 0


def hand_plan(st, day, hour):
    off, peak = {"S1": 6, "S2": 7, "S3": 8}, {"S1": 12, "S2": 15, "S3": 18}
    if hour not in HOURS:
        return 0
    return peak[st] if 18 <= hour <= 22 else off[st]


def table_plan(table):
    return lambda st, day, hour: flat_plan(st, day, hour) if day < TEST_START else (
        table.get((day, st, hour), MIN_ON_DUTY) if hour in HOURS else 0)


def features(A, st, h, t, week_start):
    prev = [A.get((d, st, h), 0) for d in range(1, week_start)]
    return [STORES.index(st), h, t % 7, A.get((t - 7, st, h), 0), A.get((t - 14, st, h), 0), sum(prev) / len(prev)]


def forecast_week(A, ws):
    """Forecasts for days ws..ws+6, from days before ws only."""
    X, y = [], []
    for t in range(15, ws):
        for st in STORES:
            for h in HOURS:
                X.append(features(A, st, h, t, 7 * (t // 7)))
                y.append(A.get((t, st, h), 0))
    model = HistGradientBoostingRegressor(loss="poisson", max_iter=100, learning_rate=0.1, max_depth=3,
                                          random_state=0).fit(X, y)
    keys = [(t, st, h) for t in range(ws, ws + 7) for st in STORES for h in HOURS]
    pred = model.predict([features(A, st, h, t, ws) for t, st, h in keys])
    naive = {k: A.get((k[0] - 7, k[1], k[2]), 0) for k in keys}
    model_f = {k: max(0.0, float(p)) for k, p in zip(keys, pred)}
    oracle = {k: A.get(k, 0) for k in keys}
    return {"naive": naive, "model": model_f, "oracle": oracle}


def couriers_for(forecast, cycle_h, util):
    return {k: int(min(MAX_ON_DUTY, max(MIN_ON_DUTY, math.ceil(f * cycle_h[k[1]] / util))))
            for k, f in forecast.items()}


class Tally:
    def __init__(self):
        self.n = self.late = 0
        self.groups = defaultdict(lambda: [0, 0])
        self.courier_hours = self.peak = 0.0
        self.runs = 0

    def add(self, s, plan):
        for r in s.rec:
            if not TEST_START <= r["day"] < TEST_END:
                continue
            is_late = r["took"] > 30
            self.n += 1
            self.late += is_late
            keys = ["all", r["store"]]
            if r["hour"] in (12, 13):
                keys.append("lunch")
            if 18 <= r["hour"] <= 21:
                keys.append("evening")
            for g in keys:
                self.groups[g][0] += 1
                self.groups[g][1] += is_late
        days = range(TEST_START, TEST_END)
        self.courier_hours += sum(plan(st, d, h) for d in days for st in STORES for h in HOURS) / len(days)
        self.peak = max(self.peak, max(sum(plan(st, d, h) for st in STORES) for d in days for h in HOURS))
        self.runs += 1

    def pct(self, g):
        n, late = self.groups[g]
        return 100 * late / max(1, n)


def main():
    results, wape = {}, defaultdict(lambda: [0.0, 0.0])
    for seed in SEEDS:
        print(f"seed {seed}: demand run...", flush=True)
        ample = run(seed, lambda st, d, h: MAX_ON_DUTY if h in HOURS else 0)
        A = defaultdict(int)
        for d, st, h in ample.placed:
            A[(d, st, h)] += 1
        cyc = defaultdict(list)
        for r in ample.rec:
            if r["day"] < TEST_START:
                cyc[r["store"]].append(r["cycle"])
        cycle_h = {st: sum(v) / len(v) / 60 for st, v in cyc.items()}
        forecasts = {"naive": {}, "model": {}, "oracle": {}}
        for w in range(TEST_WEEKS):
            for name, f in forecast_week(A, TEST_START + 7 * w).items():
                forecasts[name].update(f)
        for name in ("naive", "model"):
            for (t, st, h), f in forecasts[name].items():
                tag = ("evening" if 18 <= h <= 21 else "other")
                for key in ("all", tag):
                    wape[(name, key)][0] += abs(f - A.get((t, st, h), 0))
                    wape[(name, key)][1] += A.get((t, st, h), 0)
        plans = {"flat (today)": flat_plan, "hand (first test)": hand_plan}
        for name in ("naive", "model", "oracle"):
            for u in UTILS:
                plans[f"{name} forecast, util {u}"] = table_plan(couriers_for(forecasts[name], cycle_h, u))
        for label, plan in plans.items():
            print(f"seed {seed}: {label}", flush=True)
            results.setdefault(label, Tally()).add(run(seed, plan), plan)

    n_days = (TEST_END - TEST_START) * len(SEEDS)
    flat = results["flat (today)"]
    print(f"\nTest: days {TEST_START} to {TEST_END - 1} of the simulation, {len(SEEDS)} seed(s); "
          f"{flat.n / n_days:.0f} orders a day. Late = over 30 min.\n")
    print(f"{'schedule':34s} {'late':>6s} {'lunch':>6s} {'evening':>8s}  {'S1':>5s} {'S2':>5s} {'S3':>5s}  "
          f"{'courier-h/day':>13s} {'peak':>5s}")
    for label, t in results.items():
        print(f"{label:34s} {t.pct('all'):5.1f}% {t.pct('lunch'):5.1f}% {t.pct('evening'):7.1f}%  "
              f"{t.pct('S1'):4.1f}% {t.pct('S2'):4.1f}% {t.pct('S3'):4.1f}%  "
              f"{t.courier_hours / t.runs:13.0f} {t.peak:5.0f}")
    print("\nForecast error (WAPE = sum of absolute errors / sum of orders; lower is better):")
    for name in ("naive", "model"):
        print(f"  {name:6s} all hours {100 * wape[(name, 'all')][0] / wape[(name, 'all')][1]:5.1f}%   "
              f"evening {100 * wape[(name, 'evening')][0] / wape[(name, 'evening')][1]:5.1f}%")
    print("\nCost and complaints against the flat schedule (price of an hour = an assumption, to source):")
    orders_day = flat.n / n_days
    for label, t in results.items():
        if label.startswith("flat"):
            continue
        d_hours = t.courier_hours / t.runs - flat.courier_hours / flat.runs
        late_day = (flat.late - t.late) / n_days
        complaints = late_day * (COMPLAINT_LATE - COMPLAINT_ONTIME)
        be = "cheaper and fewer late" if d_hours <= 0 and late_day > 0 else (
            f"a complaint must cost {d_hours / complaints:4.1f} x the price of a courier-hour"
            if complaints > 0 and d_hours > 0
            else "no gain")
        print(f"  {label:34s} {d_hours:+6.0f} courier-h/day, {late_day:+5.1f} late avoided/day, "
              f"{complaints:+4.1f} complaints avoided/day -> break-even: {be}")
    print(f"  ({orders_day:.0f} orders a day; complaint rate {100 * COMPLAINT_LATE:.1f}% if late, "
          f"{100 * COMPLAINT_ONTIME:.1f}% if on time)")


if __name__ == "__main__":
    main()
