# VayuIndex — System Architecture & CPI Methodology

**Problem Statement:** SIH26056 (Ministry of Statistics and Programme Implementation — MOSPI)  
**Title:** Real-Time Airfare Price Index for India through Automated Web Scraping of Airline & OTA Portals for Augmentation of the Consumer Price Index (CPI)

---

## 1. Tech Stack & Rationale

| Layer | Choice | Rationale |
|---|---|---|
| Frontend | React 18 + Vite 6 + Tailwind CSS v4 + Recharts + Lucide Icons | Fast SPA build, clean GlassyUI light frosted-glass styling, responsive charts, and MIT open-source icons |
| Backend API | Python FastAPI + SQLAlchemy 2.0 + Pydantic v2 + APScheduler | Strict typed schemas, automatic OpenAPI docs, async/sync support, in-process background cron scheduling |
| Database | SQLite (`backend/vayuindex.db`) | Zero-setup single-file relational store with SQLAlchemy ORM; easily portable to PostgreSQL |
| Scraper Engine | Python Playwright + BeautifulSoup4 (+ optional Firecrawl API) | Handles JS-rendered OTA/airline portals with polite rate limiting and deterministic `replay` snapshot fallback |
| E2E & QA | Playwright Test (`@playwright/test`) + `@axe-core/playwright` + Pytest | Verifies statistical math, API contracts, browser UI flows, zero console/5xx errors, and WCAG accessibility |

---

## 2. Tracked Indian Aviation Basket

The basket covers **10 high-density domestic routes** (6 Tier-1 metro trunk routes = 78% weight, 4 Tier-2/regional routes = 22% weight), **4 major Indian scheduled carriers**, and **3 booking windows**.

### 2.1 Route Basket (`routes`)

| Route Code | Corridor | Tier | Basket Weight ($W_r$) | Distance (km) | Base Fare T+1 (₹) | Base Fare T+7 (₹) | Base Fare T+30 (₹) |
|---|---|---|---|---|---|---|---|
| `DEL-BOM` | Delhi → Mumbai | Tier-1 | 0.22 | 1,148 | 8,450 | 5,600 | 4,350 |
| `DEL-BLR` | Delhi → Bengaluru | Tier-1 | 0.15 | 1,740 | 9,800 | 6,450 | 5,100 |
| `BOM-BLR` | Mumbai → Bengaluru | Tier-1 | 0.13 | 842 | 7,100 | 4,650 | 3,650 |
| `DEL-HYD` | Delhi → Hyderabad | Tier-1 | 0.10 | 1,253 | 8,200 | 5,350 | 4,200 |
| `MAA-DEL` | Chennai → Delhi | Tier-1 | 0.09 | 1,757 | 9,600 | 6,300 | 4,950 |
| `CCU-DEL` | Kolkata → Delhi | Tier-1 | 0.09 | 1,305 | 8,500 | 5,550 | 4,400 |
| `BLR-COK` | Bengaluru → Kochi | Tier-2 | 0.06 | 365 | 5,200 | 3,450 | 2,750 |
| `PNQ-DEL` | Pune → Delhi | Tier-2 | 0.06 | 1,173 | 8,300 | 5,400 | 4,300 |
| `HYD-VGA` | Hyderabad → Vijayawada | Tier-2 | 0.05 | 275 | 4,900 | 3,200 | 2,550 |
| `AMD-BOM` | Ahmedabad → Mumbai | Tier-2 | 0.05 | 441 | 4,800 | 3,150 | 2,500 |
| **Total** | **10 Domestic Corridors** | | **1.00** | | | | |

### 2.2 Carrier Basket & Proxy Weights ($v_c$)

| Carrier Code | Airline | Proxy Weight ($v_c$) |
|---|---|---|
| `6E` | IndiGo | 0.58 |
| `AI` | Air India | 0.24 |
| `QP` | Akasa Air | 0.10 |
| `SG` | SpiceJet | 0.08 |

### 2.3 Booking Windows ($\omega_w$)

| Window | Definition | Window Weight ($\omega_w$) |
|---|---|---|
| `T+1` | Next-day departure (urgent / last-minute fare) | 0.20 |
| `T+7` | 7 days prior to departure (short-term travel) | 0.45 |
| `T+30` | 30 days prior to departure (advance planned fare) | 0.35 |

---

## 3. CPI Airfare Index Methodology (Jevons + Laspeyres)

Base Period Index = **100.0**.

### 3.1 Elementary Aggregate: Weighted Jevons Index ($I_{r,w,t}$)
For each route $r$ and booking window $w$ on observation date $t$, let $C_{r,w,t}$ be the set of carriers with valid fare observations. Each carrier's representative fare $P_{r,w,c,t}$ (median non-stop economy fare in INR) is expressed as a price relative against its fixed base-period fare $P_{r,w,c,0}$:

$$I_{r,w,t} = 100.0 \times \prod_{c \in C_{r,w,t}} \left( \frac{P_{r,w,c,t}}{P_{r,w,c,0}} \right)^{\tilde{v}_c}, \qquad \tilde{v}_c = \frac{v_c}{\sum_{k \in C_{r,w,t}} v_k}$$

Using the geometric mean (Jevons index) at the elementary level prevents upward drift from extreme fare outliers and satisfies time-reversal and transitivity properties recommended by the ILO/IMF/UN CPI Manual.

### 3.2 Route-Level & National Index: Laspeyres Aggregation
1. **Route-Level Index ($I_{r,t}$):**
   $$I_{r,t} = \sum_{w \in \{T+1, T+7, T+30\}} \tilde{\omega}_w \cdot I_{r,w,t}$$
2. **National Airfare CPI ($I_t$):**
   $$I_t = \sum_{r \in R} \tilde{W}_r \cdot I_{r,t}$$
3. **Carrier-Level Index ($I_{c,t}$):**
   Weighted across all routes and windows where carrier $c$ has active observations:
   $$I_{c,t} = \sum_{r \in R} \tilde{W}_r \sum_{w} \tilde{\omega}_w \cdot \left(100.0 \times \frac{P_{r,w,c,t}}{P_{r,w,c,0}}\right)$$
4. **Booking-Window Index ($I_{w,t}$):**
   $$I_{w,t} = \sum_{r \in R} \tilde{W}_r \cdot I_{r,w,t}$$

### 3.3 Volatility, Deltas & Anomaly Detection
- **24h / DoD % Change:** $\left(\frac{I_t}{I_{t-1}} - 1\right) \times 100$
- **7-Day Trend %:** $\left(\frac{I_t}{I_{t-7}} - 1\right) \times 100$
- **MoM % Change (30-day):** $\left(\frac{I_t}{I_{t-30}} - 1\right) \times 100$
- **Baseline % Change:** $I_t - 100.0$
- **Volatility Score:** 7-day rolling Coefficient of Variation ($\text{CV}_{7d} = \frac{\sigma_{7d}}{\mu_{7d}} \times 100$) of the index series.
- **Surge / Anomaly Detection ($>2\sigma$ Rule):**
  For each route × window index $x_t$ (and route-level index), compute the trailing 7-day mean $\mu_{7d}$ and sample standard deviation $\sigma_{7d}$ over $[t-7, t-1]$ (excluding $t$):
  $$z_t = \frac{x_t - \mu_{7d}}{\max(\sigma_{7d}, \epsilon)}$$
  - $z_t > 3.0 \implies$ `high` severity surge alert
  - $2.0 < z_t \le 3.0 \implies$ `medium` severity surge alert

---

## 4. Database Schema (`docs/schema.sql`)

Five core tables with explicit foreign keys, check constraints, and query indexes:
1. `routes` — Basket metadata, weights, and base-period fares by booking window.
2. `price_snapshots` — Raw scraped economy fares per route, carrier, window, source portal, and `data_mode` (`live` | `replay`).
3. `cpi_index_daily` — Computed daily indices (`national`, `route`, `carrier`, `window`), median fare, MoM %, baseline %, and volatility score.
4. `scrape_jobs` — Audit trail of manual, scheduled, and seed scrape runs (`queued` | `running` | `completed` | `partial` | `failed`).
5. `alerts` — Detected $>2\sigma$ fare spikes and festival/capacity surges with z-score and rolling baseline stats.

---

## 5. API Contract (`backend/`)

| Method & Path | Description | Query / Body | Response |
|---|---|---|---|
| `GET /api/health` | Service & scheduler health check | — | `{ status, scheduler_running, db_ok }` |
| `GET /api/index/summary` | Current National Airfare CPI, 24h/7d/MoM deltas, top surging routes, most volatile route, `data_mode` (`LIVE` / `CACHED SNAPSHOT`), last scrape timestamp | — | `IndexSummaryResponse` |
| `GET /api/index/timeseries` | Historical index & median fare series by scope & booking window | `route`, `window`, `carrier`, `days` | `TimeseriesResponse` |
| `GET /api/routes/comparison` | Route-wise and carrier-wise breakdown table | `window`, `carrier`, `search` | `RoutesComparisonResponse` |
| `GET /api/anomalies` | Active & historical $>2\sigma$ fare spikes / festival surges | `limit`, `severity` | `AnomaliesResponse` |
| `GET /api/scrape/jobs` | Recent scrape job audit logs | `limit` | `ScrapeJobsResponse` |
| `POST /api/scrape/trigger` | Triggers an on-demand scrape (`live` or `replay`) and recomputes CPI | `{ mode: "live" \| "replay" }` | `ScrapeJobOut` |
| `GET /api/export/cpi-csv` | Downloads MOSPI-ready CPI augmentation CSV report | `days`, `scope_type` | `text/csv` attachment |

---

## 6. Operational Guardrails & Risks

1. **OTA Anti-Bot & Rate Limits:** Live OTA portals frequently deploy Akamai/Cloudflare bot walls. The scraper enforces polite jitter delays (`1.5s–3.5s`), rotating user-agents, optional Firecrawl extraction (`FIRECRAWL_API_KEY`), and deterministic automatic fallback to timestamped snapshots in `scraper/snapshots/`—always surfacing the true source badge (`LIVE` vs `CACHED SNAPSHOT`) in the API and UI.
2. **Timezone Consistency:** All database timestamps are stored in UTC ISO-8601; Indian Standard Time (`Asia/Kolkata`, UTC+05:30) is used for observation date bucketing (`observed_date`) and UI display.
3. **Zero-Variance Guard:** During flat-fare periods ($\sigma_{7d} \approx 0$), anomaly detection enforces a minimum floor ($\epsilon = 0.5$ index points) so minor ₹50 rounding fluctuations do not trigger false `>2σ` alerts.
