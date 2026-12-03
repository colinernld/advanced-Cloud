# Business case

Owner: Coline Renauld

Steps 1 and 2 of the method. Two sources of numbers, never mixed: **[sim]** is the course simulation
(`world/sim.py`, run by `packaged_app/experiments/courier_schedule_test.py`, 8 days x 5 seeds, about 21,000
orders per schedule); **[hist]** is the order history (`world/data/customers.json`, 33,364 orders, run by
`packaged_app/experiments/complaints_vs_late.py`); **[sim, backtest]** is the rolling backtest in the simulation
(`packaged_app/experiments/courier_backtest.py`, 4 weeks, 3 seeds). Details and dates: `docs/DECISIONS.md`, "Our
numbers".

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
  **393 courier-hours instead of 390** [sim]. It breaks guardrail 1 at lunch (12:00 4.5%, 13:00 6.0%). And it is
  not a test: we drew that schedule knowing the orders it is tested on.
- **The honest test, done (2 Dec):** a **rolling backtest** (S6 temporal split) in the simulation: plan each of
  4 weeks using only the weeks before it, replay that week, 3 seeds, 561 orders a day [sim, backtest]:

| Schedule | Late | Lunch | Evening | S1 | S2 | S3 | Courier-hours/day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Today, flat | 11.1% | 0.3% | 24.9% | 3.8% | 12.2% | 15.4% | 390 |
| Hand schedule | 2.7% | **6.3%** | 3.0% | 3.0% | 4.1% | 1.3% | 393 |
| Seasonal naive, utilisation 0.6 | 4.5% | 1.6% | 6.6% | **6.4%** | **5.9%** | 2.1% | 353 |
| **Model, utilisation 0.6 (what we ship)** | **2.3%** | **0.3%** | **4.5%** | **2.8%** | **3.1%** | **1.2%** | **354** |

  The model meets the target and both guardrails: under 5% overall, in the evening and in every store, lunch as
  good as today, and **fewer courier-hours than today**. The hand schedule breaks lunch; the naive breaks S1 and S2.
- **The gate, set in advance:** a forecast model ships only if it beats the *seasonal naive* (same day and hour
  last week) on every store, at lunch and in the evening. On the backtest its error is 20.1% against 27.5% (WAPE;
  evening 16.5% against 22.0%); the product checks the gate again every night on the last two weeks.
- **With real shifts** (3 to 6 hours, D4), the product's plan for tomorrow: 11.6% → 1.9% late, 26.1% → 3.7% in
  the evening, **362 courier-hours** instead of 390 [sim, product page]. Shifts cost only 2 hours more than the
  hourly curve (360).
- **In production:** a held-out comparison. One store keeps the flat schedule for two weeks while the two others
  use the plan; then swap. Same weeks, same weather, so the difference is the plan.

## The value line

In words: **courier-hours saved x cost of an hour + complaints avoided x cost of a complaint + customers kept x
value of a customer.**

The surprise of the backtest: being on time does **not** cost more hours. Today's flat rule wastes couriers in
the afternoon (0.0-0.1% late at 15:00-16:00 [sim]) and misses them in the evening; the plan moves them, and the
forecast lets it cut where orders are low.

| Assumption | Value | Source |
| --- | --- | --- |
| Orders per day, 3 stores | 561 | [sim, backtest] |
| Courier-hours per day | 390 today → 354 (hourly curve) → about 362 with shifts | [sim, backtest] and product page; we use **28 saved** |
| Late deliveries avoided per day | 49.5 (11.1% → 2.3%) | [sim, backtest] |
| Complaints avoided per late delivery avoided | 0.112 (12.6% − 1.4%) | [hist] |
| Complaints avoided per day | 5.5 | 49.5 x 0.112 |
| Cost of a courier-hour | 16 EUR | assumed: French minimum wage 12.31 EUR gross per hour since 1 June 2026 (service-public.gouv.fr / info.gouv.fr, read 2 Dec 2026), plus about 30% employer charges (assumed) |
| Cost of a complaint | 8 EUR (a voucher) | assumed: the course template's coupon example; we have no Popote data |
| Average basket | 34.3 EUR | [hist] |

- **Per day:** 28 h x 16 EUR = 448 EUR of courier-hours saved, plus 5.5 x 8 EUR = 44 EUR of complaints: **about
  490 EUR a day, about 15,000 EUR a month** for 3 stores. Not counted: customers kept (no churn number per late
  delivery yet), which only adds.
- **Its cost:** the cloud is about 1 EUR a month (`CLOUD.md`); the real cost is change: evening shifts instead of
  all-day ones, agreed with the couriers.
- **Wrong by half:** halve the hours saved (14 h: 224 EUR) and halve the complaints avoided (22 EUR): still
  **about 250 EUR a day**. Even with **zero** hours saved, it pays on complaints alone, because it costs nothing
  extra. What would break it: if the simulation's evening is wrong (real couriers slower, real peaks sharper),
  the plan would need more couriers. That is what the held-out store tests first.
- **Careful:** these are simulation numbers. The order of magnitude (fewer late, about the same hours) is what we
  defend; the euros depend on two assumptions we could not measure (the hour, the complaint).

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
