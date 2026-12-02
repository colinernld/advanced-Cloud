# Business case

Owner: ........

Steps 1 and 2 of the method. Two sources of numbers, never mixed: **[sim]** is the course simulation
(`world/sim.py`, run by `packaged_app/experiments/courier_schedule_test.py`, 8 days x 5 seeds, about 21,000
orders per schedule); **[hist]** is the order history (`world/data/customers.json`, 33,364 orders, run by
`packaged_app/experiments/complaints_vs_late.py`). Details and dates: `docs/DECISIONS.md`, "Our numbers".

## The pain

- **Who has it:** customers in the evening, and the operations manager who staffs the dark stores. Today every
  store has 10 couriers on duty all day, whatever the hour.
- **What happens:** between 18:00 and 21:00 orders wait for a free courier (10.6 min on average at 20:00 [sim]).
  **13.2% of deliveries are late overall, 27.5% between 18:00 and 21:00, 40% at 20:00** [sim]. At lunch,
  almost nobody is late (0.3% at 12:00 [sim]): couriers are idle in the afternoon and missing in the evening.
- **The big store suffers most:** same 10 couriers, S3 is late 18.9% of the time, S1 4.8% [sim].
- **What it costs Popote:**
  - Complaints: late deliveries are the first cause of complaints, 686 of 1,112 (62%) [hist]. A late order ends
    in a complaint **12.6%** of the time (about 1 in 8), an on-time order **1.4%** (about 1 in 70) [hist].
  - Customers: a late delivery puts a customer at risk of leaving (lab 1: Inès, a good customer, flagged "at
    risk" by the churn model after one delivery 28 minutes late and a complaint).
- **Late is measured against the promise.** In the history we count late as *delivered after the promised
  time* (`took > promised`, which is 30 min there). In the simulation the promise is 30 min, so "over 30 min"
  is the same thing. One definition everywhere.

## The decision our product changes

- **The decision:** how many couriers are on duty in each dark store, hour by hour, for tomorrow.
- **Who makes it, how often:** the operations manager, every evening for the next day, published at 20:00.
- **Today (our baseline):** a flat rule, 10 couriers per store from 11:00 to 23:00. Nobody looks at the hour.
- **With our product:** a forecast of orders per store and per hour, turned into couriers needed (Little's law
  plus a safety margin, see D3), then into shifts a manager can staff. If the forecast is missing or late, the
  schedule of the same day last week goes out, flagged.

## How we'll know it works

| | What | Today | Target |
| --- | --- | --- | --- |
| Business metric | share of deliveries later than promised | 13.2% (27.5% from 18:00 to 21:00) [sim] | under 5%, also in the evening, in every store |
| Guardrail 1 | late % in every hour and every store, never clearly worse than today | lunch 0.3-0.4% [sim] | no hour above 5% |
| Guardrail 2 | courier-hours paid per day (3 stores) | 390 [sim schedule] | at most +10% (429) |

- **Our first test (hand schedule):** 13.2% to **2.4%** late, 27.5% to **2.9%** in the evening, with
  **393 courier-hours instead of 390** [sim]. It breaks guardrail 1 at lunch (12:00 4.5%, 13:00 6.0%).
- **Why the 2.4% is not proof yet.** We drew that schedule knowing the orders it is tested on. The honest test is
  a **rolling backtest** (S6 temporal split): plan week N+1 with only weeks 1 to N, replay week N+1 in the
  simulation, roll over four weeks. We expect worse than 2.4%.
- **The gate, set in advance:** a forecast model ships only if it beats the *seasonal naive* (same day and hour
  last week) on every store, at lunch and in the evening, on that backtest. Otherwise the naive ships.
- **In production:** a held-out comparison. One store keeps the flat schedule for two weeks while the two others
  use the plan; then swap. Same weeks, same weather, so the difference is the plan.

## The value line

In words: **complaints avoided x cost of a complaint + customers kept x value of a customer − extra
courier-hours x cost of an hour.**

The surprise: our first schedule **does not buy more hours, it moves them**. 30 couriers x 13 hours = 390
courier-hours today; 21 couriers x 8 hours + 45 x 5 hours = 393 with ours (+0.8%). Being on time does not cost
40% more here; it costs 3 hours a day.

| Assumption | Value | Source |
| --- | --- | --- |
| Orders per day, 3 stores | about 525 | [sim] 21,000 orders / 40 simulated days |
| Late deliveries avoided per day | about 57 (13.2% → 2.4%) | [sim], hand schedule; backtest will lower it |
| Complaints avoided per late delivery avoided | 0.112 (12.6% − 1.4%) | [hist] |
| Complaints avoided per day | about 6.4 | 57 x 0.112 |
| Cost of a complaint | 8 EUR (a voucher) | assumed: the course template's coupon example; we have no Popote data |
| Cost of a courier-hour | 16 EUR | assumed: French minimum wage 12.31 EUR gross per hour since 1 June 2026 (service-public.gouv.fr / info.gouv.fr, read 2 Dec 2026), plus about 30% employer charges (assumed) |
| Extra courier-hours per day | 3 (hourly curve) | [sim] schedules; **shifts will add more**, see below |
| Average basket | 34.3 EUR | [hist] |

- **Per day, complaints only:** 6.4 x 8 EUR = 51 EUR saved, against 3 h x 16 EUR = 48 EUR spent. Roughly even
  on complaints alone. **The money is in the customers kept** (not counted: we have no churn number per late
  delivery yet; one customer kept a month is several baskets at 34.3 EUR).
- **Shifts cost more than the curve.** Nobody works 18:00 to 19:00 alone. Shifts of 3 to 6 hours (assumption)
  cover the evening peak but leave people on duty before and after it. The extra courier-hours of the shift plan
  replace the "3" above; to be computed by the shift step (D4, set covering).
- **Wrong by half:** halve the late deliveries avoided (the backtest may give 6-7% instead of 2.4%): 3.2
  complaints a day, 26 EUR, against 48 EUR. **It does not pay on complaints alone.** It pays only if late
  deliveries make customers leave. What we would need to prove first: the share of customers who stop ordering
  after a late delivery, against after an on-time one ([hist], same script, one more line).

## Risks

- **Personal data:** the planner needs only counts of orders per store and per hour, no names, no addresses.
  Courier names appear only in the staffing step, seen by the store manager.
- **Fairness, customers:** the plan must not buy the evening with the lunch (guardrail 1, checked per store and
  per hour). A store with fewer orders (S1) must not get a worse service.
- **Fairness, couriers:** moving hours to the evening means more evening shifts. Who gets them, and how often,
  is a staffing rule to agree with the couriers, not something the model decides.
- **If the forecast is wrong:** too low, the evening is late again (customers see it); too high, couriers are paid
  to wait (Popote sees it). We plan at a high quantile of the forecast (or the median plus an on-call pool), and a
  forecast three times the usual is stopped by a data test before anyone is called in (OPERATIONS, failure 3).
