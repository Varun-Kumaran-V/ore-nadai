import { useState } from 'react';
import { motion } from 'motion/react';
import type { InspectorDebugPayload } from '../types/contract';

const EDITORIAL_EASE: [number, number, number, number] = [0.85, 0, 0.15, 1];

interface RingMetric {
  label: string;
  vaani: number;
  baseline: number;
}

const RING_METRICS: RingMetric[] = [
  { label: 'Eligibility Accuracy', vaani: 99, baseline: 68 },
  { label: 'Citation Fidelity', vaani: 100, baseline: 54 },
  { label: 'Boundary Safety', vaani: 100, baseline: 72 },
];

export function RingChartCard() {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);
  const radii = [74, 54, 34];

  return (
    <div className="rounded-2xl bg-[#111114] border border-white/[0.08] p-6 flex flex-col justify-between">
      <div>
        <div className="text-xs font-mono-tabular text-[#9A9892]">Benchmark · 60 Edge Cases</div>
        <h3 className="mt-1 font-display text-2xl text-[#F5F3EE]">
          Deterministic vs. Raw LLM
        </h3>
      </div>

      <div className="my-5 flex items-center justify-center relative">
        <svg viewBox="0 0 200 200" className="w-48 h-48 -rotate-90">
          <defs>
            <filter id="orbGlow" x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="2.2" result="blur" />
              <feComposite in="SourceGraphic" in2="blur" operator="over" />
            </filter>
          </defs>
          {RING_METRICS.map((m, idx) => {
            const r = radii[idx];
            const c = 2 * Math.PI * r;
            const vaaniDash = (m.vaani / 100) * c;
            const baseDash = (m.baseline / 100) * c;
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
                {/* Raw LLM baseline ring */}
                <circle
                  cx="100"
                  cy="100"
                  r={r}
                  fill="none"
                  stroke="rgba(154,152,146,0.28)"
                  strokeWidth="10"
                  strokeDasharray={`${baseDash} ${c}`}
                  strokeLinecap="round"
                />
                {/* VaaniSeva animated ring */}
                <motion.circle
                  cx="100"
                  cy="100"
                  r={r}
                  fill="none"
                  stroke={idx === 0 ? '#E8622C' : idx === 1 ? '#F49342' : '#22C55E'}
                  strokeWidth={isActive ? '12' : '10'}
                  strokeLinecap="round"
                  filter={isActive ? 'url(#orbGlow)' : undefined}
                  initial={{ strokeDasharray: `0 ${c}` }}
                  whileInView={{ strokeDasharray: `${vaaniDash} ${c}` }}
                  viewport={{ once: true, amount: 0.4 }}
                  transition={{ duration: 0.9, delay: idx * 0.12, ease: EDITORIAL_EASE }}
                />
              </g>
            );
          })}
        </svg>

        {hoveredIdx !== null && (
          <div className="absolute bottom-1 px-2.5 py-1 rounded-md bg-[#09090B]/95 border border-white/10 text-[11px] font-mono-tabular text-[#F5F3EE] pointer-events-none">
            {RING_METRICS[hoveredIdx].label}: {RING_METRICS[hoveredIdx].vaani}% vs{' '}
            {RING_METRICS[hoveredIdx].baseline}%
          </div>
        )}
      </div>

      <div className="space-y-2 border-t border-white/[0.07] pt-3">
        {RING_METRICS.map((m, idx) => (
          <div
            key={m.label}
            onMouseEnter={() => setHoveredIdx(idx)}
            onMouseLeave={() => setHoveredIdx(null)}
            className="flex items-center justify-between text-xs cursor-pointer"
          >
            <span className="text-[#9A9892]">{m.label}</span>
            <span className="font-mono-tabular text-[#F5F3EE]">
              {m.vaani}% <span className="text-[#9A9892]">/ {m.baseline}%</span>
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

interface LatencyStage {
  stage: string;
  ms: number;
  note: string;
}

const STAGE_LATENCIES: LatencyStage[] = [
  { stage: 'Saaras v4 STT', ms: 198, note: 'codemix streaming' },
  { stage: 'Gemini Slot Parse', ms: 295, note: 'structured JSON' },
  { stage: 'Python FSM + Rules', ms: 3, note: 'deterministic <5ms' },
  { stage: 'Bulbul v4 Flash TTS', ms: 210, note: 'first-byte audio' },
];

export function LatencyBarChartCard() {
  const [hovered, setHovered] = useState<number | null>(null);
  const maxMs = 340;

  return (
    <div className="rounded-2xl bg-[#111114] border border-white/[0.08] p-6 flex flex-col justify-between">
      <div>
        <div className="text-xs font-mono-tabular text-[#9A9892]">Pipeline Timing · Median</div>
        <h3 className="mt-1 font-display text-2xl text-[#F5F3EE]">
          End-to-End Turn Latency
        </h3>
      </div>

      <div className="my-6 space-y-4">
        {STAGE_LATENCIES.map((item, idx) => {
          const pct = Math.max(4, (item.ms / maxMs) * 100);
          return (
            <div
              key={item.stage}
              onMouseEnter={() => setHovered(idx)}
              onMouseLeave={() => setHovered(null)}
              className="space-y-1.5"
            >
              <div className="flex items-center justify-between text-xs">
                <span className="text-[#F5F3EE]">{item.stage}</span>
                <span className="font-mono-tabular text-[#9A9892]">
                  {item.ms < 5 ? '<5 ms' : `${item.ms} ms`}
                </span>
              </div>
              <div className="h-2.5 w-full rounded-full bg-white/[0.05] overflow-hidden">
                <motion.div
                  initial={{ scaleX: 0 }}
                  whileInView={{ scaleX: 1 }}
                  viewport={{ once: true, amount: 0.4 }}
                  transition={{ duration: 0.75, delay: idx * 0.08, ease: EDITORIAL_EASE }}
                  style={{ width: `${pct}%`, transformOrigin: 'left' }}
                  className={`h-full rounded-full transition-opacity ${
                    item.ms < 10
                      ? 'bg-[#22C55E]'
                      : idx === 1
                        ? 'bg-[#F49342]'
                        : 'bg-[#E8622C]'
                  } ${hovered !== null && hovered !== idx ? 'opacity-45' : 'opacity-100'}`}
                />
              </div>
            </div>
          );
        })}
      </div>

      <div className="border-t border-white/[0.07] pt-3 flex items-center justify-between text-xs">
        <span className="text-[#9A9892]">Total Voice Turn</span>
        <span className="font-mono-tabular text-[#F5F3EE]">~706 ms (cached prompts &lt;490 ms)</span>
      </div>
    </div>
  );
}

const TECH_STACK = ['Sarvam AI', 'Gemini', 'FastAPI', 'Antigravity', 'React'];

export function UnitEconomicsCard({ onOpenInspector }: { onOpenInspector: () => void }) {
  return (
    <div className="rounded-2xl bg-[#111114] border border-white/[0.08] p-6 flex flex-col justify-between">
      <div>
        <div className="text-xs font-mono-tabular text-[#9A9892]">Population Scale Economics</div>
        <h3 className="mt-1 font-display text-2xl text-[#F5F3EE]">Cost per Citizen Journey</h3>

        <div className="mt-6">
          <div className="font-mono-tabular text-4xl sm:text-5xl font-medium tracking-tight text-[#F5F3EE]">
            ₹1.00–₹2.50
          </div>
          <p className="mt-2 text-xs sm:text-sm text-[#9A9892] leading-relaxed">
            Target full 3-minute voice consultation including STT, slot extraction, and cached TTS
            audio playback.
          </p>
        </div>

        <div className="mt-6 pt-4 border-t border-white/[0.07] grid grid-cols-2 gap-3 text-xs">
          <div>
            <div className="text-[#9A9892]">TTS Cache Savings</div>
            <div className="mt-0.5 font-mono-tabular text-[#22C55E]">~68% static prompts</div>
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

/* Inspector Charts */

export function InspectorLatencyBarChart({ turns }: { turns: InspectorDebugPayload[] }) {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  const displayTurns =
    turns.length > 0
      ? turns
      : [
          {
            turn_index: 1,
            latency_ms: { stt_ms: 198, llm_ms: 295, fsm_ms: 2, tts_ms: 120, total_ms: 615 },
          },
          {
            turn_index: 2,
            latency_ms: { stt_ms: 184, llm_ms: 270, fsm_ms: 2, tts_ms: 1.5, total_ms: 457.5 },
          },
          {
            turn_index: 3,
            latency_ms: { stt_ms: 0, llm_ms: 255, fsm_ms: 2.3, tts_ms: 1.2, total_ms: 258.5 },
          },
        ];

  const maxTotal = Math.max(800, ...displayTurns.map((t) => t.latency_ms.total_ms));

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

      <div className="relative h-44 flex items-end gap-3 pt-4 border-b border-white/[0.08] pb-2 pl-9">
        {/* Y-axis scale labels & hairline grid */}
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
        {displayTurns.map((t, idx) => {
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
                transition={{ duration: 0.55, ease: EDITORIAL_EASE }}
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
    </div>
  );
}

export function InspectorCostLineChart({ turns }: { turns: InspectorDebugPayload[] }) {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  const rawTurns =
    turns.length > 0
      ? turns
      : [
          { turn_index: 1, latency_ms: { total_ms: 615 }, cost_inr: 0.018 },
          { turn_index: 2, latency_ms: { total_ms: 457.5 }, cost_inr: 0.016 },
          { turn_index: 3, latency_ms: { total_ms: 258.5 }, cost_inr: 0.014 },
        ];

  let runningCost = 0;
  const points = rawTurns.map((t) => {
    runningCost += t.cost_inr;
    return {
      turn: t.turn_index,
      ms: t.latency_ms.total_ms,
      cumCost: runningCost,
    };
  });

  const maxMs = Math.max(700, ...points.map((p) => p.ms));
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
              transition={{ duration: 0.75, ease: EDITORIAL_EASE }}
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
    </div>
  );
}
