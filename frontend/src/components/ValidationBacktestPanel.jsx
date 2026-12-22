import { useEffect, useState } from 'react';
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
import { CheckCircle2, Sliders } from 'lucide-react';
import { simulateCpiImpact } from '../api/client';

const SHOCK_PRESETS = [
  { label: 'Diwali Rush +25%', shock: 25 },
  { label: 'ATF Fuel Spike +15%', shock: 15 },
  { label: 'Off-Season Dip -10%', shock: -10 },
];

export default function ValidationBacktestPanel({
  backtest,
  backtestDays,
  onBacktestDaysChange,
  currentNationalCpi,
}) {
  const [shockPct, setShockPct] = useState(15);
  const [weightPct, setWeightPct] = useState(0.45);
  const [simResult, setSimResult] = useState(null);

  useEffect(() => {
    let cancelled = false;
    async function runSim() {
      try {
        const res = await simulateCpiImpact({
          airfareShockPct: shockPct,
          airfareWeightPct: weightPct,
        });
        if (!cancelled) setSimResult(res);
      } catch {
        // Fallback deterministic calculation if API call is in flight
        if (!cancelled && currentNationalCpi) {
          setSimResult({
            current_airfare_cpi: currentNationalCpi,
            projected_airfare_cpi: Number((currentNationalCpi * (1 + shockPct / 100)).toFixed(2)),
            transport_cpi_delta_bps: Number((shockPct * Math.min(1, weightPct / 8.59) * 100).toFixed(2)),
            headline_cpi_delta_bps: Number((shockPct * weightPct).toFixed(2)),
          });
        }
      }
    }
    runSim();
    return () => {
      cancelled = true;
    };
  }, [shockPct, weightPct, currentNationalCpi]);

  const series = backtest?.series || [];

  return (
    <section
      className="grid grid-cols-1 gap-4 lg:grid-cols-2"
      aria-label="DGCA back-testing validation and MoSPI CPI impact simulator"
    >
      {/* Left Card: 30-Day DGCA Back-Test Overlay */}
      <article className="glass-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-[#0d7a4f]" aria-hidden="true" />
              <h2 className="text-base font-semibold text-[#181a1f]">
                DGCA Benchmark Back-Test
              </h2>
            </div>
            <p className="text-xs text-[#555c68]">
              Source: {backtest?.source || 'DGCA-Public-Benchmark'} ({backtest?.base_reference || 'MoSPI Base-2024=100'})
            </p>
          </div>

          <div className="inline-flex rounded-lg border border-[#757d8a]/40 bg-[#f3f4f6] p-0.5" role="group" aria-label="Backtest window days">
            {[30, 45].map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => onBacktestDaysChange(d)}
                className={`rounded-md px-2.5 py-1 text-xs font-semibold transition ${
                  backtestDays === d
                    ? 'bg-[#0067d9] text-white shadow-xs'
                    : 'text-[#555c68] hover:text-[#181a1f]'
                }`}
              >
                {d}D
              </button>
            ))}
          </div>
        </div>

        {/* 4 compact metric pills */}
        <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
          <div className="rounded-xl border border-[#e2e5ea] bg-white/85 px-3 py-2">
            <div className="text-[11px] font-medium text-[#555c68]">Pearson r</div>
            <div data-testid="backtest-pearson-r" className="tabular-nums text-base font-bold text-[#0052b3]">
              {backtest ? backtest.pearson_r.toFixed(3) : '—'}
            </div>
          </div>
          <div className="rounded-xl border border-[#e2e5ea] bg-white/85 px-3 py-2">
            <div className="text-[11px] font-medium text-[#555c68]">RMSE</div>
            <div data-testid="backtest-rmse" className="tabular-nums text-base font-bold text-[#181a1f]">
              {backtest ? backtest.rmse.toFixed(2) : '—'}
            </div>
          </div>
          <div className="rounded-xl border border-[#e2e5ea] bg-white/85 px-3 py-2">
            <div className="text-[11px] font-medium text-[#555c68]">MAE</div>
            <div className="tabular-nums text-base font-bold text-[#181a1f]">
              {backtest ? backtest.mae.toFixed(2) : '—'}
            </div>
          </div>
          <div className="rounded-xl border border-[#e2e5ea] bg-white/85 px-3 py-2">
            <div className="text-[11px] font-medium text-[#555c68]">Dir. Match</div>
            <div data-testid="backtest-dir-acc" className="tabular-nums text-base font-bold text-[#0d7a4f]">
              {backtest ? `${backtest.directional_accuracy.toFixed(1)}%` : '—'}
            </div>
          </div>
        </div>

        <div className="mt-4 h-64 w-full">
          {series.length === 0 ? (
            <div className="flex h-full items-center justify-center text-xs text-[#555c68]">
              Loading DGCA back-test series...
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={series} margin={{ top: 8, right: 12, left: 0, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e5ea" />
                <XAxis
                  dataKey="date"
                  tick={{ fontSize: 11, fill: '#555c68' }}
                  tickFormatter={(v) => v.slice(5)}
                  minTickGap={18}
                />
                <YAxis domain={['auto', 'auto']} tick={{ fontSize: 11, fill: '#555c68' }} width={44} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: 'rgba(255,255,255,0.96)',
                    borderRadius: '12px',
                    border: '1px solid #e2e5ea',
                    fontSize: '12px',
                  }}
                  formatter={(value, name) => [`${Number(value).toFixed(2)}`, name]}
                />
                <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '6px' }} />
                <ReferenceLine y={100} stroke="#757d8a" strokeDasharray="4 4" />
                <Line
                  type="monotone"
                  dataKey="vayu_index"
                  name="VayuIndex CPI"
                  stroke="#0067d9"
                  strokeWidth={2.6}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="dgca_benchmark"
                  name="DGCA Benchmark"
                  stroke="#555c68"
                  strokeWidth={2}
                  strokeDasharray="5 4"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </article>

      {/* Right Card: MoSPI CPI Impact Simulator */}
      <article className="glass-card p-6">
        <div className="flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2">
              <Sliders className="h-4 w-4 text-[#0052b3]" aria-hidden="true" />
              <h2 className="text-base font-semibold text-[#181a1f]">
                MoSPI CPI Impact Simulator
              </h2>
            </div>
            <p className="text-xs text-[#555c68]">
              Stress-test Headline &amp; Transport CPI sensitivity to airfare shocks
            </p>
          </div>
          <span className="rounded-full bg-[#f3f4f6] px-2.5 py-0.5 text-[11px] font-semibold text-[#555c68] tabular-nums">
            Wt {weightPct.toFixed(2)}%
          </span>
        </div>

        {/* Presets */}
        <div className="mt-4 flex flex-wrap items-center gap-2">
          {SHOCK_PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              onClick={() => setShockPct(p.shock)}
              className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                shockPct === p.shock
                  ? 'border-[#0067d9] bg-[#0067d9] text-white'
                  : 'border-[#757d8a]/40 bg-white text-[#181a1f] hover:bg-[#f3f4f6]'
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>

        {/* Sliders */}
        <div className="mt-5 space-y-4">
          <div>
            <div className="flex items-center justify-between text-xs">
              <label htmlFor="airfare-shock-slider" className="font-semibold text-[#181a1f]">
                Airfare Price Shock (%)
              </label>
              <span className="tabular-nums font-bold text-[#0052b3]">
                {shockPct >= 0 ? '+' : ''}{shockPct}%
              </span>
            </div>
            <input
              id="airfare-shock-slider"
              type="range"
              min={-20}
              max={50}
              step={1}
              value={shockPct}
              onChange={(e) => setShockPct(Number(e.target.value))}
              className="mt-1.5 w-full accent-[#0067d9] cursor-pointer"
            />
            <div className="flex justify-between text-[11px] text-[#555c68] tabular-nums">
              <span>-20%</span>
              <span>0%</span>
              <span>+25%</span>
              <span>+50%</span>
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between text-xs">
              <label htmlFor="airfare-weight-slider" className="font-semibold text-[#181a1f]">
                Headline CPI Basket Weight (%)
              </label>
              <span className="tabular-nums font-bold text-[#181a1f]">
                {weightPct.toFixed(2)}%
              </span>
            </div>
            <input
              id="airfare-weight-slider"
              type="range"
              min={0.10}
              max={1.50}
              step={0.05}
              value={weightPct}
              onChange={(e) => setWeightPct(Number(e.target.value))}
              className="mt-1.5 w-full accent-[#0067d9] cursor-pointer"
            />
          </div>
        </div>

        {/* Live Impact Readout Cards */}
        <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-[#e2e5ea] bg-white/90 p-3.5">
            <div className="text-[11px] font-semibold uppercase tracking-wide text-[#555c68]">
              Projected Airfare CPI
            </div>
            <div data-testid="sim-projected-cpi" className="mt-1.5 tabular-nums text-2xl font-bold text-[#181a1f]">
              {simResult ? simResult.projected_airfare_cpi.toFixed(2) : '—'}
            </div>
            <div className="mt-0.5 text-[11px] text-[#555c68] tabular-nums">
              From {simResult ? simResult.current_airfare_cpi.toFixed(2) : '—'}
            </div>
          </div>

          <div className="rounded-xl border border-[#e2e5ea] bg-white/90 p-3.5">
            <div className="text-[11px] font-semibold uppercase tracking-wide text-[#555c68]">
              Transport CPI Impact
            </div>
            <div
              data-testid="sim-transport-bps"
              className={`mt-1.5 tabular-nums text-2xl font-bold ${
                (simResult?.transport_cpi_delta_bps ?? 0) >= 0 ? 'text-[#b8143a]' : 'text-[#0d7a4f]'
              }`}
            >
              {simResult
                ? `${simResult.transport_cpi_delta_bps >= 0 ? '+' : ''}${simResult.transport_cpi_delta_bps.toFixed(1)} bps`
                : '—'}
            </div>
            <div className="mt-0.5 text-[11px] text-[#555c68]">
              Transport &amp; Comm. group (8.59% wt)
            </div>
          </div>

          <div className="rounded-xl border border-[#e2e5ea] bg-white/90 p-3.5">
            <div className="text-[11px] font-semibold uppercase tracking-wide text-[#555c68]">
              Headline CPI Impact
            </div>
            <div
              data-testid="sim-headline-bps"
              className={`mt-1.5 tabular-nums text-2xl font-bold ${
                (simResult?.headline_cpi_delta_bps ?? 0) >= 0 ? 'text-[#b8143a]' : 'text-[#0d7a4f]'
              }`}
            >
              {simResult
                ? `${simResult.headline_cpi_delta_bps >= 0 ? '+' : ''}${simResult.headline_cpi_delta_bps.toFixed(2)} bps`
                : '—'}
            </div>
            <div className="mt-0.5 text-[11px] text-[#555c68]">
              All-India Consumer Price Index
            </div>
          </div>
        </div>
      </article>
    </section>
  );
}
