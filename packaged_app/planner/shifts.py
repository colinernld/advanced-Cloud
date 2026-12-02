"""From an hourly need to shifts a manager can staff: a small set-covering integer program.

For one store: choose how many shifts start at each hour, for each allowed length (3 to 6 hours, an
assumption), so that every hour has at least the couriers it needs, at the lowest number of courier-hours.
Solved with scipy's MILP solver (HiGHS), no extra dependency.
"""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

OPEN, CLOSE = 11, 24            # the stores deliver from 11:00 to midnight
LENGTHS = (3, 4, 5, 6)          # shift lengths in hours (assumption, see DECISIONS.md D4)


def plan_shifts(need: dict, lengths=LENGTHS):
    """need: {hour: couriers needed}. Returns (shifts, on_duty, courier_hours).

    shifts: list of {"start": h, "end": h + L, "count": n}; on_duty: {hour: couriers on duty}.
    """
    hours = list(range(OPEN, CLOSE))
    options = [(s, L) for s in hours for L in lengths if s + L <= CLOSE]
    a = np.array([[1 if s <= h < s + L else 0 for (s, L) in options] for h in hours])
    b = np.array([need.get(h, 0) for h in hours])
    cost = np.array([L for (_s, L) in options], dtype=float)
    res = milp(c=cost, constraints=LinearConstraint(a, lb=b, ub=np.inf),
               integrality=np.ones(len(options)), bounds=Bounds(0, np.inf))
    if not res.success:
        raise RuntimeError(f"shift solver failed: {res.message}")
    x = np.round(res.x).astype(int)
    shifts = [{"start": s, "end": s + L, "count": int(n)} for (s, L), n in zip(options, x) if n > 0]
    shifts.sort(key=lambda d: (d["start"], d["end"]))
    on_duty = {h: int(sum(n for (s, L), n in zip(options, x) if s <= h < s + L)) for h in hours}
    return shifts, on_duty, int(sum(on_duty.values()))
