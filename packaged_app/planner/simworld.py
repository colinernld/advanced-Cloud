"""The course simulation (world/sim.py), driven by a staffing plan.

Same approach as experiments/courier_backtest.py: arrivals and rides use separate random generators, so two
schedules replayed with the same seed see (almost) the same orders, and the only difference is the plan.
"""
import copy
import random
import sys
from collections import defaultdict
from pathlib import Path

STEP = 0.25                     # Popote minutes per simulation step
STORES = ("S1", "S2", "S3")
HOURS = range(11, 24)           # the simulation sells from 11:00 to midnight
MAX_ON_DUTY = 25                # couriers per store the simulation can put on the road


def load_sim(world: Path):
    if str(world) not in sys.path:
        sys.path.insert(0, str(world))
    import sim as simmod  # the course simulation, read-only
    return simmod


class World:
    """Wraps the course Sim: records placed and delivered orders, and applies a plan hour by hour."""

    def __init__(self, world: Path, seed: int):
        simmod = load_sim(world)

        class _Recording(simmod.Sim):
            def __init__(self, outer, *a, **kw):
                self.outer = outer
                super().__init__(*a, **kw)

            def _new_order(self):
                o = self.outer
                o.arrivals += 1
                saved, self.rng = self.rng, random.Random(o.seed * 1_000_003 + o.arrivals)
                try:
                    super()._new_order()
                finally:
                    self.rng = saved

            def _start_ride(self, k, path):
                saved, self.rng = self.rng, self.outer.ride_rng
                try:
                    super()._start_ride(k, path)
                finally:
                    self.rng = saved

            def _event(self, o, kind, detail):
                rec = self.outer
                if kind == "placed":
                    rec.placed.append((int(o["placed_at"] // 1440), o["store"], int(o["placed_at"] // 60) % 24))
                elif kind == "delivered":
                    rec.delivered.append({
                        "day": int(o["placed_at"] // 1440), "store": o["store"],
                        "hour": int(o["placed_at"] // 60) % 24,
                        "took": o["delivered_at"] - o["placed_at"],
                        "cycle": 2 * (o["delivered_at"] - o["picked_at"])})
                super()._event(o, kind, detail)

        self.seed, self.arrivals = seed, 0
        self.placed, self.delivered = [], []
        self.ride_rng = random.Random(seed + 99991)
        self.sim = _Recording(self, world, seed=seed, start="11:00", warmup_min=0)
        by_store = defaultdict(list)
        for k in self.sim.couriers:
            by_store[k["store"]].append(k)
        for st, ks in by_store.items():          # clone couriers up to MAX_ON_DUTY per store
            base, i = list(ks), len(ks)
            while len(ks) < MAX_ON_DUTY:
                i += 1
                c = copy.deepcopy(base[len(ks) % len(base)])
                c["id"] = f"{st}-X{i}"
                ks.append(c)
        self.by_store = dict(by_store)
        self.sim.couriers = [k for ks in self.by_store.values() for k in ks]
        for k in self.sim.couriers:
            k["state"] = "off"

    def run(self, days: int, plan):
        """plan(store, day, hour) -> couriers on duty. Runs `days` full days (plus the tail of the last one)."""
        s = self.sim
        while s.clock < days * 1440:
            day, hour = int(s.clock // 1440), int(s.clock // 60) % 24
            for st, ks in self.by_store.items():
                n = min(MAX_ON_DUTY, plan(st, day, hour))
                for idx, k in enumerate(ks):
                    if idx < n and k["state"] == "off":
                        k["state"] = "idle"
                    elif idx >= n and k["state"] == "idle":
                        k["state"] = "off"
            s._advance(STEP)
        return self


def ample(st, day, hour):
    return MAX_ON_DUTY if hour in HOURS else 0


def flat(st, day, hour):
    """Today's rule: 10 couriers per store, all day."""
    return 10 if hour in HOURS else 0
