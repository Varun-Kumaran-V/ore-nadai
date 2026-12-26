import { useRef, useState } from 'react';
import { motion } from 'motion/react';
import type { TelemetryResponse } from '../types/contract';

interface MagicBentoProps {
  liveCount: number | null;
  stagingCount: number | null;
  telemetry: TelemetryResponse | null;
}

interface BentoCardItem {
  id: string;
  title: string;
  subtitle: string;
  metric: string;
  span: 1 | 2;
}

export function MagicBento({ liveCount, stagingCount, telemetry }: MagicBentoProps) {
  const gridRef = useRef<HTMLDivElement | null>(null);
  const [pointer, setPointer] = useState<{ x: number; y: number; active: boolean }>({
    x: -999,
    y: -999,
    active: false,
  });
  const [ripple, setRipple] = useState<{ id: number; x: number; y: number } | null>(null);

  const latencyMetric =
    telemetry && telemetry.total_turns > 0
      ? `${Math.round(telemetry.median_total_ms)} ms median turn`
      : telemetry
        ? '0 live turns yet'
        : 'Backend offline';

  const packMetric =
    liveCount !== null && stagingCount !== null
      ? `${liveCount} LIVE · ${stagingCount} STAGING packs`
      : 'Backend offline';

  const bentoItems: BentoCardItem[] = [
    {
      id: 'fsm',
      title: 'A Reason Needs Proof',
      subtitle:
        'Gemini only picks out what the caller said. Plain Python rules find the reason, and only when a proof shows it.',
      metric: '21 reasons, 16 proof questions',
      span: 2,
    },
    {
      id: 'speech',
      title: 'Indian Code-Mix Speech',
      subtitle:
        'Sarvam Saaras v4 (codemix + dynamic Service Pack hotwords) paired with Bulbul v4 Flash audio playback.',
      metric: latencyMetric,
      span: 1,
    },
    {
      id: 'guard',
      title: 'Authority & PII Guard',
      subtitle:
        'Automatic redaction of Aadhaar digits & OTPs before storage; blocks official-approval claims on every turn.',
      metric: 'Zero unredacted PII policy',
      span: 1,
    },
    {
      id: 'compile',
      title: 'Compile-Then-Serve Scaling',
      subtitle:
        'Loop 2 compiles official government circulars into STAGING service packs verified by synthetic QA and human sign-off.',
      metric: packMetric,
      span: 2,
    },
  ];

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const rect = gridRef.current?.getBoundingClientRect();
    if (!rect) return;
    setPointer({
      x: e.clientX - rect.left,
      y: e.clientY - rect.top,
      active: true,
    });
  };

  const handleClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = gridRef.current?.getBoundingClientRect();
    if (!rect) return;
    setRipple({
      id: Date.now(),
      x: e.clientX - rect.left,
      y: e.clientY - rect.top,
    });
  };

  return (
    <div
      ref={gridRef}
      onPointerMove={handlePointerMove}
      onPointerLeave={() => setPointer((p) => ({ ...p, active: false }))}
      onClick={handleClick}
      className="relative grid grid-cols-1 md:grid-cols-3 gap-4 overflow-hidden rounded-2xl"
    >
      {/* Unified 300px radial border & surface spotlight */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 transition-opacity duration-300 z-20"
        style={{
          opacity: pointer.active ? 1 : 0,
          background: `radial-gradient(300px circle at ${pointer.x}px ${pointer.y}px, rgba(232, 98, 44, 0.14), transparent 75%)`,
        }}
      />

      {ripple && (
        <motion.span
          key={ripple.id}
          aria-hidden="true"
          initial={{ opacity: 0.45, scale: 0 }}
          animate={{ opacity: 0, scale: 3.5 }}
          transition={{ duration: 0.65, ease: [0.16, 1, 0.3, 1] }}
          style={{
            left: ripple.x - 40,
            top: ripple.y - 40,
          }}
          className="pointer-events-none absolute w-20 h-20 rounded-full border border-[#F49342]/40 z-20"
        />
      )}

      {bentoItems.map((item) => (
        <div
          key={item.id}
          className={`relative z-10 rounded-2xl bg-[#111114] border border-white/[0.08] p-6 sm:p-7 flex flex-col justify-between transition-colors hover:border-[#E8622C]/35 ${
            item.span === 2 ? 'md:col-span-2' : 'md:col-span-1'
          }`}
        >
          <div>
            <div className="text-xs font-mono-tabular text-[#F49342]">{item.metric}</div>
            <h3 className="mt-2 font-display text-2xl sm:text-3xl text-[#F5F3EE]">
              {item.title}
            </h3>
            <p className="mt-2.5 text-sm text-[#9A9892] leading-relaxed max-w-xl">
              {item.subtitle}
            </p>
          </div>
        </div>
      ))}
    </div>
  );
}
