# Decisions

Owners: shared, each member for the decisions of their part (Business: Coline Renauld · Architecture: Ariane Boulet · Operations: Téo Desquatrevaux · Cloud: Evaluna Barth)

Two parts: **our numbers** first (what you measured), then **one entry per decision** (why you chose it). The
decisions point at the numbers instead of repeating them. Your lab notebooks give you a start: each one prints your
numbers, and each one ends with one decision of yours.

A number counts only if you measured it and you say where (notebook cell, command, Control Room panel). A number
from a blog or an AI doesn't count.

---

## Our numbers

Start from the numbers your lab notebooks printed, then measure again on `packaged_app/`: they will not be the same,
and that is interesting. One table per module you picked.

### Module 1: courier planner (couriers on duty per store and per hour)

Before = today's schedule, 10 couriers per store all day. After = ours: 6/7/8 couriers per store, 12/15/18 from
18h to 22h. Where and how, for every line: `packaged_app/experiments/courier_schedule_test.py`, the course
simulation (`world/sim.py`) run without the Control Room, 8 simulated days x 5 seeds, about 21,000 orders per
schedule. Late = delivered more than 30 minutes after the order. Schedules set by hand, not by a forecast yet.

| What we measured | Before | After | Where and how | Date |
| --- | --- | --- | --- | --- |
| Late deliveries, all hours | 13.2% | 2.4% | script above, first lines of output | 9 Nov |
| Late deliveries, 18h to 21h | 27.5% | 2.9% | same | 9 Nov |
| Late deliveries at 20h | 40.0% | 3.1% | same, hour table | 9 Nov |
| Late deliveries at 12h and 13h | 0.3% and 0.4% | 4.5% and 6.0% | same, hour table | 9 Nov |
| Wait for a free courier at 20h | 10.6 min | 0.3 min | same, hour table | 9 Nov |
| Wait for a free courier at 11h | 0.1 min | 0.2 min | same, hour table | 9 Nov |
| Late deliveries per store (today's schedule) | S1 4.8%, S2 13.4%, S3 18.9% | not measured yet | same, last line | 9 Nov |
| Couriers on duty at the evening peak (3 stores) | 30 | 45 | the two schedules in the script | 9 Nov |
| Courier-hours per day, 11h to 23h (3 stores) | 390 (30 x 13 h) | 393 (21 x 8 h + 45 x 5 h), +0.8% | computed from the two schedules in the script | 2 Dec |

Hour by hour, couriers on duty (3 stores) and late deliveries, today -> ours:

| Hour | Couriers | Late | Hour | Couriers | Late |
| --- | --- | --- | --- | --- | --- |
| 11h | 30 -> 21 | 0.2% -> 0.0% | 18h | 30 -> 45 | 9.9% -> 2.9% |
| 12h | 30 -> 21 | 0.3% -> 4.5% | 19h | 30 -> 45 | 31.4% -> 2.9% |
| 13h | 30 -> 21 | 0.4% -> 6.0% | 20h | 30 -> 45 | 40.0% -> 3.1% |
| 14h | 30 -> 21 | 0.0% -> 1.2% | 21h | 30 -> 45 | 25.9% -> 2.8% |
| 15h | 30 -> 21 | 0.0% -> 0.0% | 22h | 30 -> 45 | 3.7% -> 0.2% |
| 16h | 30 -> 21 | 0.1% -> 0.1% | 23h | 30 -> 21 | 0.3% -> 0.0% |
| 17h | 30 -> 21 | 0.8% -> 1.5% |  |  |  |

What surprised us: the evening is the whole problem (up to 4 late deliveries in 10 at 20h, because orders wait
about 10 min for a courier), but our hand schedule is too thin at lunch (5-6% late at 12h and 13h, today 0%).
A forecast per hour should add couriers there. Also: it needs up to 45 couriers on duty at once in the evening,
more people than today's 30. Limits: a simulation made by the course, no courier shifts or breaks, no margin of
error computed.

Why a late delivery matters (history file `world/data/customers.json`, not the simulation; script
`packaged_app/experiments/complaints_vs_late.py`, 17 Nov):

| What we measured | Value | Where and how |
| --- | --- | --- |
| Orders, average basket | 33,364 orders, 34.3 EUR | script, first line |
| Late orders (over 30 min) | 5,695 (17.1%) | script |
| Complaints, and those about a late delivery | 1,112, of which 686 (62%) | script |
| Late-delivery complaints on an order really late | 686 of 686 | script |
| Complaint rate, late order against on-time order | 12.6% against 1.4% | script, last two lines |

Careful: the history says 17.1% late, the simulation (first table) says 13.2%. They are two different sources.
Everywhere in the docs, **[sim]** marks a number from the simulation (the first table: 13.2%, 27.5%, the hour
table) and **[hist]** a number from the history file (this table: 686 of 1,112, 12.6% against 1.4%). Late always
means delivered after the promised time: `took > promised` in the history script, and over 30 min in the
simulation, where the promise is 30 min.
We have no data on courier pay, the cost of a complaint or the margin: any euro figure will be an assumption.

### Module 2: demand forecast and the planner (rolling backtest, then the product)

Where and how: `packaged_app/experiments/courier_backtest.py` (output saved next to it in
`courier_backtest_output.txt`), run 2 Dec. The simulation replayed for 85 days with plenty of couriers to get the
demand; days 56 to 83 (4 weeks) planned one week at a time using only the weeks before it, then replayed with each
schedule; 3 seeds, 561 orders a day. Couriers = forecast orders x hours per delivery (out and back) / target
utilisation, at least 2 per store (Little's law, D3).

| What we measured | Before (flat, today) | After (model, util 0.6) | Where and how | Date |
| --- | --- | --- | --- | --- |
| Late deliveries, all hours | 11.1% | 2.3% | backtest table | 2 Dec |
| Late at lunch (12h-13h) | 0.3% | 0.3% | same | 2 Dec |
| Late in the evening (18h-21h) | 24.9% | 4.5% | same | 2 Dec |
| Late per store S1 / S2 / S3 | 3.8% / 12.2% / 15.4% | 2.8% / 3.1% / 1.2% | same | 2 Dec |
| Courier-hours per day (hourly curve) | 390 | 354 | same | 2 Dec |
| Couriers on duty at the peak (3 stores) | 30 | 47 | same | 2 Dec |
| Forecast error, WAPE, all hours | naive 27.5% | model 20.1% | same, "Forecast error" | 2 Dec |
| Forecast error, WAPE, evening | naive 22.0% | model 16.5% | same | 2 Dec |

The other schedules of the same backtest, for the decisions:

| Schedule | Late | Lunch | Evening | S1 | S2 | S3 | Courier-h/day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| hand (first test) | 2.7% | 6.3% | 3.0% | 3.0% | 4.1% | 1.3% | 393 |
| naive, util 0.5 / 0.6 / 0.7 | 2.5% / 4.5% / 8.8% | 0.8% / 1.6% / 4.2% | 4.1% / 6.6% / 12.9% | 3.4% / 6.4% / 11.3% | 3.5% / 5.9% / 11.2% | 1.1% / 2.1% / 5.1% | 419 / 353 / 306 |
| model, util 0.5 / 0.6 / 0.7 | 1.4% / 2.3% / 4.7% | 0.1% / 0.3% / 0.6% | 3.0% / 4.5% / 8.8% | 1.8% / 2.8% / 6.4% | 1.9% / 3.1% / 6.0% | 0.8% / 1.2% / 2.4% | 421 / 354 / 307 |
| oracle (true orders), util 0.5 / 0.6 / 0.7 | 1.5% / 1.8% / 2.8% | 0.2% / 0.3% / 0.6% | 3.0% / 3.6% / 5.5% | 1.8% / 2.3% / 3.5% | 2.0% / 2.4% / 3.6% | 0.8% / 1.0% / 1.7% | 421 / 355 / 307 |

What surprised us: (1) being on time does not need more couriers: the model at 0.6 is better than today
everywhere with 36 fewer courier-hours a day, because today's afternoon is overstaffed. (2) The hand schedule
that looked so good (2.4%, then 2.7% here) breaks lunch (6.3%): it was drawn knowing the orders. (3) At 0.6 the
model is close to the oracle (2.3% vs 1.8%): most of what is left is randomness, not forecast error.
Limit: the simulation has the same demand every weekday; real Popote has weekdays, weather and events.

### The whole product

`packaged_app/` (one box, `planner`). Measured on 2 Dec with the same code and pinned packages, run with uvicorn
outside Docker (Docker Hub was not reachable from our test machine; to measure again with `docker stats`).

| What we measured | Value | Where and how | Date |
| --- | --- | --- | --- |
| memory of the box at rest | about 245 MB | process RSS after the first job | 2 Dec |
| the whole nightly job (ingest → publish) | 2.3 s (history from the shipped snapshot); about 80 s if it must replay the 6 weeks | `seconds` in `/api/plan` | 2 Dec |
| one request end to end (`GET /api/plan`) | about 1 ms | `curl -w %{time_total}`, 5 calls | 2 Dec |
| tomorrow's plan, replayed in the simulation (3 seeds) | late 11.6% → 1.9%, evening 26.1% → 3.7%, courier-hours 390 → 362 | planner page, top | 2 Dec |
| shifts vs hourly curve | 362 vs 360 courier-hours, 89 shifts a day | planner page, store cards | 2 Dec |
| the three drills | each one publishes the fallback, flagged, in under 30 s | page buttons | 2 Dec |

Which box is the first to suffer, and how did you see it? The job's check step (replaying tomorrow in the
simulation, 3 seeds) is the slowest part of the job; the ingest is slow only without the snapshot (80 s). Nothing
suffers under page traffic at our scale (1 ms per request).

---

## The decisions

One entry per decision, newest at the bottom. At least one per module you picked. Same five headings every time,
3 to 6 lines each.

### D1 · We move couriers from the afternoon to the evening instead of hiring more

Date and session: 9 Nov (S2), courier-hours counted 2 Dec.

**The decision.** The planner changes *when* couriers are on duty, per store and per hour, with about the same
courier-hours per day as today, rather than adding couriers all day.

**The options we dropped.** (1) More couriers all day (e.g. 15 per store): fixes the evening but pays idle
couriers from 11h to 17h, about +50% courier-hours. (2) A longer promise in the evening (45 min after 18h):
fewer "late" on paper, same wait for customers, and the evening is when they order most. (3) Doing nothing in
the afternoon and only adding evening couriers: safe at lunch, but costs every extra hour.

**Our number.** Module 1 table: late 13.2% → 2.4%, evening 27.5% → 2.9%, wait at 20h 10.6 → 0.3 min, for
390 → 393 courier-hours per day [sim].

**What breaks first.** Lunch: 12h and 13h go from 0.3-0.4% to 4.5-6.0% late, because we took too many couriers
away. The hour table shows it; in production, late % per hour in the Control Room. Also, this schedule was drawn
knowing the orders it is tested on: the rolling backtest (D2) will give a worse number.

**With ten times more customers.** Moving hours is still the cheapest lever, but 45 couriers become 450: the
evening peak needs real shifts, contracts and an on-call pool (D4), and probably a bonus on busy slots.

---

### D2 · The seasonal naive is our baseline and our fallback; a model must beat it on a rolling backtest

Date and session: 2 Dec, after the PLAN.md feedback (S6 temporal split).

**The decision.** The first forecast is "same store, same weekday, same hour, last week" (seasonal naive). It is
also the fallback when the nightly job fails. A model (gradient-boosted trees on lags, weekday and hour, using
only what is known at 20:00 the evening before) replaces it only if it wins on a rolling backtest: train on weeks
1 to N, replay week N+1 in the simulation, four weeks.

**The options we dropped.** (1) Keep the hand schedule: drawn knowing the test orders, so its 2.4% is not a test.
(2) Ship a model directly, scored on a random split: leaks the future into training, looks better than it is.
(3) A deep model first: more effort, and the literature on this kind of hourly demand favours boosted trees on
lags and calendar features as the strong baseline.

**Our number.** Module 2 tables: WAPE 27.5% (naive) against 20.1% (model), evening 22.0% against 16.5%. At the
same margin (0.6) the naive leaves S1 at 6.4% and S2 at 5.9% late, the model 2.8% and 3.1%. In the product, the
gate runs every night on the last two weeks: the model wins in all 5 groups (S1, S2, S3, lunch, evening).

**What breaks first.** An unusual day (match, strike, rain, holiday): last week's pattern is wrong. Seen in the
daily forecast error per store and hour (OPERATIONS, "What ages").

**With ten times more customers.** Same method, one model across stores with the store as a feature (new stores
borrow from the others), retrained weekly; the backtest runs in the nightly pipeline.

---

### D3 · Orders become couriers with Little's law plus a safety margin

Date and session: 2 Dec.

**The decision.** Couriers needed in an hour = forecast orders per hour x hours per delivery (pick-up, ride out
and back, measured every night from yesterday's deliveries); then a margin for randomness: couriers on duty =
load / u, with the target utilisation u = 0.6 chosen on the backtest so that late stays under 5% everywhere.

**The options we dropped.** (1) A fixed ratio (one courier per N orders): ignores that delivery times change with
the store and the hour. (2) No margin (couriers = load): with random arrivals, a queue forms as soon as couriers
are fully busy, which is exactly today's evening. (3) Erlang C or the square-root staffing rule (load + β√load):
better founded for queues, kept as the next benchmark; a single utilisation knob was simpler to choose on the
backtest and already meets the target.

**Our number.** Hours per delivery, out and back, measured in the simulation: S1 0.35 h, S2 0.39 h, S3 0.34 h.
In the product we used a utilisation target (couriers = load / u) rather than the square-root rule, and chose u
on the backtest: 0.5 is safest (1.4% late) but costs 421 courier-hours; 0.7 is cheapest (307) but the evening
goes to 8.8%; **0.6 meets the 5% target everywhere at 354** (Module 2 table). The square-root rule stays as the
benchmark to try next.

**What breaks first.** A longer delivery time (rain, traffic) raises the load with the same orders: the plan is
short even if the forecast is right. Seen in "wait for a free courier" rising before late % does.

**With ten times more customers.** Switch to the square-root rule: it gets cheaper per order as load grows (the margin grows
as √load), so larger stores need proportionally fewer spare couriers.

---

### D4 · Shifts of 3 to 6 hours, chosen by a set-covering program

Date and session: 2 Dec, after the PLAN.md feedback.

**The decision.** The hourly need of each store becomes shifts of 3 to 6 hours (an assumption on what a courier
contract allows), with the fewest courier-hours that still cover every hour: an integer program (set covering)
solved with scipy's MILP solver (HiGHS), in `packaged_app/planner/shifts.py`.

**The options we dropped.** (1) Publish the hourly curve: nobody works 18:00 to 19:00 alone, a manager cannot
staff it. (2) Two fixed shifts a day (11-17, 17-24): simple, but it puts the lunch need on the whole afternoon and
pays the same idle hours as today. (3) PuLP or OR-Tools: same model, one more dependency; scipy is already there
through scikit-learn.

**Our number.** Whole product table: 362 courier-hours with shifts against 360 for the hourly curve (+2), 89
shifts a day for 3 stores.

**What breaks first.** The rule "3 to 6 hours" is ours, not Popote's: with a minimum of 7 hours, the cost would
rise. Seen in the shift courier-hours moving away from the curve's.

**With ten times more customers.** The program stays tiny (38 possible shifts per store); the real problem becomes who
works which shift (names, contracts, fairness): a staffing module, outside the planner.

---

### D5 · One box, the job and the page together, the history as a shipped snapshot

Date and session: 2 Dec.

**The decision.** The product is one container: the nightly job runs in a thread of the page's process, and the
six weeks of orders are a snapshot file built once from the simulation.

**The options we dropped.** (1) Reuse the course Control Room: its panels would all say "not built yet" (our
service is not one of its services), a confusing demo. (2) The S2 Postgres and pipeline: the real path, but the
shop's database has no six weeks of hourly orders; replaying the simulation gives them in 80 s. (3) A separate
job container: cleaner (it is how we would run it in the cloud, `CLOUD.md`), but one more box on localhost.

**Our number.** Whole product table: the job takes 2.3 s with the snapshot, 80 s without; 245 MB of memory.

**What breaks first.** Two copies of the box would both run the 20:00 job. Seen in two plans published at the same
minute in `/api/runs`.

**With ten times more customers.** Split the job out (a Cloud Run job, scheduled) and read the orders from the
warehouse; the page only reads the published plan.
