# Cloud plan

Owner: Evaluna Barth   Cloud provider: Google Cloud, region europe-west1 (Belgium)

We don't deploy anything: this is the plan we would follow. The curveball: "Your CTO wants Popote in the cloud next
month with 300 EUR a month. What runs where, what stays off, what is public and what is private?"

Short answer: the planner costs **about 1 EUR a month**, because it works once a night for a couple of minutes and
its page is opened a few times a day. It fits in 300 EUR many times over; the money that matters is the
courier-hours (`BUSINESS.md`), not the cloud.

## Box by box

| Box | Managed service or run by us | Which service | Scale to zero or always on | Public or private | Cost per month |
| --- | --- | --- | --- | --- | --- |
| Nightly job (ingest, tests, forecast, couriers, shifts, check, publish) | managed | Cloud Run **job** (1 vCPU, 1 GiB) | runs only when called | private (no URL) | 0 EUR: about 31 runs x 2 min = 3,720 vCPU-s, inside the monthly free tier |
| Schedule at 20:00 | managed | Cloud Scheduler | — | private | 0 EUR: one job, inside the free jobs |
| Planner page and API | managed | Cloud Run **service** (1 vCPU, 512 MiB), request-based billing | scale to zero, max 2 instances | public URL, behind sign-in (IAP) | 0 EUR: a few hundred requests a month, inside the free tier |
| Published plans and history | managed | Cloud Storage bucket, Standard | — | private | well under 1 EUR: a few MB |
| Orders | already exists | Popote's Postgres (Cloud SQL), read only | always on (not ours) | private IP | not ours: we add one small query a night |
| Alerts | managed | Cloud Monitoring + Logging | — | — | 0 EUR at this volume |

Why managed: one person in operations, no one on call for servers. Running our own VM would cost about the same
money but someone would have to patch it; Cloud Run gives us logs, retries and scale to zero for free. What we
lose: a cold start, and less control on the runtime (fine for a job that runs once a night).

## The network

- **The one public front door:** the Cloud Run URL of the planner page, behind Identity-Aware Proxy: only Popote
  Google accounts in the "operations" group may open it.
- **Private:** the job has no URL. It reaches Postgres on its private IP (Serverless VPC Access) with its own
  service account, allowed only `SELECT` on the orders table. The bucket is readable by the page's service
  account and writable by the job's, nobody else.

```
 internet ──> [IAP: operations group] ──> planner page (Cloud Run service) ──reads──> bucket (plans)
                                                                                         ^
 Cloud Scheduler 20:00 ──> nightly job (Cloud Run job, no URL) ──writes─────────────────┘
                                    └──private IP, SELECT only──> Postgres (orders, Popote's)
```

## Scale to zero, cold starts

- **May sleep:** the page (opened a few times a day) and the job (exists only while it runs).
- **What the first person waits for:** the manager opening the page after a sleep waits for a cold start, a few
  seconds; the plan itself is already computed and stored. Acceptable at 20:00.
- **Must stay on:** nothing. Keeping the page warm (minimum one instance, 1 vCPU and 512 MiB) would cost about
  10 USD a month (2.6 million seconds a month x 0.0000025 USD idle rate, for the vCPU and for half a GiB) for a
  few seconds saved once a day: not worth it.

## The cost

Prices read on 2 Dec 2026 on Google Cloud's pricing pages, europe-west1 (Tier 1):

| Item | Price | Source |
| --- | --- | --- |
| Cloud Run jobs and instance-based services | 0.000018 USD per vCPU-second, 0.000002 USD per GiB-second; free each month: 240,000 vCPU-s and 450,000 GiB-s | cloud.google.com/run/pricing |
| Cloud Run services, request-based | 0.000024 USD per vCPU-second, 0.0000025 USD per GiB-second (active time); 0.0000025 USD for both when idle (minimum instances only); 2 million requests free | cloud.google.com/run/pricing |
| Cloud Scheduler | 0.10 USD per job per 31 days; 3 jobs free per billing account | cloud.google.com/scheduler/pricing |
| Cloud Storage, Standard, europe-west1 | about 0.02 USD per GiB per month (no Always Free in europe-west1) | cloud.google.com/storage/pricing |

- **Total:** about 0 to 1 EUR a month; the biggest line is the bucket (cents). Even without the free tier, the job
  would cost about 3,720 x (0.000018 + 0.000002) = 0.07 USD a month.
- **What stops the bill:** maximum 2 instances on the page, a job timeout of 10 minutes and no retries beyond 1,
  and the IAP sign-in (nobody outside Popote can make requests). **What only warns:** a budget alert at 10 EUR.
- **If the 300 EUR were tight**, nothing in this product would go first: it is the cheapest box of Popote.

## What we would watch

1. Late deliveries per store and per hour (the business metric): alert if any store is above 5% two evenings in a
   row.
2. The nightly job: alert if no plan is published by 19:45, or if the plan source is "fallback".
3. Forecast error per store (yesterday's forecast vs yesterday's orders): alert if above the bar three days in a
   row (then retrain or fall back to the naive).

**If the bill doubled:** look at the Cloud Run requests first (someone calling the page in a loop, or a job
retrying all night), then set the instance and retry limits lower.
