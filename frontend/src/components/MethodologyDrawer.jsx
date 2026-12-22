import { X } from 'lucide-react';

export default function MethodologyDrawer({ isOpen, onClose }) {
  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-[#181a1f]/30 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="methodology-title"
    >
      <div className="h-full w-full max-w-xl overflow-y-auto bg-[#faf9f7] p-6 shadow-2xl border-l border-[#e2e5ea]">
        <div className="flex items-center justify-between border-b border-[#e2e5ea] pb-4">
          <div>
            <h2 id="methodology-title" className="text-lg font-bold text-[#181a1f]">
              MOSPI Airfare CPI Methodology
            </h2>
            <p className="text-xs text-[#555c68]">
              SIH26056 Statistical Rigor · Base Period = 100.0
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close methodology drawer"
            className="rounded-full border border-[#e2e5ea] bg-white p-2 text-[#555c68] hover:text-[#181a1f]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-5 space-y-5 text-sm leading-relaxed text-[#181a1f]">
          <section className="glass-card p-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#0052b3]">
              1. Elementary Index (Weighted Jevons Geometric Mean)
            </h3>
            <p className="mt-2 text-xs text-[#555c68]">
              For each domestic route <strong>r</strong> and booking window <strong>w ∈ {'{T+1, T+7, T+30}'}</strong>,
              carrier fares (IndiGo 6E: 58%, Air India AI: 24%, Akasa QP: 10%, SpiceJet SG: 8%) are normalized
              against their base-period economy fare and aggregated via geometric mean:
            </p>
            <pre className="mt-2 overflow-x-auto rounded-lg bg-[#f3f4f6] p-3 font-mono text-xs text-[#181a1f]">
              I(r,w,t) = 100.0 × Π [ P(r,w,c,t) / P(r,w,c,0) ] ^ ṽ_c
            </pre>
            <p className="mt-2 text-xs text-[#555c68]">
              The Jevons formulation prevents single-carrier flash-sale or spike distortion and meets ILO/UN CPI Manual standards.
            </p>
          </section>

          <section className="glass-card p-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#0052b3]">
              2. Basket Aggregation (Laspeyres Upper-Level)
            </h3>
            <p className="mt-2 text-xs text-[#555c68]">
              Route-level indices combine booking windows with fixed expenditure weights (<strong>T+1: 20%</strong>,{' '}
              <strong>T+7: 45%</strong>, <strong>T+30: 35%</strong>), and the National Airfare CPI aggregates 6 Tier-1
              trunk routes (78% weight) and 4 Tier-2 regional corridors (22% weight):
            </p>
            <pre className="mt-2 overflow-x-auto rounded-lg bg-[#f3f4f6] p-3 font-mono text-xs text-[#181a1f]">
              I(t) = Σ W_r × [ Σ ω_w × I(r,w,t) ]
            </pre>
          </section>

          <section className="glass-card p-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#0052b3]">
              3. Volatility &amp; &gt;2σ Anomaly Flagging
            </h3>
            <p className="mt-2 text-xs text-[#555c68]">
              Volatility is measured as the 7-day rolling Coefficient of Variation (CV = σ / μ × 100). Any route-window
              observation exceeding <strong>+2.0σ</strong> above its trailing 7-day mean (excluding the current day) triggers
              a medium surge alert, while <strong>&gt;3.0σ</strong> triggers a high-severity festival/capacity crunch alert.
            </p>
          </section>

          <section className="glass-card p-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#0052b3]">
              4. Source Transparency Guarantee
            </h3>
            <p className="mt-2 text-xs text-[#555c68]">
              When live OTA scraping is blocked or rate-limited, VayuIndex falls back to timestamped snapshots in{' '}
              <code>scraper/snapshots/</code> and explicitly labels the dashboard <strong>CACHED SNAPSHOT</strong>—never
              misrepresenting cached records as <strong>LIVE</strong>.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
