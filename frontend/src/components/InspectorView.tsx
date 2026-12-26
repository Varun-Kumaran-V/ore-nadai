import { useEffect, useState } from 'react';
import { CheckCircle2, Download, Flame, Play, RefreshCw, Sparkles } from 'lucide-react';
import type {
  AdminPacksResponse,
  ConnectionStatus,
  DemandJob,
  FSMState,
  InspectorDebugPayload,
  SlotRecord,
  StagedPackEntry,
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
  slots: Record<string, SlotRecord>;
  activePackId: string | null;
  proxyMode: boolean;
}

export function InspectorView({
  client,
  connectionStatus,
  refreshNonce,
  currentState,
  latestDebug,
  turns,
  slots,
  activePackId,
  proxyMode,
}: InspectorViewProps) {
  const [telemetry, setTelemetry] = useState<TelemetryResponse | null>(null);
  const [packs, setPacks] = useState<AdminPacksResponse | null>(null);
  const [stagingPacks, setStagingPacks] = useState<StagedPackEntry[]>([]);
  const [queueJobs, setQueueJobs] = useState<DemandJob[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [prewarmStatus, setPrewarmStatus] = useState<string | null>(null);
  const [auditDownloading, setAuditDownloading] = useState(false);

  // Loop 2 compiler controls state (starts empty — zero hardcoded example clutter)
  const [compilePackId, setCompilePackId] = useState('');
  const [compileServiceName, setCompileServiceName] = useState('');
  const [compileSourceUrl, setCompileSourceUrl] = useState('');
  const [compileRawText, setCompileRawText] = useState('');
  const [compileJobId, setCompileJobId] = useState<string | null>(null);
  const [compileBusy, setCompileBusy] = useState(false);
  const [approvingId, setApprovingId] = useState<string | null>(null);
  const [expandedStagingId, setExpandedStagingId] = useState<string | null>(null);
  const [compilerBanner, setCompilerBanner] = useState<{
    kind: 'ok' | 'err';
    text: string;
  } | null>(null);

  const loadAdminData = async () => {
    setLoadError(null);
    try {
      const [tel, pk, stg, q] = await Promise.all([
        client.fetchTelemetry(),
        client.fetchAdminPacks(),
        client.fetchStagingPacks(),
        client.fetchCompilerQueue(),
      ]);
      setTelemetry(tel);
      setPacks(pk);
      setStagingPacks(stg.packs ?? []);
      setQueueJobs(q.jobs ?? pk.queue ?? []);
    } catch (err) {
      setTelemetry(null);
      setPacks(null);
      setStagingPacks([]);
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
      setCompilerBanner({
        kind: 'err',
        text: err instanceof Error ? err.message : 'No live session audit available yet',
      });
    } finally {
      setAuditDownloading(false);
    }
  };

  const handleCompile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!compilePackId.trim() || !compileServiceName.trim() || !compileSourceUrl.trim()) {
      setCompilerBanner({
        kind: 'err',
        text: 'Pack ID, Official Scheme Name, and Official Portal URL are required.',
      });
      return;
    }
    setCompileBusy(true);
    setCompilerBanner(null);
    try {
      const res = await client.compileServicePack({
        pack_id: compilePackId.trim(),
        service_name: compileServiceName.trim(),
        source_url: compileSourceUrl.trim(),
        raw_text: compileRawText.trim() ? compileRawText.trim() : null,
        job_id: compileJobId,
      });
      const passedCount = res.qa_report.synthetic_tests.filter((t) => t.passed).length;
      setCompilerBanner({
        kind: 'ok',
        text: `Compiled ${res.pack_id} -> STAGING (citation alignment ${Math.round(res.qa_report.citation_alignment_score * 100)}%, QA ${passedCount}/${res.qa_report.synthetic_tests.length})`,
      });
      setCompileJobId(null);
      await loadAdminData();
    } catch (err) {
      setCompilerBanner({
        kind: 'err',
        text: err instanceof Error ? err.message : 'Compilation failed',
      });
    } finally {
      setCompileBusy(false);
    }
  };

  const handleApprove = async (packId: string) => {
    setApprovingId(packId);
    setCompilerBanner(null);
    try {
      const res = await client.approveStagingPack(packId);
      setCompilerBanner({
        kind: 'ok',
        text: res.message,
      });
      await loadAdminData();
    } catch (err) {
      setCompilerBanner({
        kind: 'err',
        text: err instanceof Error ? err.message : `Failed to promote ${packId}`,
      });
    } finally {
      setApprovingId(null);
    }
  };

  const displaySlots = Object.entries(latestDebug?.slots ?? slots).map(([key, slot]) => ({
    ...slot,
    name: slot.name || key,
  }));
  const displayRules = latestDebug?.rule_trace ?? [];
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
            Judge Telemetry & Service Pack Console
          </div>
          <h1 className="mt-1 font-display text-3xl sm:text-4xl text-[#F5F3EE]">
            Deterministic Inspector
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
            Pack: {latestDebug?.active_pack_id ?? activePackId ?? 'Unassigned'}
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
        {/* Left: Deterministic rule_trace */}
        <div className="lg:col-span-7 rounded-2xl bg-[#111114] border border-white/[0.08] p-5 overflow-x-auto">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-medium text-[#F5F3EE]">Deterministic Rule Trace</h2>
              <p className="text-xs text-[#9A9892]">
                Python RuleEngine assertions with statutory clause linkage
              </p>
            </div>
            <span className="text-xs font-mono-tabular text-[#9A9892]">
              {displayRules.length} rules
            </span>
          </div>

          {displayRules.length === 0 ? (
            <div className="py-10 text-center text-xs text-[#9A9892] border border-dashed border-white/[0.08] rounded-xl">
              Run a citizen voice or text journey to observe live rule evaluations.
            </div>
          ) : (
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-white/[0.08] text-[#9A9892]">
                  <th className="py-2 pr-3 font-medium">Rule ID</th>
                  <th className="py-2 pr-3 font-medium">Expected</th>
                  <th className="py-2 pr-3 font-medium">Actual</th>
                  <th className="py-2 pr-3 font-medium">Verdict</th>
                  <th className="py-2 font-medium text-right">Citation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.06]">
                {displayRules.map((rule) => {
                  const isPass = rule.outcome === 'PASS';
                  return (
                    <tr key={rule.rule_id} className="hover:bg-white/[0.02]">
                      <td className="py-2.5 pr-3 font-mono-tabular text-[#F5F3EE]">
                        <div>{rule.rule_id}</div>
                        <div className="text-[11px] font-sans text-[#9A9892] mt-0.5">
                          {rule.description}
                        </div>
                      </td>
                      <td className="py-2.5 pr-3 font-mono-tabular text-[#9A9892]">
                        {rule.operator} {String(rule.expected_value)}
                      </td>
                      <td className="py-2.5 pr-3 font-mono-tabular text-[#F5F3EE]">
                        {String(rule.actual_value ?? '—')}
                      </td>
                      <td className="py-2.5 pr-3">
                        <span
                          className={`inline-block px-2 py-0.5 rounded text-[11px] font-mono-tabular font-medium ${
                            isPass
                              ? 'bg-[#22C55E]/15 text-[#22C55E]'
                              : 'bg-[#EF4444]/15 text-[#EF4444]'
                          }`}
                        >
                          {rule.outcome}
                        </span>
                      </td>
                      <td className="py-2.5 text-right font-mono-tabular text-[#F49342]">
                        {rule.citation_id}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>

        {/* Right: Extracted Slots & Guard Events */}
        <div className="lg:col-span-5 rounded-2xl bg-[#111114] border border-white/[0.08] p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-medium text-[#F5F3EE]">Extracted Slots & Guards</h2>
              <p className="text-xs text-[#9A9892]">
                Caller role: {latestDebug?.caller_role ?? (proxyMode ? 'proxy_caller' : 'applicant')}
              </p>
            </div>
            <span className="text-xs font-mono-tabular text-[#F49342]">
              {proxyMode || latestDebug?.proxy_mode ? 'Proxy Mode Active' : 'Direct Caller'}
            </span>
          </div>

          {displaySlots.length === 0 ? (
            <div className="py-10 text-center text-xs text-[#9A9892] border border-dashed border-white/[0.08] rounded-xl">
              No slots extracted in this session yet.
            </div>
          ) : (
            <div className="space-y-2.5">
              {displaySlots.map((slot) => (
                <div
                  key={slot.name}
                  className="rounded-xl bg-[#09090B] border border-white/[0.07] p-3 text-xs space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono-tabular text-[#F5F3EE]">{slot.name}</span>
                    <span className="font-mono-tabular text-[#F49342]">
                      {String(slot.value)} {slot.unit ? `(${slot.unit})` : ''}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-3 text-[11px] text-[#9A9892]">
                    <span>
                      {slot.status} · {slot.high_stakes ? 'High-Stakes' : 'Standard'}
                    </span>
                    <div className="flex items-center gap-2">
                      <div className="w-16 h-1.5 rounded-full bg-white/[0.08] overflow-hidden">
                        <div
                          style={{ width: `${Math.round(slot.confidence * 100)}%` }}
                          className="h-full bg-[#22C55E]"
                        />
                      </div>
                      <span className="font-mono-tabular">
                        {Math.round(slot.confidence * 100)}%
                      </span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {guardEvents.length > 0 && (
            <div className="pt-3 border-t border-white/[0.08]">
              <div className="text-[11px] text-[#9A9892] mb-1.5">PII & Boundary Guard Events</div>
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

      {/* Loop 2 Compiler Console + Service Packs 3-Column Board */}
      <div className="rounded-2xl bg-[#111114] border border-white/[0.08] p-5 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-medium text-[#F5F3EE]">
              Loop 2 Agentic Compiler & Service Packs Pipeline
            </h2>
            <p className="text-xs text-[#9A9892]">
              Compile official `.gov.in` circulars into QA-gated STAGING packs and promote to LIVE
            </p>
          </div>
          {compilerBanner && (
            <div
              className={`px-3 py-1.5 rounded-lg text-xs font-mono-tabular ${
                compilerBanner.kind === 'ok'
                  ? 'bg-[#22C55E]/15 text-[#22C55E]'
                  : 'bg-[#EF4444]/15 text-[#EF4444]'
              }`}
            >
              {compilerBanner.text}
            </div>
          )}
        </div>

        {/* Compile Trigger Form */}
        <form
          onSubmit={handleCompile}
          className="rounded-xl bg-[#09090B] border border-white/[0.07] p-4 grid grid-cols-1 md:grid-cols-12 gap-3 items-end"
        >
          <div className="md:col-span-2">
            <label htmlFor="compile-pack-id" className="block text-[11px] text-[#9A9892] mb-1">
              Pack ID
            </label>
            <input
              id="compile-pack-id"
              type="text"
              value={compilePackId}
              onChange={(e) => setCompilePackId(e.target.value)}
              placeholder="e.g. IN-PMK"
              className="w-full rounded-lg bg-[#111114] border border-white/10 px-2.5 py-1.5 text-xs font-mono-tabular text-[#F5F3EE] placeholder:text-[#9A9892]/50"
            />
          </div>
          <div className="md:col-span-3">
            <label htmlFor="compile-service-name" className="block text-[11px] text-[#9A9892] mb-1">
              Official Scheme Name
            </label>
            <input
              id="compile-service-name"
              type="text"
              value={compileServiceName}
              onChange={(e) => setCompileServiceName(e.target.value)}
              placeholder="Scheme name"
              className="w-full rounded-lg bg-[#111114] border border-white/10 px-2.5 py-1.5 text-xs text-[#F5F3EE] placeholder:text-[#9A9892]/50"
            />
          </div>
          <div className="md:col-span-3">
            <label htmlFor="compile-source-url" className="block text-[11px] text-[#9A9892] mb-1">
              Official Portal / PDF URL
            </label>
            <input
              id="compile-source-url"
              type="text"
              value={compileSourceUrl}
              onChange={(e) => setCompileSourceUrl(e.target.value)}
              placeholder="https://example.gov.in/"
              className="w-full rounded-lg bg-[#111114] border border-white/10 px-2.5 py-1.5 text-xs font-mono-tabular text-[#F5F3EE] placeholder:text-[#9A9892]/50"
            />
          </div>
          <div className="md:col-span-2">
            <label htmlFor="compile-raw-text" className="block text-[11px] text-[#9A9892] mb-1">
              Circular Text (optional)
            </label>
            <input
              id="compile-raw-text"
              type="text"
              value={compileRawText}
              onChange={(e) => setCompileRawText(e.target.value)}
              placeholder="Paste circular text…"
              className="w-full rounded-lg bg-[#111114] border border-white/10 px-2.5 py-1.5 text-xs text-[#F5F3EE]"
            />
          </div>
          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={compileBusy}
              className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-[#E8622C] hover:bg-[#F2723E] text-[#09090B] text-xs font-medium cursor-pointer disabled:opacity-60"
            >
              <Sparkles className="w-3.5 h-3.5" />
              {compileBusy ? 'Compiling…' : 'Compile -> STAGING'}
            </button>
          </div>
        </form>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {/* LIVE */}
          <div className="rounded-xl bg-[#09090B] border border-white/[0.07] p-4 space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-[#22C55E]">LIVE (Loop 1 Served)</span>
              <span className="font-mono-tabular text-[#9A9892]">
                {packs?.live.length ?? 0}
              </span>
            </div>
            <div className="space-y-2.5">
              {(packs?.live ?? []).map((p) => (
                <div
                  key={p.pack_id}
                  className="p-3 rounded-lg bg-[#111114] border border-white/[0.06] space-y-1"
                >
                  <div className="flex items-center justify-between text-xs font-mono-tabular">
                    <span className="text-[#F5F3EE]">{p.pack_id}</span>
                    <span className="text-[#9A9892]">v{p.version}</span>
                  </div>
                  <div className="text-xs text-[#9A9892]">{p.name_en ?? p.title}</div>
                  <div className="text-[11px] font-mono-tabular text-[#22C55E]">
                    {p.jurisdiction} {p.hotword_count ? `· ${p.hotword_count} hotwords` : ''}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* STAGING */}
          <div className="rounded-xl bg-[#09090B] border border-white/[0.07] p-4 space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-[#F59E0B]">STAGING (Loop 1 Blocked)</span>
              <span className="font-mono-tabular text-[#9A9892]">
                {stagingPacks.length || packs?.staging.length || 0}
              </span>
            </div>
            <div className="space-y-2.5">
              {(stagingPacks.length > 0
                ? stagingPacks
                : (packs?.staging ?? []).map((id) => ({
                    pack_id: id,
                    filename: `${id}.json`,
                    service_pack: {},
                    qa_report: null,
                  }))
              ).map((entry) => {
                const qa = entry.qa_report;
                const passedTests = qa ? qa.synthetic_tests.filter((t) => t.passed).length : 0;
                const isExpanded = expandedStagingId === entry.pack_id;
                return (
                  <div
                    key={entry.pack_id}
                    className="p-3 rounded-lg bg-[#111114] border border-white/[0.06] space-y-2 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono-tabular text-[#F5F3EE] font-medium">
                        {entry.pack_id}
                      </span>
                      <span className="text-[11px] font-mono-tabular text-[#F59E0B]">
                        {qa
                          ? `Align ${Math.round(qa.citation_alignment_score * 100)}% · QA ${passedTests}/${qa.synthetic_tests.length}`
                          : 'Awaiting sign-off'}
                      </span>
                    </div>
                    <div className="text-[11px] text-[#9A9892]">
                      {String(
                        (entry.service_pack as Record<string, unknown> | undefined)?.name_en ??
                          entry.filename
                      )}
                    </div>
                    <div className="flex items-center gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() => handleApprove(entry.pack_id)}
                        disabled={approvingId === entry.pack_id}
                        className="flex-1 inline-flex items-center justify-center gap-1 px-2.5 py-1.5 rounded bg-[#22C55E]/20 hover:bg-[#22C55E]/30 text-[#22C55E] text-[11px] font-medium cursor-pointer disabled:opacity-50"
                      >
                        <CheckCircle2 className="w-3 h-3" />
                        {approvingId === entry.pack_id ? 'Promoting…' : 'Approve -> LIVE'}
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedStagingId(isExpanded ? null : entry.pack_id)
                        }
                        className="px-2 py-1.5 rounded bg-white/[0.06] hover:bg-white/[0.1] text-[11px] text-[#9A9892] cursor-pointer"
                      >
                        {isExpanded ? 'Hide QA' : 'QA Proof'}
                      </button>
                    </div>
                    {isExpanded && qa && (
                      <div className="pt-2 border-t border-white/[0.06] space-y-1 text-[10px] font-mono-tabular text-[#9A9892] max-h-36 overflow-y-auto">
                        {qa.citation_proofs.map((cp) => (
                          <div key={cp.rule_id} className="flex justify-between gap-2">
                            <span className="truncate">{cp.rule_id}</span>
                            <span className={cp.grounded ? 'text-[#22C55E]' : 'text-[#EF4444]'}>
                              {cp.grounded ? 'GROUNDED' : 'MISSING'}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* QUEUED */}
          <div className="rounded-xl bg-[#09090B] border border-white/[0.07] p-4 space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-[#E8622C]">QUEUED Demand</span>
              <span className="font-mono-tabular text-[#9A9892]">{queueJobs.length}</span>
            </div>
            <div className="space-y-2.5">
              {queueJobs.length === 0 ? (
                <div className="text-[11px] text-[#9A9892] py-4 text-center border border-dashed border-white/[0.06] rounded-lg">
                  Ask Loop 1 for an uncompiled scheme to emit a demand job.
                </div>
              ) : (
                queueJobs.map((job) => (
                  <div
                    key={job.job_id}
                    className="p-3 rounded-lg bg-[#111114] border border-white/[0.06] space-y-1.5"
                  >
                    <div className="flex items-center justify-between text-xs font-mono-tabular">
                      <span className="text-[#F5F3EE]">{job.job_id}</span>
                      <span className="text-[#9A9892]">
                        {job.request_count ? `${job.request_count} reqs` : job.language}
                      </span>
                    </div>
                    <div className="text-xs text-[#9A9892] truncate">
                      {job.detected_topic ?? job.topic ?? job.query}
                    </div>
                    <div className="flex items-center justify-between gap-2 pt-0.5">
                      <span className="text-[11px] font-mono-tabular text-[#F49342]">
                        {job.status}
                      </span>
                      {job.status === 'QUEUED' && (
                        <button
                          type="button"
                          onClick={() => {
                            setCompilePackId(job.pack_id || '');
                            setCompileServiceName(
                              job.detected_topic ?? job.topic ?? job.query ?? ''
                            );
                            setCompileJobId(job.job_id);
                            setCompilerBanner({
                              kind: 'ok',
                              text: `Loaded ${job.job_id} into compiler form — enter Pack ID and official .gov.in URL to compile.`,
                            });
                          }}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded bg-[#E8622C]/20 hover:bg-[#E8622C]/30 text-[#E8622C] text-[10px] font-medium cursor-pointer"
                        >
                          <Play className="w-2.5 h-2.5" />
                          Load
                        </button>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
