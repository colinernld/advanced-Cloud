"""planner: tomorrow's couriers per store and per hour, published every evening.

  GET  /                  the planner page (static/index.html): the plan, its source, the shifts, the checks
  GET  /api/plan          the last published plan (JSON)
  POST /api/run?drill=    run the job now; drill = job_fails | half_orders | forecast_x3 (the oral drills)
  GET  /api/runs          the last runs: when, source, flagged
  GET  /api/backtest      the honest backtest (experiments/courier_backtest.py), saved results
  GET  /health            up, plan ready, job running

The job (pipeline.py) runs once at start, then every evening at PLAN_AT (20:00, Paris time).
"""
import json
import os
import threading
import time
import traceback
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse

import pipeline

HERE = Path(__file__).parent
PLAN_AT = os.environ.get("PLAN_AT", "20:00")
state = {"running": False, "last_error": None, "runs": 0}
lock = threading.Lock()


@asynccontextmanager
async def lifespan(_app):
    threading.Thread(target=nightly, daemon=True).start()
    yield


app = FastAPI(title="planner", lifespan=lifespan)


def run_job(drill=None):
    with lock:
        if state["running"]:
            return False
        state["running"] = True
    try:
        pipeline.run(drill)
        state["last_error"] = None
    except Exception as e:   # noqa: BLE001  the page shows it; the last plan stays published
        traceback.print_exc()
        state["last_error"] = f"{type(e).__name__}: {e}"
    finally:
        state["running"] = False
        state["runs"] += 1
    return True


def nightly():
    run_job()
    h, m = map(int, PLAN_AT.split(":"))
    while True:
        now = datetime.now()
        nxt = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if nxt <= now:
            nxt += timedelta(days=1)
        time.sleep((nxt - now).total_seconds())
        run_job()


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "plan_ready": (pipeline.DATA / "latest.json").exists(), "running": state["running"],
            "last_error": state["last_error"], "plan_at": PLAN_AT}


@app.get("/api/plan")
def plan():
    f = pipeline.DATA / "latest.json"
    if not f.exists():
        return JSONResponse({"status": "running" if state["running"] else "none"}, status_code=503)
    return JSONResponse(json.loads(f.read_text()) | {"job_running": state["running"]})


@app.post("/api/run")
def run(drill: str = None):
    if drill and drill not in pipeline.DRILLS:
        raise HTTPException(400, f"drill must be one of {pipeline.DRILLS}")
    if state["running"]:
        raise HTTPException(409, "the job is already running")
    threading.Thread(target=run_job, args=(drill,), daemon=True).start()
    return JSONResponse({"started": True, "drill": drill}, status_code=202)


@app.get("/api/runs")
def runs():
    out = []
    for f in sorted((pipeline.DATA / "plans").glob("plan-*.json"), reverse=True)[:10]:
        p = json.loads(f.read_text())
        out.append({k: p.get(k) for k in ("created_at", "source", "flagged", "reason", "drill", "model_version")})
    return out


@app.get("/api/backtest")
def backtest():
    return FileResponse(HERE / "backtest_results.json")
