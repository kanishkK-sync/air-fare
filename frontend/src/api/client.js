/** API client for VayuIndex FastAPI backend */

const API_ORIGIN = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '');
const API_BASE = `${API_ORIGIN}/api`;

async function requestJson(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(`API ${res.status}: ${detail}`);
  }
  return res.json();
}

export function fetchIndexSummary() {
  return requestJson('/index/summary');
}

export function fetchTimeseries({ route = 'NATIONAL', window = 'ALL', carrier = 'ALL', days = 30 }) {
  const params = new URLSearchParams({
    route,
    window,
    carrier,
    days: String(days),
  });
  return requestJson(`/index/timeseries?${params.toString()}`);
}

export function fetchRoutesComparison({ window = 'ALL', carrier = 'ALL', search = '' } = {}) {
  const params = new URLSearchParams({ window, carrier, search });
  return requestJson(`/routes/comparison?${params.toString()}`);
}

export function fetchAnomalies({ limit = 20, severity = 'all' } = {}) {
  const params = new URLSearchParams({ limit: String(limit), severity });
  return requestJson(`/anomalies?${params.toString()}`);
}

export function fetchScrapeJobs(limit = 10) {
  return requestJson(`/scrape/jobs?limit=${limit}`);
}

export function triggerScrapeJob(mode = 'replay') {
  return requestJson('/scrape/trigger', {
    method: 'POST',
    body: JSON.stringify({ mode }),
  });
}

export function getExportCsvUrl(days = 30) {
  return `${API_BASE}/export/cpi-csv?days=${days}`;
}

export function fetchValidationBacktest(days = 30) {
  return requestJson(`/validation/backtest?days=${days}`);
}

export function fetchMapCorridors() {
  return requestJson('/map/corridors');
}

export function simulateCpiImpact({ airfareShockPct, airfareWeightPct = 0.45 }) {
  return requestJson('/simulator/cpi-impact', {
    method: 'POST',
    body: JSON.stringify({
      airfare_shock_pct: airfareShockPct,
      airfare_weight_pct: airfareWeightPct,
    }),
  });
}

export function askBriefingCopilot(question) {
  return requestJson('/copilot/ask', {
    method: 'POST',
    body: JSON.stringify({ question }),
  });
}

export function getBriefingPdfUrl() {
  return `${API_BASE}/export/briefing-pdf`;
}
