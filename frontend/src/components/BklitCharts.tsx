import { useState } from 'react';
import { motion } from 'motion/react';
import type {
  AdminPacksResponse,
  InspectorDebugPayload,
  TelemetryResponse,
} from '../types/contract';

const EDITORIAL_EASE: [number, number, number, number] = [0.85, 0, 0.15, 1];

export function RingChartCard({
  packs,
  stagingCount,
  offline,
}: {
  packs: AdminPacksResponse | null;
  stagingCount: number | null;
  offline: boolean;
}) {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);
  const liveN = packs?.live.length ?? 0;
  const stagingN = stagingCount ?? packs?.staging.length ?? 0;
  const queuedN = packs?.queue.length ?? 0;
  const total = Math.max(1, liveN + stagingN + queuedN);

  const items = [
    { label: 'LIVE Service Packs', count: liveN, color: '#22C55E', pct: Math.round((liveN / total) * 100) },
    { label: 'STAGING (QA-Gated)', count: stagingN, color: '#F49342', pct: Math.round((stagingN / total) * 100) },
    { label: 'QUEUED Demand', count: queuedN, color: '#E8622C', pct: Math.round((queuedN / total) * 100) },
  ];
  const radii = [74, 54, 34];

  return (
    <div className="rounded-2xl bg-[#111114] border border-white/[0.08] p-6 flex flex-col justify-between">
      <div>
        <div className="text-xs font-mono-tabular text-[#9A9892]">
          {offline ? 'Backend Offline' : 'Live · /api/admin/packs'}
        </div>
        <h3 className="mt-1 font-display text-2xl text-[#F5F3EE]">
          Service Pack Pipeline
        </h3>
      </div>

      {!packs ? (
        <div className="my-10 py-10 text-center text-xs text-[#9A9892] border border-dashed border-white/[0.08] rounded-xl">
          {offline
            ? 'Start FastAPI backend to load live pack counts.'
            : 'Loading live pack counts…'}
        </div>
      ) : (
        <div className="my-5 flex items-center justify-center relative">
          <svg viewBox="0 0 200 200" className="w-48 h-48 -rotate-90">
            <defs>
              <filter id="orbGlow" x="-20%" y="-20%" width="140%" height="140%">
                <feGaussianBlur stdDeviation="2.2" result="blur" />
                <feComposite in="SourceGraphic" in2="blur" operator="over" />
              </filter>
            </defs>
            {items.map((m, idx) => {
              const r = radii[idx];
              const c = 2 * Math.PI * r;
              const dash = m.count > 0 ? Math.max(0.04, m.count / total) * c : 0;
              const isActive = hoveredIdx === idx;

              return (
                <g
                  key={m.label}
                  onMouseEnter={() => setHoveredIdx(idx)}
                  onMouseLeave={() => setHoveredIdx(null)}
                  className="cursor-pointer"
                >
                  <circle
                    cx="100"
                    cy="100"
                    r={r}
                    fill="none"
                    stroke="rgba(255,255,255,0.06)"
                    strokeWidth="10"
                  />
                  {dash > 0 && (
                    <motion.circle
                      cx="100"
                      cy="100"
                      r={r}
                      fill="none"
                      stroke={m.color}
                      strokeWidth={isActive ? '12' : '10'}
                      strokeLinecap="round"
                      filter={isActive ? 'url(#orbGlow)' : undefined}
                      initial={{ strokeDasharray: `0 ${c}` }}
                      whileInView={{ strokeDasharray: `${dash} ${c}` }}
                      viewport={{ once: true, amount: 0.4 }}
                      transition={{ duration: 0.8, delay: idx * 0.1, ease: EDITORIAL_EASE }}
                    />
                  )}
                </g>
              );
            })}
          </svg>

          {hoveredIdx !== null && (
            <div className="absolute bottom-1 px-2.5 py-1 rounded-md bg-[#09090B]/95 border border-white/10 text-[11px] font-mono-tabular text-[#F5F3EE] pointer-events-none">
              {items[hoveredIdx].label}: {items[hoveredIdx].count}
            </div>
          )}
        </div>
      )}

      <div className="space-y-2 border-t border-white/[0.07] pt-3">
        {items.map((m, idx) => (
          <div
            key={m.label}
            onMouseEnter={() => setHoveredIdx(idx)}
            onMouseLeave={() => setHoveredIdx(null)}
            className="flex items-center justify-between text-xs cursor-pointer"
          >
            <span className="text-[#9A9892]">{m.label}</span>
            <span className="font-mono-tabular text-[#F5F3EE]">
              {packs ? m.count : '—'}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function LatencyBarChartCard({
  telemetry,
  offline,
}: {
  telemetry: TelemetryResponse | null;
  offline: boolean;
}) {
  const [hovered, setHovered] = useState<number | null>(null);
  const hasTurns = Boolean(telemetry && telemetry.total_turns > 0);
  const avgMs = telemetry?.avg_total_ms ?? 0;
  const medianMs = telemetry?.median_total_ms ?? 0;
  const cachePct = Math.round((telemetry?.cache_hit_rate ?? 0) * 100);
  const maxMs = Math.max(100, avgMs, medianMs);

  const bars = [
    {
      label: 'Avg Turn Latency',
      display: hasTurns ? `${Math.round(avgMs)} ms` : '0 ms',
      pct: hasTurns ? Math.max(6, (avgMs / maxMs) * 100) : 0,
      color: 'bg-[#E8622C]',
    },
    {
      label: 'Median Turn Latency',
      display: hasTurns ? `${Math.round(medianMs)} ms` : '0 ms',
      pct: hasTurns ? Math.max(6, (medianMs / maxMs) * 100) : 0,
      color: 'bg-[#F49342]',
    },
    {
      label: 'TTS Cache Hit Rate',
      display: hasTurns ? `${cachePct}%` : '0%',
      pct: hasTurns ? cachePct : 0,
      color: 'bg-[#22C55E]',
    },
  ];

  return (
    <div className="rounded-2xl bg-[#111114] border border-white/[0.08] p-6 flex flex-col justify-between">
      <div>
        <div className="text-xs font-mono-tabular text-[#9A9892]">
          {offline ? 'Backend Offline' : 'Live · /api/admin/telemetry'}
        </div>
        <h3 className="mt-1 font-display text-2xl text-[#F5F3EE]">
          End-to-End Turn Latency
        </h3>
      </div>

      {!telemetry ? (
        <div className="my-10 py-10 text-center text-xs text-[#9A9892] border border-dashed border-white/[0.08] rounded-xl">
          {offline
            ? 'Start FastAPI backend to load live latency metrics.'
            : 'Loading live latency metrics…'}
        </div>
      ) : !hasTurns ? (
        <div className="my-10 py-10 text-center text-xs text-[#9A9892] border border-dashed border-white/[0.08] rounded-xl">
          No live calls recorded yet. Send a turn in Citizen Voice to measure real latency.
        </div>
      ) : (
        <div className="my-6 space-y-5">
          {bars.map((item, idx) => (
            <div
              key={item.label}
              onMouseEnter={() => setHovered(idx)}
              onMouseLeave={() => setHovered(null)}
              className="space-y-1.5"
            >
              <div className="flex items-center justify-between text-xs">
                <span className="text-[#F5F3EE]">{item.label}</span>
                <span className="font-mono-tabular text-[#9A9892]">{item.display}</span>
              </div>
              <div className="h-2.5 w-full rounded-full bg-white/[0.05] overflow-hidden">
                <motion.div
                  initial={{ scaleX: 0 }}
                  whileInView={{ scaleX: 1 }}
                  viewport={{ once: true, amount: 0.4 }}
                  transition={{ duration: 0.7, delay: idx * 0.08, ease: EDITORIAL_EASE }}
                  style={{ width: `${item.pct}%`, transformOrigin: 'left' }}
                  className={`h-full rounded-full transition-opacity ${item.color} ${
                    hovered !== null && hovered !== idx ? 'opacity-45' : 'opacity-100'
                  }`}
                />
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="border-t border-white/[0.07] pt-3 flex items-center justify-between text-xs">
        <span className="text-[#9A9892]">Recorded Turns</span>
        <span className="font-mono-tabular text-[#F5F3EE]">
          {telemetry ? telemetry.total_turns : '—'}
        </span>
      </div>
    </div>
  );
}

const TECH_STACK = ['Sarvam AI', 'Gemini', 'FastAPI', 'Antigravity', 'React'];

export function UnitEconomicsCard({
  telemetry,
  offline,
  onOpenInspector,
}: {
  telemetry: TelemetryResponse | null;
  offline: boolean;
  onOpenInspector: () => void;
}) {
  const sessions = telemetry?.total_sessions ?? 0;
  const totalInr = telemetry?.total_cost_inr ?? 0;
  const totalUsd = telemetry?.total_cost_usd ?? 0;
  const avgPerSessionInr = sessions > 0 ? totalInr / sessions : 0;

  return (
    <div className="rounded-2xl bg-[#111114] border border-white/[0.08] p-6 flex flex-col justify-between">
      <div>
        <div className="text-xs font-mono-tabular text-[#9A9892]">
          {offline ? 'Backend Offline' : 'Live · /api/admin/telemetry'}
        </div>
        <h3 className="mt-1 font-display text-2xl text-[#F5F3EE]">Measured Journey Cost</h3>

        <div className="mt-6">
          <div className="font-mono-tabular text-4xl sm:text-5xl font-medium tracking-tight text-[#F5F3EE]">
            {telemetry ? `₹${totalInr.toFixed(4)}` : '—'}
          </div>
          <p className="mt-2 text-xs sm:text-sm text-[#9A9892] leading-relaxed">
            {telemetry
              ? telemetry.total_turns > 0
                ? `Cumulative live spend across ${sessions} session(s) and ${telemetry.total_turns} turn(s) ($${totalUsd.toFixed(4)} USD).`
                : 'No live turns billed yet. Costs update automatically after your first live call.'
              : 'Connect to the live FastAPI backend to read real SQLite telemetry spend.'}
          </p>
        </div>

        <div className="mt-6 pt-4 border-t border-white/[0.07] grid grid-cols-2 gap-3 text-xs">
          <div>
            <div className="text-[#9A9892]">Avg / Session</div>
            <div className="mt-0.5 font-mono-tabular text-[#22C55E]">
              {telemetry ? `₹${avgPerSessionInr.toFixed(4)}` : '—'}
            </div>
          </div>
          <div>
            <div className="text-[#9A9892]">Rule Engine Cost</div>
            <div className="mt-0.5 font-mono-tabular text-[#F5F3EE]">₹0.00 (local Python)</div>
          </div>
        </div>
      </div>

      <div className="mt-6 pt-4 border-t border-white/[0.07] space-y-4">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] font-mono-tabular text-[#9A9892]">
          {TECH_STACK.map((item, i) => (
            <span key={item} className="inline-flex items-center gap-3">
              <span>{item}</span>
              {i < TECH_STACK.length - 1 && <span aria-hidden="true">·</span>}
            </span>
          ))}
        </div>

        <button
          type="button"
          onClick={onOpenInspector}
          className="text-xs font-medium text-[#E8622C] hover:text-[#F49342] transition-colors cursor-pointer"
        >
          Inspect Live Telemetry →
        </button>
      </div>
    </div>
  );
}

/* Inspector Charts — Live Session Turns Only */

export function InspectorLatencyBarChart({ turns }: { turns: InspectorDebugPayload[] }) {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  const maxTotal = Math.max(100, ...turns.map((t) => t.latency_ms.total_ms));

  return (
    <div className="rounded-2xl bg-[#111114] border border-white/[0.08] p-5">
      <div className="flex items-center justify-between gap-2 mb-4">
        <div>
          <h3 className="text-sm font-medium text-[#F5F3EE]">Per-Turn Latency Breakdown</h3>
          <p className="text-xs text-[#9A9892]">STT · LLM · FSM · TTS (ms)</p>
        </div>
        <div className="flex items-center gap-3 text-[11px] text-[#9A9892]">
          <span>STT</span>
          <span className="text-[#F49342]">LLM</span>
          <span className="text-[#22C55E]">FSM</span>
          <span className="text-[#E8622C]">TTS</span>
        </div>
      </div>

      {turns.length === 0 ? (
        <div className="h-44 flex items-center justify-center text-xs text-[#9A9892] border border-dashed border-white/[0.08] rounded-xl">
          No live turns recorded in this session yet.
        </div>
      ) : (
        <div className="relative h-44 flex items-end gap-3 pt-4 border-b border-white/[0.08] pb-2 pl-9">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 left-9 flex flex-col justify-between pb-7 pt-4"
          >
            <div className="border-t border-dashed border-white/[0.06] relative">
              <span className="absolute -left-9 -top-2 text-[10px] font-mono-tabular text-[#9A9892]">
                {Math.round(maxTotal)}
              </span>
            </div>
            <div className="border-t border-dashed border-white/[0.06] relative">
              <span className="absolute -left-9 -top-2 text-[10px] font-mono-tabular text-[#9A9892]">
                {Math.round(maxTotal / 2)}
              </span>
            </div>
            <div className="relative">
              <span className="absolute -left-9 -top-2 text-[10px] font-mono-tabular text-[#9A9892]">
                0
              </span>
            </div>
          </div>
          {turns.map((t, idx) => {
            const { stt_ms, llm_ms, fsm_ms, tts_ms, total_ms } = t.latency_ms;
            const heightPct = Math.max(10, (total_ms / maxTotal) * 100);
            const safeTotal = Math.max(1, total_ms);
            return (
              <div
                key={t.turn_index}
                onMouseEnter={() => setHoverIdx(idx)}
                onMouseLeave={() => setHoverIdx(null)}
                className="flex-1 flex flex-col items-center h-full justify-end group relative cursor-pointer z-10"
              >
                {hoverIdx === idx && (
                  <div className="absolute -top-2 z-20 px-2.5 py-1.5 rounded-lg bg-[#09090B] border border-white/15 text-[11px] font-mono-tabular text-[#F5F3EE] whitespace-nowrap shadow-xl">
                    T{t.turn_index}: {total_ms.toFixed(1)}ms (FSM {fsm_ms.toFixed(1)}ms)
                  </div>
                )}
                <motion.div
                  initial={{ scaleY: 0 }}
                  animate={{ scaleY: 1 }}
                  transition={{ duration: 0.45, ease: EDITORIAL_EASE }}
                  style={{ height: `${heightPct}%`, transformOrigin: 'bottom' }}
                  className="w-full max-w-[44px] rounded-t-md overflow-hidden flex flex-col-reverse border border-white/[0.08]"
                >
                  <div
                    style={{ height: `${(stt_ms / safeTotal) * 100}%` }}
                    className="bg-[#9A9892]/60"
                  />
                  <div
                    style={{ height: `${(llm_ms / safeTotal) * 100}%` }}
                    className="bg-[#F49342]"
                  />
                  <div
                    style={{ height: `${Math.max(3, (fsm_ms / safeTotal) * 100)}%` }}
                    className="bg-[#22C55E]"
                  />
                  <div
                    style={{ height: `${(tts_ms / safeTotal) * 100}%` }}
                    className="bg-[#E8622C]"
                  />
                </motion.div>
                <span className="mt-2 text-[11px] font-mono-tabular text-[#9A9892]">
                  T{t.turn_index}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export function InspectorCostLineChart({ turns }: { turns: InspectorDebugPayload[] }) {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  let runningCost = 0;
  const points = turns.map((t) => {
    runningCost += t.cost_inr;
    return {
      turn: t.turn_index,
      ms: t.latency_ms.total_ms,
      cumCost: runningCost,
    };
  });

  const maxMs = Math.max(100, ...points.map((p) => p.ms));
  const w = 360;
  const h = 140;
  const padX = 32;
  const padY = 18;

  const coords = points.map((p, i) => {
    const x =
      points.length === 1
        ? w / 2
        : padX + (i / (points.length - 1)) * (w - padX * 2);
    const y = h - padY - (p.ms / maxMs) * (h - padY * 2);
    return { ...p, x, y };
  });

  const pathD = coords
    .map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`)
    .join(' ');

  return (
    <div className="rounded-2xl bg-[#111114] border border-white/[0.08] p-5">
      <div className="flex items-center justify-between gap-2 mb-4">
        <div>
          <h3 className="text-sm font-medium text-[#F5F3EE]">Turn Latency & Cumulative Cost</h3>
          <p className="text-xs text-[#9A9892]">Total ms trajectory & running INR spend</p>
        </div>
        <div className="text-xs font-mono-tabular text-[#F49342]">
          ₹{runningCost.toFixed(4)}
        </div>
      </div>

      {turns.length === 0 ? (
        <div className="h-44 flex items-center justify-center text-xs text-[#9A9892] border border-dashed border-white/[0.08] rounded-xl">
          No live session cost trajectory yet.
        </div>
      ) : (
        <div className="relative">
          <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-44 overflow-visible">
            <line
              x1={padX}
              y1={padY}
              x2={w - padX}
              y2={padY}
              stroke="rgba(255,255,255,0.06)"
              strokeDasharray="3 3"
            />
            <text
              x={padX - 6}
              y={padY + 3}
              textAnchor="end"
              fill="#9A9892"
              fontSize="9"
              fontFamily="JetBrains Mono, monospace"
            >
              {Math.round(maxMs)}
            </text>
            <line
              x1={padX}
              y1={(h - padY + padY) / 2}
              x2={w - padX}
              y2={(h - padY + padY) / 2}
              stroke="rgba(255,255,255,0.06)"
              strokeDasharray="3 3"
            />
            <text
              x={padX - 6}
              y={(h - padY + padY) / 2 + 3}
              textAnchor="end"
              fill="#9A9892"
              fontSize="9"
              fontFamily="JetBrains Mono, monospace"
            >
              {Math.round(maxMs / 2)}
            </text>
            <line
              x1={padX}
              y1={h - padY}
              x2={w - padX}
              y2={h - padY}
              stroke="rgba(255,255,255,0.08)"
            />
            {coords.length > 1 && (
              <motion.path
                d={pathD}
                fill="none"
                stroke="#E8622C"
                strokeWidth="2.2"
                strokeLinecap="round"
                initial={{ pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: 0.65, ease: EDITORIAL_EASE }}
              />
            )}

            {hoverIdx !== null && coords[hoverIdx] && (
              <line
                x1={coords[hoverIdx].x}
                y1={padY}
                x2={coords[hoverIdx].x}
                y2={h - padY}
                stroke="rgba(255,255,255,0.18)"
                strokeDasharray="3 3"
              />
            )}

            {coords.map((c, idx) => (
              <g
                key={c.turn}
                onMouseEnter={() => setHoverIdx(idx)}
                onMouseLeave={() => setHoverIdx(null)}
                className="cursor-pointer"
              >
                <circle
                  cx={c.x}
                  cy={c.y}
                  r={hoverIdx === idx ? 5.5 : 4}
                  fill="#F49342"
                  stroke="#09090B"
                  strokeWidth="2"
                />
                <text
                  x={c.x}
                  y={h - 2}
                  textAnchor="middle"
                  fill="#9A9892"
                  fontSize="10"
                  fontFamily="JetBrains Mono, monospace"
                >
                  T{c.turn}
                </text>
              </g>
            ))}
          </svg>

          {hoverIdx !== null && coords[hoverIdx] && (
            <div className="mt-1 text-[11px] font-mono-tabular text-[#F5F3EE] flex items-center justify-between">
              <span>Turn {coords[hoverIdx].turn}</span>
              <span>
                {coords[hoverIdx].ms.toFixed(1)} ms · ₹{coords[hoverIdx].cumCost.toFixed(4)}
              </span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
