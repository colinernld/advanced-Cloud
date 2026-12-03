# Architecture (on localhost)

Owner: Ariane Boulet   Group: 8   Modules picked: hourly order data and data tests (S2) · demand forecast (ML) ·
planner checked in the simulation (S3)

## The product in two sentences

- The operations manager of Popote's dark stores gets, every evening at 20:00, tomorrow's couriers on duty per
  store and per hour, as shifts of 3 to 6 hours.
- One module alone does not do it: the order data says what happened, the forecast says what will happen, and
  only the planner turns that into people on duty, checked in the simulation before it goes out.

## The functional view (step 3)

| Step | Who starts it | Data it needs | How fresh |
| --- | --- | --- | --- |
| Count orders per store and per hour | the system, every night | yesterday's orders (store, time placed) | yesterday |
| Check the counts | the system, right after | today's counts and the same day last week | yesterday |
| Forecast tomorrow's orders per store and hour | the system, every evening | six weeks of hourly counts | yesterday |
| Turn orders into couriers, then into shifts | the system, right after | the forecast, the time a courier needs per order | yesterday |
| Check the plan against today's rule | the system, right after | the plan, the simulation | now |
| Publish the plan, or last week's if anything failed | the system, at 20:00 | the plan, the published plans | now |
| Staff the shifts | the operations manager, after 20:00 | the plan | now |
| Did it pay? | the operations manager, every week | late deliveries per store and hour, courier-hours | last week |

## The system view (high level)

```
 orders (Postgres, S2) --nightly copy--> hourly counts --> [data tests] --> forecast (model | naive, gate)
                                                              |                    |
                                                         stop -> fallback      [data tests]
                                                              |                    |
                                         couriers (Little's law) --> shifts (set covering) --> check (simulation)
                                                                                                    |
                                    operations manager <-- planner page (20:00) <-- published plan (volume)
```

On localhost the first arrow is replaced by the course simulation: six weeks of orders replayed once, kept as a
snapshot (`planner/history-seed7-days42.json`). Everything after it is the real code.

## The detailed architecture (low level)

```
 laptop (127.0.0.1 only)                     compose network "popote-planner" (private)
 ┌──────────────────────┐   GET /, /api/plan  ┌──────────────────────────────────────────────────────────┐
 │ browser: the manager │ ──────────────────> │ planner :8007  (FastAPI, one process)                     │
 │ curl: the drills     │   POST /api/run     │   thread "nightly": runs pipeline.py at start, then 20:00 │
 └──────────────────────┘ ──────────────────> │   pipeline: ingest → test input → forecast + gate →       │
                                              │             test output → couriers → shifts → check →     │
                                              │             publish (or fallback, flagged)               │
                                              │   reads  /world (the course world, read-only bind mount) │
                                              │   writes /data   (volume planner-data)                   │
                                              └──────────────────────────────────────────────────────────┘
```

- **Load balancer:** none. One copy is enough: the manager opens the page a few times a day, the job runs once a
  night. Two copies would both run the 20:00 job and publish twice; if we ever ran several, the job would move
  out into its own scheduled task (in the cloud: a Cloud Run job, see `CLOUD.md`) and the copies would only read.
- **Orchestrator:** the "nightly" thread is our scheduler. Its steps run in order, each one waits for the one
  before; a step that fails or a data test that stops sends the job to the fallback, which still publishes.
- **Where data lives:** the hourly counts (warehouse snapshot) and every published plan are files in the volume
  `planner-data` (`/data/latest.json`, `/data/plans/plan-day42-<time>.json`); the model is retrained every run, in
  memory, and identified by its version in the plan (`hgb-poisson-v1-trained-to-day-41`).
- **Public and private:** one published port, 8007, on 127.0.0.1. Nothing else.
- **Arrows:** the page *pulls* the plan (it polls every 1.5 s while a job runs). If a page request is lost, the
  next one gets the plan; if the run button is clicked twice, the second call gets "409, already running".

## Box by box

**planner** (one box). It is the S3 planner idea with the ML forecast inside, fed by S2's hourly order data.
- *What it does:* the nightly job (`pipeline.py`) and the page (`app.py`, `static/index.html`).
- *Who calls it:* the manager's browser (`GET /`, `GET /api/plan`, `GET /api/runs`, `GET /api/backtest`), and
  whoever runs a drill (`POST /api/run?drill=job_fails|half_orders|forecast_x3`). It calls no one.
- *What it keeps:* every published plan in the volume. Survives a restart and `docker compose down`; a
  `docker compose down -v` deletes them, and the next start rebuilds the history from the shipped snapshot and
  publishes a new plan in a few seconds.
- *When it is down:* nobody gets a new plan at 20:00; the stores keep yesterday's printed plan, or today's flat
  rule. The customer sees nothing until the evening peak is understaffed. That is why the plan is published at
  20:00 and not at 06:00: there is a night to fix it.

**The course world** (`../world`, read-only): `sim.py` replays the city for the history and for the check.
Unchanged from the course.

## How to start it

- `cd packaged_app && docker compose up -d --build --wait`, then http://localhost:8007 (see
  `packaged_app/README.md`). It starts one box, `planner`, on port 8007.
- What does not work yet: the copy from the shop's Postgres (we use the simulation's orders), the Control Room
  panel, courier names and contracts.
