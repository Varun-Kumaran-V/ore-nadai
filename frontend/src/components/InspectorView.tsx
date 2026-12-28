import { useEffect, useState } from 'react';
import { Download, Flame, RefreshCw } from 'lucide-react';
import type {
  ConnectionStatus,
  DemandJob,
  FSMState,
  InspectorDebugPayload,
  TelemetryResponse,
} from '../types/contract';
import { VoiceClient } from '../services/voiceClient';
import { InspectorCostLineChart, InspectorLatencyBarChart } from './BklitCharts';

interface InspectorViewProps {
  client: VoiceClient;
  connectionStatus: ConnectionStatus;
  refreshNonce: number;
  currentState: FSMState;
  latestDebug: InspectorDebugPayload | null;
  turns: InspectorDebugPayload[];
  proxyMode: boolean;
}

/** Turn a name from the rules, such as `name_mismatch`, into words. */
function readable(name: string): string {
  const words = name.replace(/_/g, ' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function InspectorView({
  client,
  connectionStatus,
  refreshNonce,
  currentState,
  latestDebug,
  turns,
  proxyMode,
}: InspectorViewProps) {
  const [telemetry, setTelemetry] = useState<TelemetryResponse | null>(null);
  const [queueJobs, setQueueJobs] = useState<DemandJob[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [prewarmStatus, setPrewarmStatus] = useState<string | null>(null);
  const [auditDownloading, setAuditDownloading] = useState(false);

  const loadAdminData = async () => {
    setLoadError(null);
    try {
      const [tel, queue] = await Promise.all([client.fetchTelemetry(), client.fetchDemandQueue()]);
      setTelemetry(tel);
      setQueueJobs(queue.jobs ?? []);
    } catch (err) {
      setTelemetry(null);
      setQueueJobs([]);
      setLoadError(
        err instanceof Error
          ? `Failed to reach FastAPI backend (${err.message}).`
          : 'Failed to reach FastAPI backend.'
      );
    }
  };

  useEffect(() => {
    loadAdminData();
  }, [client, turns.length, currentState, connectionStatus, refreshNonce]);

  const handlePrewarm = async () => {
    setPrewarmStatus('Warming…');
    try {
      const res = await client.prewarmTtsCache();
      setPrewarmStatus(res.ok ? `Warmed ${res.warmed_prompts} prompts` : 'Prewarm failed');
    } catch {
      setPrewarmStatus('Backend offline');
    }
    window.setTimeout(() => setPrewarmStatus(null), 3000);
  };

  const handleExportAudit = async () => {
    setAuditDownloading(true);
    try {
      const audit = await client.fetchSessionAudit();
      const blob = new Blob([JSON.stringify(audit, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `ore-nadai-audit-${audit.session_id}.json`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : 'No live session audit available yet');
    } finally {
      setAuditDownloading(false);
    }
  };

  const caseFacts = latestDebug?.case ?? null;
  const knownFacts = Object.entries(caseFacts?.known ?? {});
  const forSomeoneElse = (caseFacts?.known.person ?? 'self') !== 'self';
  const guardEvents = latestDebug?.guard_events ?? [];

  const medianLatency = telemetry
    ? telemetry.total_turns > 0
      ? `${telemetry.median_total_ms.toFixed(0)} ms`
      : '0 ms'
    : '—';
  const totalCostInr = telemetry ? `₹${telemetry.total_cost_inr.toFixed(4)}` : '—';
  const totalCostUsd = telemetry ? `$${telemetry.total_cost_usd.toFixed(4)}` : '—';
  const cacheRate = telemetry ? `${Math.round(telemetry.cache_hit_rate * 100)}%` : '—';

  return (
    <div className="max-w-7xl mx-auto pt-24 pb-20 px-6 space-y-6 text-[#F5F3EE]">
      {loadError && (
        <div
          role="alert"
          className="rounded-xl bg-[#7F1D1D]/40 border border-[#EF4444]/40 px-4 py-3 text-xs text-[#FCA5A5] font-mono-tabular"
        >
          {loadError}
        </div>
      )}
      {/* Header Row */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="text-xs font-mono-tabular text-[#E8622C]">
            What happened in this call
          </div>
          <h1 className="mt-1 font-display text-3xl sm:text-4xl text-[#F5F3EE]">
            Inspector
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={loadAdminData}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#111114] border border-white/10 hover:bg-[#17171B] text-xs font-medium text-[#F5F3EE] whitespace-nowrap cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>

          <button
            type="button"
            onClick={handlePrewarm}
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#111114] border border-white/10 hover:bg-[#17171B] text-xs font-medium text-[#F5F3EE] whitespace-nowrap cursor-pointer"
          >
            <Flame className="w-3.5 h-3.5 text-[#E8622C]" />
            {prewarmStatus ?? 'Prewarm TTS Cache'}
          </button>

          <button
            type="button"
            onClick={handleExportAudit}
            disabled={auditDownloading}
            className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#E8622C] hover:bg-[#F2723E] text-[#09090B] text-xs font-medium whitespace-nowrap cursor-pointer disabled:opacity-60"
          >
            <Download className="w-3.5 h-3.5" />
            {auditDownloading ? 'Exporting…' : 'Export Session Audit JSON'}
          </button>
        </div>
      </div>

      {/* Top KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl bg-[#111114] border border-white/[0.08] p-4">
          <div className="text-xs text-[#9A9892]">Current FSM State</div>
          <div className="mt-1.5 font-mono-tabular text-lg font-medium text-[#F5F3EE] truncate">
            {latestDebug?.fsm_state ?? currentState}
          </div>
          <div className="mt-1 text-[11px] font-mono-tabular text-[#9A9892]">
            Scheme: {caseFacts?.known.scheme ?? 'Not known yet'}
          </div>
        </div>

        <div className="rounded-xl bg-[#111114] border border-white/[0.08] p-4">
          <div className="text-xs text-[#9A9892]">Median Turn Latency</div>
          <div className="mt-1.5 font-mono-tabular text-2xl font-medium text-[#F5F3EE]">
            {medianLatency}
          </div>
          <div className="mt-1 text-[11px] font-mono-tabular text-[#22C55E]">
            FSM eval: {latestDebug ? `${latestDebug.latency_ms.fsm_ms.toFixed(1)} ms` : '—'}
          </div>
        </div>

        <div className="rounded-xl bg-[#111114] border border-white/[0.08] p-4">
          <div className="text-xs text-[#9A9892]">Total Backend Cost</div>
          <div className="mt-1.5 font-mono-tabular text-2xl font-medium text-[#F5F3EE]">
            {totalCostInr}
          </div>
          <div className="mt-1 text-[11px] font-mono-tabular text-[#9A9892]">
            {totalCostUsd} USD · {telemetry?.total_turns ?? 0} turns
          </div>
        </div>

        <div className="rounded-xl bg-[#111114] border border-white/[0.08] p-4">
          <div className="text-xs text-[#9A9892]">TTS Cache Hit Rate</div>
          <div className="mt-1.5 font-mono-tabular text-2xl font-medium text-[#F5F3EE]">
            {cacheRate}
          </div>
          <div className="mt-1 text-[11px] font-mono-tabular text-[#F49342]">
            Sessions: {telemetry?.total_sessions ?? 0}
          </div>
        </div>
      </div>

      {/* Bklit-Style Live Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <InspectorLatencyBarChart turns={turns} />
        <InspectorCostLineChart turns={turns} />
      </div>

      {/* Verification Row */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Left: what the call has proved */}
        <div className="lg:col-span-7 rounded-2xl bg-[#111114] border border-white/[0.08] p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-medium text-[#F5F3EE]">Reason and Proof</h2>
              <p className="text-xs text-[#9A9892]">
                Fixed Python rules choose the reason, and only when a proof shows it
              </p>
            </div>
            <span
              className={`px-2 py-0.5 rounded text-[11px] font-mono-tabular font-medium whitespace-nowrap ${
                caseFacts?.reason
                  ? 'bg-[#22C55E]/15 text-[#22C55E]'
                  : 'bg-[#F59E0B]/15 text-[#F59E0B]'
              }`}
            >
              {caseFacts?.reason ? 'Proven' : 'Not proven yet'}
            </span>
          </div>

          {!caseFacts ? (
            <div className="py-10 text-center text-xs text-[#9A9892] border border-dashed border-white/[0.08] rounded-xl">
              Start a call to see how the reason is found.
            </div>
          ) : caseFacts.reason ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl bg-[#09090B] border border-white/[0.07] p-3">
                <div className="text-[#9A9892]">Reason</div>
                <div className="mt-1 text-sm text-[#F5F3EE]">{readable(caseFacts.reason)}</div>
              </div>
              <div className="rounded-xl bg-[#09090B] border border-white/[0.07] p-3">
                <div className="text-[#9A9892]">Proof</div>
                <div className="mt-1 text-sm text-[#F5F3EE]">{readable(caseFacts.proof ?? '')}</div>
              </div>
            </div>
          ) : (
            <div className="space-y-2 text-xs">
              <div className="text-[#9A9892]">
                Still possible ({caseFacts.still_possible.length})
                {caseFacts.waiting_for && ` · Waiting for: ${readable(caseFacts.waiting_for)}`}
              </div>
              <div className="flex flex-wrap gap-2">
                {caseFacts.still_possible.map((cause) => (
                  <span
                    key={cause}
                    className="px-2.5 py-1 rounded-full bg-[#09090B] border border-white/[0.07] text-[#F5F3EE]"
                  >
                    {readable(cause)}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right: what the caller told us */}
        <div className="lg:col-span-5 rounded-2xl bg-[#111114] border border-white/[0.08] p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-medium text-[#F5F3EE]">What We Know So Far</h2>
            <span className="text-xs font-mono-tabular text-[#F49342]">
              {proxyMode || latestDebug?.proxy_mode || forSomeoneElse
                ? 'Calling for someone else'
                : 'Calling for themselves'}
            </span>
          </div>

          {knownFacts.length === 0 ? (
            <div className="py-10 text-center text-xs text-[#9A9892] border border-dashed border-white/[0.08] rounded-xl">
              Nothing yet in this call.
            </div>
          ) : (
            <dl className="space-y-2 text-xs">
              {knownFacts.map(([name, value]) => (
                <div
                  key={name}
                  className="rounded-xl bg-[#09090B] border border-white/[0.07] p-3 flex items-center justify-between gap-3"
                >
                  <dt className="text-[#9A9892]">{readable(name)}</dt>
                  <dd className="text-[#F5F3EE] text-right">{readable(value)}</dd>
                </div>
              ))}
            </dl>
          )}

          {guardEvents.length > 0 && (
            <div className="pt-3 border-t border-white/[0.08]">
              <div className="text-[11px] text-[#9A9892] mb-1.5">Private details removed and safety alerts</div>
              <div className="flex flex-wrap gap-2">
                {guardEvents.map((ev, i) => (
                  <span
                    key={`${ev}-${i}`}
                    className="px-2 py-0.5 rounded bg-[#F59E0B]/15 text-[#F59E0B] text-[11px] font-mono-tabular"
                  >
                    {ev}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Requests outside our facts */}
      <div className="rounded-2xl bg-[#111114] border border-white/[0.08] p-5 space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-medium text-[#F5F3EE]">Requests We Cannot Answer Yet</h2>
            <p className="text-xs text-[#9A9892]">
              A person reads these to decide which scheme to add next
            </p>
          </div>
          <span className="text-xs font-mono-tabular text-[#9A9892]">{queueJobs.length}</span>
        </div>

        {queueJobs.length === 0 ? (
          <div className="py-6 text-center text-xs text-[#9A9892] border border-dashed border-white/[0.08] rounded-xl">
            None yet.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {queueJobs.map((job) => (
              <div
                key={job.job_id}
                className="p-3 rounded-xl bg-[#09090B] border border-white/[0.07] space-y-1 text-xs"
              >
                <div className="flex items-center justify-between font-mono-tabular text-[#9A9892]">
                  <span>{job.job_id}</span>
                  <span>{job.language}</span>
                </div>
                <div className="text-[#F5F3EE] line-clamp-2">{job.detected_topic}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
