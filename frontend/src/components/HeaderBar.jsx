import { BookOpen, Download, FileText, Plane, Play, Radio, Sparkles } from 'lucide-react';
import { getBriefingPdfUrl, getExportCsvUrl } from '../api/client';

export default function HeaderBar({
  dataMode,
  freshnessStatus,
  isScraping,
  onTriggerScrape,
  onOpenMethodology,
  onOpenCopilot,
}) {
  const statusLabel = freshnessStatus || dataMode || 'CACHED SNAPSHOT';
  const isLive = statusLabel === 'LIVE';

  return (
    <header className="glass-header sticky top-0 z-30">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3.5 sm:px-6 lg:px-8">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0067d9] text-white shadow-sm">
            <Plane className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-lg font-semibold tracking-tight text-[#181a1f]">
                VayuIndex
              </h1>
              <span className="rounded-full border border-[#e2e5ea] bg-white px-2.5 py-0.5 text-xs font-medium text-[#555c68]">
                SIH26056 · MOSPI
              </span>
              <span
                data-testid="data-mode-badge"
                className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                  isLive
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : 'bg-[#fffbeb] text-[#9a5200] border-[#9a5200]/20'
                }`}
              >
                {isLive ? (
                  <span className="h-2 w-2 rounded-full bg-emerald-600 animate-pulse" aria-hidden="true" />
                ) : (
                  <Radio className="h-3 w-3" aria-hidden="true" />
                )}
                {statusLabel}
              </span>
            </div>
            <p className="text-xs text-[#555c68]">
              India Domestic Airfare Price Index for Consumer Price Index (CPI) Augmentation
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onOpenCopilot}
            className="inline-flex items-center gap-1.5 rounded-full border border-[#0067d9]/30 bg-[#eff6ff] px-3.5 py-2 text-xs font-semibold text-[#0052b3] shadow-xs transition hover:bg-[#dbeafe] active:translate-y-px"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            AI Analyst
          </button>

          <button
            type="button"
            onClick={onOpenMethodology}
            className="inline-flex items-center gap-1.5 rounded-full border border-[#757d8a]/40 bg-white/90 px-3.5 py-2 text-xs font-semibold text-[#181a1f] shadow-xs transition hover:bg-[#f3f4f6] active:translate-y-px"
          >
            <BookOpen className="h-3.5 w-3.5 text-[#0052b3]" aria-hidden="true" />
            Methodology
          </button>

          <a
            href={getExportCsvUrl(30)}
            download="vayuindex-mospi-cpi-report.csv"
            className="inline-flex items-center gap-1.5 rounded-full border border-[#757d8a]/40 bg-white/90 px-3.5 py-2 text-xs font-semibold text-[#181a1f] shadow-xs transition hover:bg-[#f3f4f6] active:translate-y-px"
          >
            <Download className="h-3.5 w-3.5 text-[#0052b3]" aria-hidden="true" />
            Export MOSPI CPI CSV
          </a>

          <a
            href={getBriefingPdfUrl()}
            download="vayuindex-mospi-briefing.pdf"
            className="inline-flex items-center gap-1.5 rounded-full border border-[#757d8a]/40 bg-white/90 px-3.5 py-2 text-xs font-semibold text-[#181a1f] shadow-xs transition hover:bg-[#f3f4f6] active:translate-y-px"
          >
            <FileText className="h-3.5 w-3.5 text-[#0052b3]" aria-hidden="true" />
            Briefing PDF
          </a>

          <button
            type="button"
            disabled={isScraping}
            onClick={() => onTriggerScrape('replay')}
            className="inline-flex items-center gap-1.5 rounded-full bg-[#0067d9] px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-[#0052b3] active:translate-y-px disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            {isScraping ? 'Running Scrape...' : 'Run Scrape'}
          </button>
        </div>
      </div>
    </header>
  );
}
