# Popote · Courier planner · Group 8

Every evening at 20:00, the operations manager gets tomorrow's couriers on duty for each dark store, hour by hour,
as shifts a manager can staff, from a forecast of orders per store and per hour. Late deliveries go from 11.1% to
2.3% (25% to 4.5% in the evening) with 354 courier-hours a day instead of 390 (rolling backtest, 4 weeks, in the
course simulation).

Members: Ariane Boulet, Coline Renauld, Téo Desquatrevaux, Evaluna Barth.

## Who owns what

Each member owns one part, presents it at the oral and answers the questions on it.

| Part of the oral | Files | Owner |
| --- | --- | --- |
| 1 · Business | `docs/BUSINESS.md` | Coline Renauld |
| 2 · Architecture | `docs/ARCHITECTURE.md` | Ariane Boulet |
| 3 · Operations | `docs/OPERATIONS.md` | Téo Desquatrevaux |
| 4 · To the cloud | `docs/CLOUD.md` | Evaluna Barth |
| The product and the demo | `packaged_app/` and its README | ........ |

`docs/DECISIONS.md` is shared: each member answers for the decisions of their part. `PLAN.md` holds the
one-page business case and the session log. The curveballs are prepared as a group (last slide of the deck).

## Repository

```
PLAN.md                  the business case, one page, then the session log
docs/BUSINESS.md         the pain, the decision, the KPIs, the value line            (Coline)
docs/ARCHITECTURE.md     the functional view, the system view, the detailed architecture (Ariane)
docs/OPERATIONS.md       what we promise and watch, the likeliest failures           (Téo)
docs/CLOUD.md            the provider, what moves, what it costs                     (Evaluna)
docs/DECISIONS.md        our numbers, then one entry per decision                    (shared)
packaged_app/            the product: docker-compose.yml, the planner, the experiments
world/                   copied from the course, unchanged (read by the compose file as ../world)
```

## Run the product

```bash
cd packaged_app
docker compose up -d --build --wait
```

Then open http://localhost:8007. The three things to try are in [`packaged_app/README.md`](packaged_app/README.md).
