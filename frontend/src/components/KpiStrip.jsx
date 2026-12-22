import { Activity, AlertTriangle, Clock, TrendingDown, TrendingUp } from 'lucide-react';

function formatIstTimestamp(iso) {
  if (!iso) return '—';
  try {
    return new Intl.DateTimeFormat('en-IN', {
      dateStyle: 'medium',
      timeStyle: 'short',
      timeZone: 'Asia/Kolkata',
    }).format(new Date(iso)) + ' IST';
  } catch {
    return iso;
  }
}

export default function KpiStrip({ summary }) {
  if (!summary) return null;

  const isUp7d = summary.delta_7d_pct >= 0;
  const isUp24h = summary.delta_24h_pct >= 0;
  const isLive = summary.data_mode === 'LIVE';

  return (
    <section aria-label="Key airfare CPI indicators" className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {/* KPI 1: National Airfare CPI */}
      <article className="glass-card p-5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#555c68]">
            National Airfare CPI
          </span>
          <span className="rounded-full bg-[#f3f4f6] px-2 py-0.5 text-[11px] font-medium text-[#555c68]">
            {summary.base_period}
          </span>
        </div>
        <div className="mt-3 flex items-baseline gap-2.5">
          <span data-testid="national-cpi-value" className="tabular-nums text-3xl font-bold tracking-tight text-[#181a1f]">
            {summary.national_cpi.toFixed(2)}
          </span>
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold ${
              isUp24h ? 'bg-[#fff1f2] text-[#b8143a]' : 'bg-[#ecfdf5] text-[#0d7a4f]'
            }`}
          >
            {isUp24h ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
            {isUp24h ? '+' : ''}{summary.delta_24h_pct.toFixed(2)}% 24h
          </span>
        </div>
        <p className="mt-2 text-xs text-[#555c68]">
          vs Base Period:{' '}
          <span className="tabular-nums font-semibold text-[#181a1f]">
            {summary.baseline_pct >= 0 ? '+' : ''}{summary.baseline_pct.toFixed(2)}%
          </span>
          {summary.delta_mom_pct !== null && (
            <> · MoM: <span className="tabular-nums font-semibold text-[#181a1f]">{summary.delta_mom_pct >= 0 ? '+' : ''}{summary.delta_mom_pct.toFixed(2)}%</span></>
          )}
        </p>
      </article>

      {/* KPI 2: 7-Day Trend */}
      <article className="glass-card p-5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#555c68]">
            7-Day CPI Trend
          </span>
          <Activity className="h-4 w-4 text-[#0052b3]" aria-hidden="true" />
        </div>
        <div className="mt-3 flex items-baseline gap-2">
          <span
            className={`tabular-nums text-3xl font-bold tracking-tight ${
              isUp7d ? 'text-[#b8143a]' : 'text-[#0d7a4f]'
            }`}
          >
            {isUp7d ? '+' : ''}{summary.delta_7d_pct.toFixed(2)}%
          </span>
        </div>
        <p className="mt-2 text-xs text-[#555c68]">
          Top surging:{' '}
          <span className="font-semibold text-[#181a1f]">
            {summary.top_surging_routes?.[0]?.route_code || '—'}
          </span>{' '}
          ({summary.top_surging_routes?.[0]?.delta_7d_pct >= 0 ? '+' : ''}
          {summary.top_surging_routes?.[0]?.delta_7d_pct?.toFixed(1) ?? '0.0'}%)
        </p>
      </article>

      {/* KPI 3: Most Volatile Route */}
      <article className="glass-card p-5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#555c68]">
            Most Volatile Route
          </span>
          <AlertTriangle className="h-4 w-4 text-[#9a5200]" aria-hidden="true" />
        </div>
        <div className="mt-3 flex items-baseline gap-2.5">
          <span className="text-2xl font-bold tracking-tight text-[#181a1f]">
            {summary.most_volatile_route?.route_code || '—'}
          </span>
          <span className="rounded-full bg-[#fffbeb] px-2 py-0.5 text-xs font-semibold text-[#9a5200]">
            CV {summary.most_volatile_route?.volatility_score?.toFixed(2) ?? '0.00'}%
          </span>
        </div>
        <p className="mt-2 text-xs text-[#555c68]">
          {summary.most_volatile_route
            ? `${summary.most_volatile_route.origin_city} → ${summary.most_volatile_route.dest_city} · Index ${summary.most_volatile_route.index_value.toFixed(1)}`
            : 'No volatility data'}
        </p>
      </article>

      {/* KPI 4: Freshness & Coverage */}
      <article className="glass-card p-5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#555c68]">
            Pipeline Freshness
          </span>
          <Clock className="h-4 w-4 text-[#555c68]" aria-hidden="true" />
        </div>
        <div className="mt-3 flex items-center gap-2">
          <span
            className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
              isLive ? 'bg-[#ecfdf5] text-[#0d7a4f]' : 'bg-[#fffbeb] text-[#9a5200]'
            }`}
          >
            {summary.data_mode}
          </span>
          <span className="tabular-nums text-xs font-semibold text-[#181a1f]">
            {summary.active_anomalies_count} surge alerts
          </span>
        </div>
        <p className="mt-2 text-xs text-[#555c68] truncate" title={formatIstTimestamp(summary.last_scrape_at)}>
          {formatIstTimestamp(summary.last_scrape_at)}
        </p>
        <p className="mt-0.5 text-[11px] text-[#555c68] tabular-nums">
          {summary.total_snapshots.toLocaleString('en-IN')} fare quotes archived
        </p>
      </article>
    </section>
  );
}
