import { useCallback, useEffect, useState } from 'react';
import {
  fetchAnomalies,
  fetchIndexSummary,
  fetchMapCorridors,
  fetchRoutesComparison,
  fetchScrapeJobs,
  fetchTimeseries,
  fetchValidationBacktest,
  triggerScrapeJob,
} from './api/client';
import BriefingCopilotDrawer from './components/BriefingCopilotDrawer';
import HeaderBar from './components/HeaderBar';
import IndiaCorridorMap from './components/IndiaCorridorMap';
import KpiStrip from './components/KpiStrip';
import MethodologyDrawer from './components/MethodologyDrawer';
import RouteComparisonTable from './components/RouteComparisonTable';
import ScraperAuditPanel from './components/ScraperAuditPanel';
import TrendChartCard from './components/TrendChartCard';
import ValidationBacktestPanel from './components/ValidationBacktestPanel';

const VIEW_TABS = [
  { id: 'overview', label: 'Overview' },
  { id: 'map', label: 'Corridor Map' },
  { id: 'validation', label: 'DGCA Validation & Simulator' },
];

export default function App() {
  const [summary, setSummary] = useState(null);
  const [timeseries, setTimeseries] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [anomalies, setAnomalies] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [corridors, setCorridors] = useState([]);
  const [backtest, setBacktest] = useState(null);

  const [activeTab, setActiveTab] = useState('overview');
  const [routeFilter, setRouteFilter] = useState('NATIONAL');
  const [windowFilter, setWindowFilter] = useState('ALL');
  const [carrierFilter, setCarrierFilter] = useState('ALL');
  const [daysFilter, setDaysFilter] = useState(30);
  const [backtestDays, setBacktestDays] = useState(30);

  const [isLoading, setIsLoading] = useState(true);
  const [isScraping, setIsScraping] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);
  const [lastActionNote, setLastActionNote] = useState('');
  const [methodologyOpen, setMethodologyOpen] = useState(false);
  const [copilotOpen, setCopilotOpen] = useState(false);

  const loadStaticPanels = useCallback(async (win, carr) => {
    const [sumRes, compRes, anomRes, jobsRes, mapRes] = await Promise.all([
      fetchIndexSummary(),
      fetchRoutesComparison({ window: win, carrier: carr }),
      fetchAnomalies({ limit: 20 }),
      fetchScrapeJobs(10),
      fetchMapCorridors(),
    ]);
    setSummary(sumRes);
    setComparison(compRes);
    setAnomalies(anomRes.anomalies || []);
    setJobs(jobsRes.jobs || []);
    setCorridors(mapRes.corridors || []);
  }, []);

  const loadTimeseriesPanel = useCallback(async (rt, win, carr, d) => {
    const tsRes = await fetchTimeseries({ route: rt, window: win, carrier: carr, days: d });
    setTimeseries(tsRes);
  }, []);

  const loadBacktestPanel = useCallback(async (d) => {
    const btRes = await fetchValidationBacktest(d);
    setBacktest(btRes);
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function boot() {
      try {
        setErrorMsg(null);
        await Promise.all([
          loadStaticPanels(windowFilter, carrierFilter),
          loadTimeseriesPanel(routeFilter, windowFilter, carrierFilter, daysFilter),
          loadBacktestPanel(backtestDays),
        ]);
      } catch (err) {
        if (!cancelled) setErrorMsg(err.message || 'Failed to connect to VayuIndex API');
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }
    boot();
    return () => {
      cancelled = true;
    };
  }, [
    loadStaticPanels,
    loadTimeseriesPanel,
    loadBacktestPanel,
    routeFilter,
    windowFilter,
    carrierFilter,
    daysFilter,
    backtestDays,
  ]);

  async function handleTriggerScrape(mode) {
    setIsScraping(true);
    setLastActionNote('');
    try {
      const job = await triggerScrapeJob(mode);
      if (mode === 'live' && job.data_badge === 'CACHED SNAPSHOT') {
        setLastActionNote(
          `Live OTA request was throttled/blocked — safely fell back to CACHED SNAPSHOT (${job.snapshots_collected} fares).`
        );
      } else {
        setLastActionNote(
          `Scrape job ${job.job_uuid} completed (${job.data_badge}, ${job.snapshots_collected} fares collected).`
        );
      }
      await Promise.all([
        loadStaticPanels(windowFilter, carrierFilter),
        loadTimeseriesPanel(routeFilter, windowFilter, carrierFilter, daysFilter),
        loadBacktestPanel(backtestDays),
      ]);
    } catch (err) {
      setLastActionNote(`Scrape failed: ${err.message}`);
    } finally {
      setIsScraping(false);
    }
  }

  return (
    <div className="vayu-ambient-bg min-h-screen text-[#181a1f]">
      <HeaderBar
        dataMode={summary?.data_mode}
        freshnessStatus={summary?.freshness_status}
        isScraping={isScraping}
        onTriggerScrape={handleTriggerScrape}
        onOpenMethodology={() => setMethodologyOpen(true)}
        onOpenCopilot={() => setCopilotOpen(true)}
      />

      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
        {errorMsg && (
          <div className="glass-card border-[#b8143a]/30 bg-[#fff1f2]/90 p-4 text-sm text-[#b8143a]" role="alert">
            <strong>Backend unavailable:</strong> {errorMsg}. Make sure FastAPI is running on port 8000.
          </div>
        )}

        {/* Top-level view tabs */}
        <nav aria-label="Dashboard sections" className="flex flex-wrap items-center gap-2">
          {VIEW_TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`rounded-full px-4 py-1.5 text-xs font-semibold transition ${
                activeTab === tab.id
                  ? 'bg-[#0067d9] text-white shadow-xs'
                  : 'border border-[#e2e5ea] bg-white/85 text-[#555c68] hover:text-[#181a1f]'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </nav>

        {isLoading && !summary ? (
          <div className="glass-card p-10 text-center text-sm text-[#555c68]">
            Loading India Airfare CPI analytics...
          </div>
        ) : (
          <>
            <KpiStrip summary={summary} />

            {(activeTab === 'overview' || activeTab === 'map') && (
              <IndiaCorridorMap
                corridors={corridors}
                selectedRoute={routeFilter}
                onSelectRoute={setRouteFilter}
              />
            )}

            {(activeTab === 'overview' || activeTab === 'map') && (
              <TrendChartCard
                timeseries={timeseries}
                routesList={comparison?.routes || []}
                route={routeFilter}
                windowFilter={windowFilter}
                carrier={carrierFilter}
                days={daysFilter}
                onRouteChange={setRouteFilter}
                onWindowChange={setWindowFilter}
                onCarrierChange={setCarrierFilter}
                onDaysChange={setDaysFilter}
              />
            )}

            {(activeTab === 'overview' || activeTab === 'validation') && (
              <ValidationBacktestPanel
                backtest={backtest}
                backtestDays={backtestDays}
                onBacktestDaysChange={setBacktestDays}
                currentNationalCpi={summary?.national_cpi}
              />
            )}

            {activeTab === 'overview' && (
              <>
                <RouteComparisonTable
                  comparison={comparison}
                  selectedRoute={routeFilter}
                  onSelectRoute={setRouteFilter}
                />

                <ScraperAuditPanel
                  anomalies={anomalies}
                  jobs={jobs}
                  isScraping={isScraping}
                  lastActionNote={lastActionNote}
                  onTriggerScrape={handleTriggerScrape}
                />
              </>
            )}
          </>
        )}
      </main>

      <MethodologyDrawer isOpen={methodologyOpen} onClose={() => setMethodologyOpen(false)} />
      <BriefingCopilotDrawer isOpen={copilotOpen} onClose={() => setCopilotOpen(false)} />
    </div>
  );
}
