# Operations

Owner: Téo Desquatrevaux

Step 7 of the method. What breaks when we're ten times bigger, and who fixes it at 19:05 on a Friday?

The product runs once a day: at night the pipeline copies yesterday's orders, the forecast runs, the plan
(couriers per store and per hour, then shifts) is published in the Control Room at 20:00 for tomorrow. During the
day, the store manager watches the plan against reality.

## What we watch

| Number | Why it matters | Where we read it | Normal value |
| --- | --- | --- | --- |
| Late deliveries (after the promised time), per store and per hour | the business metric (BUSINESS.md) | Control Room, broken promises per zone | under 5% every hour, every store |
| Forecast error per store and hour (yesterday's forecast against yesterday's orders) | the model's quality | daily report written by the pipeline | about 20% WAPE (backtest: model 20.1%); the bar is the naive, 27.5% |
| Wait for a free courier at the evening peak | the first sign the evening is understaffed, before lateness | Control Room, Orders panel | under 2 min at 20:00 (today 10.6 min [sim]) |
| Nightly job: success, finish time, rows loaded per store | the plan depends on it | orchestrator log | success before 19:30, 3 stores present |
| Courier-hours planned per day, and the cost | the guardrail on spending | the published plan | about 350 to 370 per day for 3 stores (today 390) |
| Plan source (model, naive, fallback) and model version | who made tomorrow's plan | the plan header in the Control Room | "model vX" most days |

## Our promise

- 95% of deliveries arrive before the promised time, in every store and every hour (today 86.8% overall,
  60% at 20:00 [sim]).
- The plan for tomorrow is in the Control Room at 20:00, 99 days out of 100; the other day, the fallback is
  there at 20:00, flagged.

## The three likeliest failures (and the drills)

| Failure | How we see it (the alert) | What the customer sees | First action, and who does it |
| --- | --- | --- | --- |
| 1. The forecast job fails at night | no new plan at 19:30, the job log shows an error | nothing, if the fallback works | the plan step publishes **last week's schedule for the same day** at 20:00, flagged "fallback" in the Control Room; the on-call engineer reruns the job next morning |
| 2. Today's orders arrive half (pipeline cut, a store missing) | data test before the forecast: rows per store under 70% of the same day last week, or a store absent | nothing, if the test stops the plan | the test **stops the plan**, the fallback goes out flagged; the data owner checks the source next morning |
| 3. The forecast is three times the usual (bug, holiday, broken feature) | data test after the forecast: any store above 2x the same day last week | nothing, if stopped; 45+ couriers called in for nothing if not | the plan is held, the operations manager gets a message at 19:30 with both numbers and **approves or rejects** before 20:00; rejected = fallback |

Two more drills we prepare for the oral:

- **Three couriers at S3 do not show up at 18:00.** The manager sees it in the Control Room: on-duty count
  below plan, wait for a courier rising. Action: call the on-call pool (planned in the cost), or move a courier
  from S1, the quietest store [sim]. The plan is not recomputed: it is a staffing problem, not a forecast one.
- **A fourth dark store opens with no history.** No forecast is possible. Its plan tomorrow is the average
  profile of the three stores per hour, scaled to its expected size, plus a larger safety margin; it switches to
  the naive after one week of data and to the model after the backtest says so (four weeks).

## What ages over six months

| What ages | How we notice | Who refreshes it, and how often |
| --- | --- | --- |
| The forecast model (habits change: new neighbourhoods, a competitor, the season) | the daily error over the bar three days in a row, or a drift on hourly orders (PSI over 0.2 per store) | retrained every week on the last weeks; the data owner checks the backtest before it ships |
| Delivery time per order (traffic, new couriers, bikes against scooters) | the "hours per delivery" used in Little's law moves away from the measured one | measured every night from yesterday's deliveries, no manual step |
| The safety margin | late % creeps up while the forecast error stays flat | reviewed every month by the operations manager |
| Unusual days (match nights, strikes, rain, holidays) | big errors on known dates | a calendar of events kept by operations; weather and holidays added as features only if the backtest shows they help |

## A new version of the model

- **The bar, set in advance:** it must beat the seasonal naive (same day and hour last week) on the rolling
  backtest (train on weeks 1 to N, replay week N+1, four weeks), **on every store, at lunch and in the evening**,
  and must not raise courier-hours by more than 10%. The product checks this gate every night on the last two
  weeks (planner page, "The gate").
- **How it reaches customers:** shadow first (it plans every evening, nobody follows it, we compare with the
  plan in use for one week), then one store for one week, then all. Going back = setting the plan source back to
  the previous version, one line in the config; the previous forecast is kept versioned.

## At x10

- **The first box to suffer is people, not machines:** 10x the orders means 10x the couriers, and shifts become
  a real scheduling problem (contracts, breaks, fairness): a staffing module next to the planner.
- On the tech side, the forecast stays small (one model per store, a few seconds each); the nightly pipeline is
  the first to grow (more rows, more stores). With 30 stores, the forecast runs per store in parallel and a slow
  store must not block the others: each store gets its own plan, or its own fallback.
