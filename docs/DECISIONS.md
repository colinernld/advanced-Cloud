# Decisions

Owner: ........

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

### Module 2: ........

| What we measured | Before | After | Where and how | Date |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

What surprised us: ........

### The whole product

| What we measured | Value | Where and how | Date |
| --- | --- | --- | --- |
| memory of all boxes at rest (`docker stats`) |  |  |  |
| one request end to end (the main one of your product) |  |  |  |
| under a surge (Control Room Traffic panel, x5 or x20) |  |  |  |

Which box is the first to suffer, and how did you see it? ........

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

**Our number.** To fill from the backtest: one table, flat / naive / model / hand, with late % overall, lunch,
evening, per store, and courier-hours. Expected: worse than 2.4%.

**What breaks first.** An unusual day (match, strike, rain, holiday): last week's pattern is wrong. Seen in the
daily forecast error per store and hour (OPERATIONS, "What ages").

**With ten times more customers.** Same method, one model across stores with the store as a feature (new stores
borrow from the others), retrained weekly; the backtest runs in the nightly pipeline.

---

### D3 · Orders become couriers with Little's law plus a safety margin

Date and session: 2 Dec.

**The decision.** Couriers needed in an hour = forecast orders per hour x hours per delivery (pick-up, ride out
and back, measured every night from yesterday's deliveries), plus a margin for randomness: the square-root
staffing rule, couriers = load + β x √load, with β chosen on the backtest so that late stays under 5%.

**The options we dropped.** (1) A fixed ratio (one courier per N orders): ignores that delivery times change with
the store and the hour. (2) No margin (couriers = load): with random arrivals, a queue forms as soon as couriers
are fully busy, which is exactly today's evening. (3) Erlang C exactly: more precise, kept as a benchmark to
compare with the square-root rule in the simulation.

**Our number.** At 20h today, 10 couriers per store and 10.6 min of wait [sim] mean the load is close to or above
10 couriers: that is where the margin is missing. To measure: hours per delivery per store and hour in the
simulation, then check that load + margin gives under 5% late on the backtest.

**What breaks first.** A longer delivery time (rain, traffic) raises the load with the same orders: the plan is
short even if the forecast is right. Seen in "wait for a free courier" rising before late % does.

**With ten times more customers.** The square-root rule gets cheaper per order as load grows (the margin grows
as √load), so larger stores need proportionally fewer spare couriers.

---

### D4 · (to come) From an hourly need to shifts a manager can staff

Shifts of 3 to 6 hours (assumption) covering the hourly need at minimum courier-hours: a small set-covering
program (PuLP or OR-Tools). It will cost more than the hourly curve; the extra courier-hours go into
BUSINESS.md, "The value line".
