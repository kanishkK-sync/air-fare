import { useMemo, useState } from 'react';
import { ArrowUpDown, Search } from 'lucide-react';

function indexTone(idx) {
  if (idx >= 122) return 'bg-[#fff1f2] text-[#b8143a] border-[#b8143a]/20';
  if (idx >= 112) return 'bg-[#fffbeb] text-[#9a5200] border-[#9a5200]/20';
  return 'bg-[#ecfdf5] text-[#0d7a4f] border-[#0d7a4f]/20';
}

function statusBadge(status) {
  if (status === 'surge') {
    return (
      <span className="inline-flex items-center rounded-full bg-[#fff1f2] px-2.5 py-0.5 text-xs font-semibold text-[#b8143a]">
        Surge &gt;2σ
      </span>
    );
  }
  if (status === 'elevated') {
    return (
      <span className="inline-flex items-center rounded-full bg-[#fffbeb] px-2.5 py-0.5 text-xs font-semibold text-[#9a5200]">
        Elevated
      </span>
    );
  }
  return (
    <span className="inline-flex items-center rounded-full bg-[#ecfdf5] px-2.5 py-0.5 text-xs font-semibold text-[#0d7a4f]">
      Normal
    </span>
  );
}

export default function RouteComparisonTable({
  comparison,
  selectedRoute,
  onSelectRoute,
}) {
  const [searchQuery, setSearchQuery] = useState('');
  const [tierFilter, setTierFilter] = useState('all');
  const [sortKey, setSortKey] = useState('basket_weight');
  const [sortDir, setSortDir] = useState('desc');

  const routes = comparison?.routes || [];
  const carriers = comparison?.carriers || [];

  const filteredRoutes = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const list = routes.filter((r) => {
      if (tierFilter !== 'all' && r.tier !== tierFilter) return false;
      if (!q) return true;
      return (
        r.route_code.toLowerCase().includes(q) ||
        r.origin_city.toLowerCase().includes(q) ||
        r.dest_city.toLowerCase().includes(q)
      );
    });
    return [...list].sort((a, b) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      if (typeof av === 'string') {
        return sortDir === 'asc' ? av.localeCompare(bv) : bv.localeCompare(av);
      }
      return sortDir === 'asc' ? av - bv : bv - av;
    });
  }, [routes, searchQuery, tierFilter, sortKey, sortDir]);

  function toggleSort(key) {
    if (sortKey === key) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortKey(key);
      setSortDir('desc');
    }
  }

  return (
    <div className="space-y-4">
      {/* Carrier Breakdown Strip */}
      <section className="glass-card p-5" aria-label="Carrier-level CPI breakdown">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-[#181a1f]">
            Carrier-Level Airfare Index
          </h2>
          <span className="text-xs text-[#555c68]">
            Proxy market-share weighted across all 10 corridors
          </span>
        </div>
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {carriers.map((c) => (
            <div
              key={c.carrier_code}
              className="rounded-xl border border-[#e2e5ea] bg-white/80 p-3.5"
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-[#181a1f]">
                  {c.carrier_name}{' '}
                  <span className="text-xs font-medium text-[#555c68]">({c.carrier_code})</span>
                </span>
                <span className="rounded-full bg-[#f3f4f6] px-2 py-0.5 text-[11px] font-medium text-[#555c68]">
                  wt {(c.proxy_weight * 100).toFixed(0)}%
                </span>
              </div>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="tabular-nums text-xl font-bold text-[#181a1f]">
                  {c.index_value.toFixed(2)}
                </span>
                <span className="tabular-nums text-xs font-medium text-[#555c68]">
                  Median ₹{c.median_fare_inr.toLocaleString('en-IN')}
                </span>
              </div>
              <div className="mt-1 text-xs text-[#555c68] tabular-nums">
                7D Δ: {c.delta_7d_pct >= 0 ? '+' : ''}{c.delta_7d_pct.toFixed(2)}% · Base {c.baseline_pct >= 0 ? '+' : ''}{c.baseline_pct.toFixed(1)}%
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Route Heatmap & Comparison Table */}
      <section className="glass-card p-6" aria-label="Route comparison table">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-base font-semibold text-[#181a1f]">
              Indian Aviation Basket — Route Heatmap &amp; Breakdown
            </h2>
            <p className="text-xs text-[#555c68]">
              Click any route row to inspect its booking-window curves in the chart above
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#555c68]" aria-hidden="true" />
              <input
                type="search"
                aria-label="Search routes by code or city"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search route or city..."
                className="rounded-full border border-[#757d8a]/50 bg-white py-1.5 pl-8 pr-3.5 text-xs text-[#181a1f] placeholder:text-[#555c68] focus:outline-none"
              />
            </div>

            <div className="inline-flex rounded-full border border-[#757d8a]/40 bg-[#f3f4f6] p-0.5" role="group" aria-label="Route tier filter">
              {[
                { id: 'all', label: 'All Tiers' },
                { id: 'tier1', label: 'Tier-1' },
                { id: 'tier2', label: 'Tier-2' },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setTierFilter(t.id)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                    tierFilter === t.id
                      ? 'bg-[#0067d9] text-white shadow-xs'
                      : 'text-[#555c68] hover:text-[#181a1f]'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[#e2e5ea] text-[11px] font-semibold uppercase tracking-wider text-[#555c68]">
                <th className="py-3 pr-3">
                  <button type="button" onClick={() => toggleSort('route_code')} className="inline-flex items-center gap-1 hover:text-[#181a1f]">
                    Route <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-3 py-3">
                  <button type="button" onClick={() => toggleSort('basket_weight')} className="inline-flex items-center gap-1 hover:text-[#181a1f]">
                    Weight <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-3 py-3">
                  <button type="button" onClick={() => toggleSort('index_value')} className="inline-flex items-center gap-1 hover:text-[#181a1f]">
                    CPI Index <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-3 py-3">
                  <button type="button" onClick={() => toggleSort('median_fare_inr')} className="inline-flex items-center gap-1 hover:text-[#181a1f]">
                    Median Fare <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-3 py-3">T+1 / T+7 / T+30 (₹)</th>
                <th className="px-3 py-3">
                  <button type="button" onClick={() => toggleSort('delta_7d_pct')} className="inline-flex items-center gap-1 hover:text-[#181a1f]">
                    7D Trend <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-3 py-3">
                  <button type="button" onClick={() => toggleSort('volatility_score')} className="inline-flex items-center gap-1 hover:text-[#181a1f]">
                    Vol (CV) <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="pl-3 py-3 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#e2e5ea]/80">
              {filteredRoutes.map((r) => {
                const isSelected = selectedRoute === r.route_code;
                return (
                  <tr
                    key={r.route_code}
                    onClick={() => onSelectRoute(isSelected ? 'NATIONAL' : r.route_code)}
                    className={`cursor-pointer transition hover:bg-[#f3f4f6]/70 ${
                      isSelected ? 'bg-[#0067d9]/5' : ''
                    }`}
                  >
                    <td className="py-3 pr-3">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-[#181a1f]">{r.route_code}</span>
                        <span className="rounded bg-[#f3f4f6] px-1.5 py-0.5 text-[10px] font-medium uppercase text-[#555c68]">
                          {r.tier === 'tier1' ? 'T1' : 'T2'}
                        </span>
                      </div>
                      <div className="text-[11px] text-[#555c68]">
                        {r.origin_city} → {r.dest_city}
                      </div>
                    </td>
                    <td className="px-3 py-3 tabular-nums font-medium text-[#555c68]">
                      {(r.basket_weight * 100).toFixed(0)}%
                    </td>
                    <td className="px-3 py-3">
                      <span className={`inline-block rounded-lg border px-2.5 py-1 tabular-nums font-bold ${indexTone(r.index_value)}`}>
                        {r.index_value.toFixed(2)}
                      </span>
                    </td>
                    <td className="px-3 py-3 tabular-nums font-semibold text-[#181a1f]">
                      ₹{r.median_fare_inr.toLocaleString('en-IN')}
                    </td>
                    <td className="px-3 py-3 tabular-nums text-[#555c68]">
                      ₹{r.t1_fare_inr.toLocaleString('en-IN')} · ₹{r.t7_fare_inr.toLocaleString('en-IN')} · ₹{r.t30_fare_inr.toLocaleString('en-IN')}
                    </td>
                    <td className={`px-3 py-3 tabular-nums font-semibold ${r.delta_7d_pct >= 0 ? 'text-[#b8143a]' : 'text-[#0d7a4f]'}`}>
                      {r.delta_7d_pct >= 0 ? '+' : ''}{r.delta_7d_pct.toFixed(2)}%
                    </td>
                    <td className="px-3 py-3 tabular-nums text-[#555c68]">
                      {r.volatility_score.toFixed(2)}%
                    </td>
                    <td className="pl-3 py-3 text-right">
                      {statusBadge(r.surge_status)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {filteredRoutes.length === 0 && (
            <p className="py-6 text-center text-xs text-[#555c68]">
              No routes match "{searchQuery}".
            </p>
          )}
        </div>
      </section>
    </div>
  );
}
