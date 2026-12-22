import { AlertOctagon, CheckCircle2, Download, Globe, RefreshCw } from 'lucide-react';
import { getExportCsvUrl } from '../api/client';

function formatTime(iso) {
  if (!iso) return '—';
  try {
    return new Intl.DateTimeFormat('en-IN', {
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      timeZone: 'Asia/Kolkata',
    }).format(new Date(iso)) + ' IST';
  } catch {
    return iso;
  }
}

export default function ScraperAuditPanel({
  anomalies,
  jobs,
  isScraping,
  lastActionNote,
  onTriggerScrape,
}) {
  return (
    <section className="grid grid-cols-1 gap-4 lg:grid-cols-2" aria-label="Surge anomalies and scraper audit panel">
      {/* Left: Surge & Anomaly Alerts */}
      <article className="glass-card p-6">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-[#181a1f]">
              Fare Surge &amp; Anomaly Feed (&gt;2σ)
            </h2>
            <p className="text-xs text-[#555c68]">
              Corridors exceeding 2 standard deviations above 7-day rolling mean
            </p>
          </div>
          <span className="rounded-full bg-[#fff1f2] px-2.5 py-0.5 text-xs font-semibold text-[#b8143a] tabular-nums">
            {anomalies.length} detected
          </span>
        </div>

        <div
          tabIndex={0}
          role="region"
          aria-label="Fare surge and anomaly list"
          className="mt-4 space-y-2.5 max-h-80 overflow-y-auto pr-1 rounded-lg focus-visible:outline-2 focus-visible:outline-[#555c68]"
        >
          {anomalies.length === 0 ? (
            <div className="flex items-center gap-2 rounded-xl border border-[#e2e5ea] bg-white/70 p-4 text-xs text-[#555c68]">
              <CheckCircle2 className="h-4 w-4 text-[#0d7a4f]" aria-hidden="true" />
              All routes within ±2σ of 7-day baseline.
            </div>
          ) : (
            anomalies.map((a) => (
              <div
                key={a.id}
                className="rounded-xl border border-[#e2e5ea] bg-white/85 p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <AlertOctagon
                      className={`h-4 w-4 ${a.severity === 'high' ? 'text-[#b8143a]' : 'text-[#9a5200]'}`}
                      aria-hidden="true"
                    />
                    <span className="text-xs font-bold text-[#181a1f]">
                      {a.route_code} · {a.booking_window}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase ${
                        a.severity === 'high'
                          ? 'bg-[#fff1f2] text-[#b8143a]'
                          : 'bg-[#fffbeb] text-[#9a5200]'
                      }`}
                    >
                      z = +{a.z_score.toFixed(2)}σ
                    </span>
                  </div>
                  <span className="tabular-nums text-[11px] font-medium text-[#555c68]">
                    {a.alert_date}
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-[#555c68]">{a.reason}</p>
              </div>
            ))
          )}
        </div>
      </article>

      {/* Right: Scraper Control & Audit Panel */}
      <article className="glass-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-[#181a1f]">
              Scraper Control &amp; Audit Log
            </h2>
            <p className="text-xs text-[#555c68]">
              On-demand trigger with automatic cached snapshot fallback if OTA throttles
            </p>
          </div>
          <a
            href={getExportCsvUrl(30)}
            download="vayuindex-mospi-cpi-report.csv"
            className="inline-flex items-center gap-1 rounded-full border border-[#757d8a]/40 bg-white px-3 py-1 text-xs font-semibold text-[#0052b3] hover:bg-[#f3f4f6]"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            CSV Report
          </a>
        </div>

        <div className="mt-3.5 flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            disabled={isScraping}
            onClick={() => onTriggerScrape('replay')}
            className="inline-flex items-center gap-1.5 rounded-full bg-[#0067d9] px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-[#0052b3] disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isScraping ? 'animate-spin' : ''}`} aria-hidden="true" />
            Run Replay Snapshot
          </button>

          <button
            type="button"
            disabled={isScraping}
            onClick={() => onTriggerScrape('live')}
            className="inline-flex items-center gap-1.5 rounded-full border border-[#757d8a]/50 bg-white px-3.5 py-1.5 text-xs font-semibold text-[#181a1f] transition hover:bg-[#f3f4f6] disabled:opacity-60"
          >
            <Globe className="h-3.5 w-3.5 text-[#0052b3]" aria-hidden="true" />
            Attempt Live OTA Scrape
          </button>
        </div>

        {lastActionNote && (
          <div className="mt-3 rounded-xl border border-[#e2e5ea] bg-[#f3f4f6]/80 px-3 py-2 text-xs text-[#181a1f]">
            {lastActionNote}
          </div>
        )}

        <div
          tabIndex={0}
          role="region"
          aria-label="Scrape job audit history"
          className="mt-4 space-y-2 max-h-60 overflow-y-auto pr-1 rounded-lg focus-visible:outline-2 focus-visible:outline-[#555c68]"
        >
          {jobs.map((job) => (
            <div
              key={job.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#e2e5ea] bg-white/85 px-3.5 py-2.5 text-xs"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-[#181a1f]">{job.job_uuid}</span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                      job.data_badge === 'LIVE'
                        ? 'bg-[#ecfdf5] text-[#0d7a4f]'
                        : 'bg-[#fffbeb] text-[#9a5200]'
                    }`}
                  >
                    {job.data_badge}
                  </span>
                  <span className="rounded bg-[#f3f4f6] px-1.5 py-0.5 text-[10px] font-medium uppercase text-[#555c68]">
                    {job.trigger_type} · {job.status}
                  </span>
                </div>
                <p className="mt-0.5 text-[11px] text-[#555c68]">
                  Source: {job.source_used} · {job.snapshots_collected} fares
                </p>
              </div>
              <span className="tabular-nums text-[11px] text-[#555c68]">
                {formatTime(job.finished_at || job.started_at)}
              </span>
            </div>
          ))}
        </div>
      </article>
    </section>
  );
}
