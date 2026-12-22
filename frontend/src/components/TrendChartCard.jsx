import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

const WINDOW_OPTIONS = ['ALL', 'T+1', 'T+7', 'T+30'];
const CARRIER_OPTIONS = [
  { code: 'ALL', label: 'All Carriers' },
  { code: '6E', label: 'IndiGo (6E)' },
  { code: 'AI', label: 'Air India (AI)' },
  { code: 'QP', label: 'Akasa Air (QP)' },
  { code: 'SG', label: 'SpiceJet (SG)' },
];
const DAY_OPTIONS = [14, 30, 45];

export default function TrendChartCard({
  timeseries,
  routesList,
  route,
  windowFilter,
  carrier,
  days,
  onRouteChange,
  onWindowChange,
  onCarrierChange,
  onDaysChange,
}) {
  const data = timeseries?.series || [];

  return (
    <section className="glass-card p-6" aria-label="Interactive CPI trend chart">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h2 className="text-base font-semibold text-[#181a1f]">
            Airfare CPI Trajectory by Booking Window
          </h2>
          <p className="text-xs text-[#555c68]">
            Weighted Jevons + Laspeyres index comparison across T+1 (last-minute), T+7 (short-term), and T+30 (advance) curves
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <label className="flex items-center gap-1.5 text-xs font-medium text-[#555c68]">
            <span>Route</span>
            <select
              aria-label="Filter chart by route"
              value={route}
              onChange={(e) => onRouteChange(e.target.value)}
              className="rounded-lg border border-[#757d8a]/50 bg-white px-2.5 py-1.5 text-xs font-semibold text-[#181a1f]"
            >
              <option value="NATIONAL">National Basket (All 10)</option>
              {routesList.map((r) => (
                <option key={r.route_code} value={r.route_code}>
                  {r.route_code} ({r.origin_city} → {r.dest_city})
                </option>
              ))}
            </select>
          </label>

          <label className="flex items-center gap-1.5 text-xs font-medium text-[#555c68]">
            <span>Carrier</span>
            <select
              aria-label="Filter chart by carrier"
              value={carrier}
              onChange={(e) => onCarrierChange(e.target.value)}
              className="rounded-lg border border-[#757d8a]/50 bg-white px-2.5 py-1.5 text-xs font-semibold text-[#181a1f]"
            >
              {CARRIER_OPTIONS.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.label}
                </option>
              ))}
            </select>
          </label>

          <div className="inline-flex rounded-lg border border-[#757d8a]/40 bg-[#f3f4f6] p-0.5" role="group" aria-label="Booking window filter">
            {WINDOW_OPTIONS.map((w) => (
              <button
                key={w}
                type="button"
                onClick={() => onWindowChange(w)}
                className={`rounded-md px-2.5 py-1 text-xs font-semibold transition ${
                  windowFilter === w
                    ? 'bg-[#0067d9] text-white shadow-xs'
                    : 'text-[#555c68] hover:text-[#181a1f]'
                }`}
              >
                {w}
              </button>
            ))}
          </div>

          <div className="inline-flex rounded-lg border border-[#757d8a]/40 bg-[#f3f4f6] p-0.5" role="group" aria-label="Timeframe days">
            {DAY_OPTIONS.map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => onDaysChange(d)}
                className={`rounded-md px-2.5 py-1 text-xs font-semibold transition ${
                  days === d
                    ? 'bg-[#181a1f] text-white shadow-xs'
                    : 'text-[#555c68] hover:text-[#181a1f]'
                }`}
              >
                {d}D
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="mt-5 h-80 w-full">
        {data.length === 0 ? (
          <div className="flex h-full items-center justify-center text-sm text-[#555c68]">
            Loading index timeseries...
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 10, right: 16, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e5ea" />
              <XAxis
                dataKey="date"
                tick={{ fontSize: 11, fill: '#555c68' }}
                tickFormatter={(val) => val.slice(5)}
                minTickGap={20}
              />
              <YAxis
                domain={['auto', 'auto']}
                tick={{ fontSize: 11, fill: '#555c68' }}
                width={48}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: 'rgba(255,255,255,0.96)',
                  borderRadius: '12px',
                  border: '1px solid #e2e5ea',
                  boxShadow: '0 8px 24px rgba(15,23,42,0.1)',
                  fontSize: '12px',
                }}
                formatter={(value, name) => [`${Number(value).toFixed(2)}`, name]}
                labelFormatter={(label, payload) => {
                  const fare = payload?.[0]?.payload?.median_fare_inr;
                  return fare ? `${label} · Median Fare ₹${fare.toLocaleString('en-IN')}` : label;
                }}
              />
              <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '8px' }} />
              <ReferenceLine
                y={100}
                stroke="#757d8a"
                strokeDasharray="4 4"
                label={{ value: 'Base 100', position: 'insideTopRight', fill: '#555c68', fontSize: 11 }}
              />
              <Line
                type="monotone"
                dataKey="overall_cpi"
                name="Overall CPI"
                stroke="#0067d9"
                strokeWidth={2.8}
                dot={false}
                activeDot={{ r: 5 }}
                opacity={windowFilter === 'ALL' ? 1 : 0.35}
              />
              <Line
                type="monotone"
                dataKey="t1_cpi"
                name="T+1 (Last-Minute)"
                stroke="#b8143a"
                strokeWidth={windowFilter === 'T+1' ? 2.8 : 1.75}
                dot={false}
                opacity={windowFilter === 'ALL' || windowFilter === 'T+1' ? 1 : 0.22}
              />
              <Line
                type="monotone"
                dataKey="t7_cpi"
                name="T+7 (Short-Term)"
                stroke="#9a5200"
                strokeWidth={windowFilter === 'T+7' ? 2.8 : 1.75}
                dot={false}
                opacity={windowFilter === 'ALL' || windowFilter === 'T+7' ? 1 : 0.22}
              />
              <Line
                type="monotone"
                dataKey="t30_cpi"
                name="T+30 (Advance)"
                stroke="#0d7a4f"
                strokeWidth={windowFilter === 'T+30' ? 2.8 : 1.75}
                dot={false}
                opacity={windowFilter === 'ALL' || windowFilter === 'T+30' ? 1 : 0.22}
              />
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>
    </section>
  );
}
