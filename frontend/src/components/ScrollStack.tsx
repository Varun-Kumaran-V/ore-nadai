import { useRef } from 'react';
import { motion, useScroll, useTransform, type MotionValue } from 'motion/react';

interface StackStep {
  step: string;
  title: string;
  summary: string;
  detail: React.ReactNode;
}

const STEPS: StackStep[] = [
  {
    step: '01',
    title: 'Unstructured Spoken Need',
    summary:
      'Citizens speak naturally with code-switching, background noise, and family proxy context—no menu trees or form jargon.',
    detail: (
      <div className="mt-6 rounded-xl bg-[#09090B] border border-white/[0.08] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex items-end gap-1 h-7" aria-hidden="true">
            {[12, 24, 18, 28, 14, 22, 16, 26, 12].map((h, i) => (
              <span
                key={i}
                style={{ height: `${h}px` }}
                className="w-1 rounded-full bg-[#E8622C]/80"
              />
            ))}
          </div>
          <div className="text-sm text-[#F5F3EE]">
            “Enga amma widow pension venum, Madurai…”
          </div>
        </div>
        <div className="text-xs font-mono-tabular text-[#F49342] whitespace-nowrap">
          proxy_mode: true · Saaras v4 codemix
        </div>
      </div>
    ),
  },
  {
    step: '02',
    title: 'Missing-Info Gate',
    summary:
      'The state machine confirms what was already heard and asks strictly one crisp question at a time for any missing statutory input.',
    detail: (
      <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="rounded-xl bg-[#09090B] border border-white/[0.08] p-4">
          <div className="text-xs text-[#9A9892]">Confirmed</div>
          <div className="mt-1 text-sm font-medium text-[#22C55E] tabular-nums">
            Applicant Age: 52 · District: Madurai
          </div>
        </div>
        <div className="rounded-xl bg-[#09090B] border border-white/[0.08] p-4">
          <div className="text-xs text-[#9A9892]">Missing Gate (1 Question)</div>
          <div className="mt-1 text-sm font-medium text-[#F59E0B]">
            Monthly or annual household income?
          </div>
        </div>
      </div>
    ),
  },
  {
    step: '03',
    title: 'Deterministic Rules & Citations',
    summary:
      'Zero LLM math. Eligibility is computed strictly by a Python RuleEngine linked to verifiable government order clause IDs.',
    detail: (
      <div className="mt-6 rounded-xl bg-[#09090B] border border-white/[0.08] p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="font-mono-tabular text-sm text-[#F5F3EE]">
          ₹60,000 ≤ ₹72,000 <span className="text-[#22C55E] ml-2">→ PASS</span>
        </div>
        <div className="text-xs font-mono-tabular text-[#9A9892]">
          Rule TN-DWP-INCOME-CAP · Clause TN-SWD-DWP-03
        </div>
      </div>
    ),
  },
  {
    step: '04',
    title: 'Draft Form & Referral',
    summary:
      'Produces a bilingual watermarked draft application, personalized prerequisite checks, and a ready-to-scan e-Sevai / CSC handoff card.',
    detail: (
      <div className="mt-6 rounded-xl bg-[#09090B] border border-white/[0.08] p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="text-xs font-mono-tabular text-[#F5F3EE]">
          DRAFT / MOCK APPLICATION — NOT OFFICIALLY SUBMITTED
        </div>
        <div className="text-xs text-[#F49342]">e-Sevai REV-114 · CSC Handoff Ready</div>
      </div>
    ),
  },
];

function StackCard({
  item,
  index,
  total,
  progress,
}: {
  item: StackStep;
  index: number;
  total: number;
  progress: MotionValue<number>;
}) {
  const start = index / total;
  const end = 1;
  const targetScale = 1 - (total - 1 - index) * 0.035;
  const scale = useTransform(progress, [start, end], [1, targetScale]);
  const opacity = useTransform(progress, [start, end], [1, 0.72 + index * 0.07]);

  return (
    <motion.div
      style={{
        scale,
        opacity,
        top: `calc(14vh + ${index * 18}px)`,
      }}
      className="sticky rounded-2xl bg-[#111114] border border-white/[0.09] p-7 sm:p-10 shadow-[0_24px_60px_rgba(0,0,0,0.55)]"
    >
      <div className="flex items-baseline justify-between gap-4">
        <span className="font-mono-tabular text-xs text-[#E8622C]">{item.step}</span>
        <span className="text-xs text-[#9A9892]">Step {index + 1} of {total}</span>
      </div>
      <h3 className="mt-3 font-display text-3xl sm:text-4xl text-[#F5F3EE] tracking-tight">
        {item.title}
      </h3>
      <p className="mt-2.5 text-sm sm:text-base text-[#9A9892] max-w-2xl leading-relaxed">
        {item.summary}
      </p>
      {item.detail}
    </motion.div>
  );
}

export function ScrollStack() {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ['start start', 'end end'],
  });

  return (
    <div ref={containerRef} className="relative space-y-10 pb-16">
      {STEPS.map((item, idx) => (
        <StackCard
          key={item.step}
          item={item}
          index={idx}
          total={STEPS.length}
          progress={scrollYProgress}
        />
      ))}
    </div>
  );
}
