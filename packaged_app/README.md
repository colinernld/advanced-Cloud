# Popote · Courier planner

Group: 8   Owner of `packaged_app/`: ........   Modules: hourly order data and data tests (S2) · demand forecast
(ML) · planner checked in the simulation (S3)

Every evening, the operations manager gets tomorrow's couriers on duty for each dark store, hour by hour, as
shifts a manager can staff, from a forecast of orders per store and per hour.

## Start it (one command)

```bash
cd packaged_app
docker compose up -d --build --wait
```

The first build downloads Python packages (numpy, scipy, scikit-learn, about 200 MB): a few minutes the first
time, depending on the network. Then the first plan is ready a few seconds after the box starts (2.3 s for the
whole job, measured on 2 Dec).

## Open

- http://localhost:8007 (the planner page: tomorrow's plan, its source, the shifts, tonight's job, the data tests,
  the gate, the backtest)

## Three things to try

1. **Read tomorrow's plan.** Top of the page: late deliveries 11.6% → 1.9% and 26.1% → 3.7% in the evening when
   tomorrow is replayed in the simulation, with 362 courier-hours instead of 390. Each store card shows the
   forecast, the couriers needed, the couriers on duty and the shifts (e.g. "5 × 19:00–24:00").
2. **Drill: the forecast job fails at night.** Click **Job fails at night**. The plan becomes **Fallback,
   flagged** (orange banner): last week's orders for the same day, no model. Then **Orders arrive half** (the
   input data test stops the plan) and **Forecast ×3** (the output test holds it). Click **Run the job now** to
   go back to the model plan.
3. **Check why the model ships.** "The gate": on the last two weeks, the model beats the seasonal naive for every
   store, at lunch and in the evening. "The honest backtest": 4 weeks, rolling, in the simulation; the line in
   bold is the one we ship (model, utilisation 0.6).

The same through the API: `curl localhost:8007/api/plan`, `curl -X POST "localhost:8007/api/run?drill=job_fails"`.

## What's inside

- `docker-compose.yml`: one box, `planner`, on port 8007 (127.0.0.1 only). It mounts `../world` (the course world,
  unchanged) read-only and keeps the published plans in the volume `planner-data`.
- `planner/`: `pipeline.py` (the nightly job), `shifts.py` (the set-covering program), `simworld.py` (the course
  simulation driven by a plan), `app.py` (the API and the 20:00 schedule), `static/index.html` (the page).
- `experiments/`: the scripts behind every number in `docs/DECISIONS.md`, with the full backtest output.

## What doesn't work yet

- The orders come from the course simulation (six weeks replayed once, shipped as a snapshot), not from the shop
  database: the nightly copy from Postgres (S2 pipeline) is described in `docs/ARCHITECTURE.md`, not built.
- The plan is not shown in the course Control Room: the planner has its own page.
- No courier names, contracts or breaks: the shifts say how many people, not who (a staffing module, at ×10).
- The job always plans the same "tomorrow" (day 42 of the replayed history); the date does not move with real time.

## Stop it

```bash
docker compose down        # docker compose down -v also deletes the volume (the published plans)
```
