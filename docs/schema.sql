-- VayuIndex SQLite Schema Reference (SIH26056 — MOSPI)

CREATE TABLE IF NOT EXISTS routes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_code TEXT NOT NULL UNIQUE,
    origin_code TEXT NOT NULL,
    origin_city TEXT NOT NULL,
    dest_code TEXT NOT NULL,
    dest_city TEXT NOT NULL,
    tier TEXT NOT NULL CHECK (tier IN ('tier1', 'tier2')),
    basket_weight REAL NOT NULL CHECK (basket_weight > 0 AND basket_weight <= 1),
    distance_km INTEGER NOT NULL CHECK (distance_km > 0),
    base_fare_t1 INTEGER NOT NULL CHECK (base_fare_t1 > 0),
    base_fare_t7 INTEGER NOT NULL CHECK (base_fare_t7 > 0),
    base_fare_t30 INTEGER NOT NULL CHECK (base_fare_t30 > 0),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS scrape_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_uuid TEXT NOT NULL UNIQUE,
    mode TEXT NOT NULL CHECK (mode IN ('live', 'replay')),
    trigger_type TEXT NOT NULL CHECK (trigger_type IN ('manual', 'scheduled', 'seed')),
    status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'completed', 'partial', 'failed')),
    source_used TEXT NOT NULL,
    routes_targeted INTEGER NOT NULL DEFAULT 0,
    snapshots_collected INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS price_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id INTEGER NOT NULL REFERENCES routes(id) ON DELETE CASCADE,
    scrape_job_id INTEGER REFERENCES scrape_jobs(id) ON DELETE SET NULL,
    carrier_code TEXT NOT NULL CHECK (carrier_code IN ('6E', 'AI', 'QP', 'SG')),
    carrier_name TEXT NOT NULL,
    booking_window TEXT NOT NULL CHECK (booking_window IN ('T+1', 'T+7', 'T+30')),
    departure_date TEXT NOT NULL,
    observed_date TEXT NOT NULL,
    fare_inr INTEGER NOT NULL CHECK (fare_inr > 0),
    flight_number TEXT NOT NULL,
    stops INTEGER NOT NULL DEFAULT 0,
    source_portal TEXT NOT NULL,
    data_mode TEXT NOT NULL CHECK (data_mode IN ('live', 'replay')),
    scraped_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_snapshots_route_date_win
    ON price_snapshots (route_id, observed_date, booking_window);
CREATE INDEX IF NOT EXISTS idx_snapshots_carrier_date
    ON price_snapshots (carrier_code, observed_date);

CREATE TABLE IF NOT EXISTS cpi_index_daily (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    index_date TEXT NOT NULL,
    scope_type TEXT NOT NULL CHECK (scope_type IN ('national', 'route', 'carrier', 'window')),
    scope_key TEXT NOT NULL,
    booking_window TEXT NOT NULL CHECK (booking_window IN ('ALL', 'T+1', 'T+7', 'T+30')),
    index_value REAL NOT NULL,
    median_fare_inr INTEGER NOT NULL DEFAULT 0,
    mom_pct REAL,
    baseline_pct REAL NOT NULL,
    volatility_score REAL NOT NULL DEFAULT 0.0,
    sample_count INTEGER NOT NULL DEFAULT 0,
    data_mode TEXT NOT NULL CHECK (data_mode IN ('live', 'replay')),
    computed_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (index_date, scope_type, scope_key, booking_window)
);

CREATE INDEX IF NOT EXISTS idx_cpi_daily_lookup
    ON cpi_index_daily (scope_type, scope_key, booking_window, index_date);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_date TEXT NOT NULL,
    route_code TEXT NOT NULL,
    booking_window TEXT NOT NULL CHECK (booking_window IN ('ALL', 'T+1', 'T+7', 'T+30')),
    carrier_code TEXT,
    observed_value REAL NOT NULL,
    rolling_mean_7d REAL NOT NULL,
    rolling_std_7d REAL NOT NULL,
    z_score REAL NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('medium', 'high')),
    reason TEXT NOT NULL,
    is_acknowledged INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_alerts_date_sev
    ON alerts (alert_date, severity);
