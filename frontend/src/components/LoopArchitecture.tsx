import { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';

type LoopKey = 'loop1' | 'loop2';

interface LoopNode {
  id: string;
  label: string;
  sub: string;
}

const LOOP_DATA: Record<
  LoopKey,
  {
    title: string;
    description: string;
    nodes: LoopNode[];
  }
> = {
  loop1: {
    title: 'Sub-second voice runtime with zero LLM math',
    description:
      'Audio streams into Sarvam Saaras v4, Gemini extracts structured slots only, and a deterministic Python FSM computes statutory verdicts.',
    nodes: [
      { id: 'mic', label: 'Citizen Audio', sub: '16kHz PCM16' },
      { id: 'stt', label: 'Saaras v4 STT', sub: 'codemix + hotwords' },
      { id: 'extract', label: 'Slot Extractor', sub: 'Gemini structured JSON' },
      { id: 'fsm', label: 'Python FSM', sub: 'RuleEngine <5ms' },
      { id: 'tts', label: 'Bulbul v4 TTS', sub: '<250ms + barge-in' },
    ],
  },
  loop2: {
    title: 'Self-expanding circular compiler with human promotion',
    description:
      'Unmet citizen demand queues an agentic circular parser that compiles official G.O.s into STAGING packs, runs synthetic QA, and awaits sign-off.',
    nodes: [
      { id: 'demand', label: 'Demand Queue', sub: 'Unmatched schemes' },
      { id: 'fetch', label: 'Official Circulars', sub: 'G.O. / Gazette PDF' },
      { id: 'compile', label: 'Pack Compiler', sub: 'Rules + DocGraph' },
      { id: 'qa', label: 'Synthetic QA', sub: 'Edge-case harness' },
      { id: 'gate', label: 'STAGING → LIVE', sub: 'Human approval gate' },
    ],
  },
};

export function LoopArchitecture() {
  const [activeLoop, setActiveLoop] = useState<LoopKey>('loop1');
  const current = LOOP_DATA[activeLoop];

  return (
    <div className="space-y-6">
      {/* Interactive Loop Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div
          role="tablist"
          aria-label="Architecture loops"
          className="inline-flex items-center p-1 rounded-full bg-[#111114] border border-white/[0.08]"
        >
          {(
            [
              { id: 'loop1', label: 'Loop 1: Live Citizen Runtime' },
              { id: 'loop2', label: 'Loop 2: Agentic Service Compiler' },
            ] as const
          ).map((tab) => {
            const active = activeLoop === tab.id;
            return (
              <button
                key={tab.id}
                role="tab"
                type="button"
                aria-selected={active}
                onClick={() => setActiveLoop(tab.id)}
                className={`relative px-4 py-2 text-xs sm:text-sm font-medium rounded-full transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  active ? 'text-[#09090B]' : 'text-[#9A9892] hover:text-[#F5F3EE]'
                }`}
              >
                {active && (
                  <motion.span
                    layoutId="loop-tab"
                    transition={{ type: 'spring', stiffness: 250, damping: 26 }}
                    className="absolute inset-0 rounded-full bg-[#E8622C]"
                  />
                )}
                <span className="relative z-10">{tab.label}</span>
              </button>
            );
          })}
        </div>

        <p className="text-xs sm:text-sm text-[#9A9892] max-w-md">{current.description}</p>
      </div>

      {/* Horizontal Interactive Pipeline Diagram */}
      <div className="rounded-2xl bg-[#111114] border border-white/[0.08] p-6 sm:p-8 overflow-hidden">
        <AnimatePresence mode="wait">
          <motion.div
            key={activeLoop}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
          >
            <div className="text-xs font-mono-tabular text-[#F49342] mb-6">
              {current.title}
            </div>

            <div className="relative grid grid-cols-1 md:grid-cols-5 gap-4 items-center">
              {/* Animated SVG signal line behind desktop nodes */}
              <svg
                aria-hidden="true"
                className="hidden md:block absolute left-[8%] right-[8%] top-1/2 -translate-y-1/2 w-[84%] h-6 pointer-events-none"
                viewBox="0 0 800 24"
                preserveAspectRatio="none"
              >
                <line
                  x1="0"
                  y1="12"
                  x2="800"
                  y2="12"
                  stroke="rgba(255,255,255,0.10)"
                  strokeWidth="1.5"
                />
                <motion.line
                  x1="0"
                  y1="12"
                  x2="800"
                  y2="12"
                  stroke="url(#pulseGrad)"
                  strokeWidth="2.5"
                  strokeDasharray="110 690"
                  animate={{ strokeDashoffset: [800, 0] }}
                  transition={{ duration: 2.6, repeat: Infinity, ease: 'linear' }}
                />
                <defs>
                  <linearGradient id="pulseGrad" x1="0" y1="0" x2="1" y2="0">
                    <stop offset="0%" stopColor="#E8622C" stopOpacity="0" />
                    <stop offset="50%" stopColor="#F49342" stopOpacity="1" />
                    <stop offset="100%" stopColor="#E8622C" stopOpacity="0" />
                  </linearGradient>
                </defs>
              </svg>

              {current.nodes.map((node, idx) => (
                <motion.div
                  key={node.id}
                  initial={{ opacity: 0, scale: 0.96 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ delay: idx * 0.05, duration: 0.25 }}
                  className="relative z-10 rounded-xl bg-[#09090B] border border-white/[0.09] px-4 py-4 hover:border-[#E8622C]/50 transition-colors"
                >
                  <div className="text-[11px] font-mono-tabular text-[#9A9892]">
                    0{idx + 1}
                  </div>
                  <div className="mt-1 text-sm font-medium text-[#F5F3EE] whitespace-nowrap truncate">
                    {node.label}
                  </div>
                  <div className="mt-0.5 text-xs text-[#9A9892] truncate">{node.sub}</div>
                </motion.div>
              ))}
            </div>
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}
