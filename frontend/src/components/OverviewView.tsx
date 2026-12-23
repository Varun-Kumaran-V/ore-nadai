import { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, useScroll, useTransform } from 'motion/react';
import type { AppView, LanguageCode } from '../types/contract';
import { VoiceOrb } from './VoiceOrb';
import { CardSwap } from './CardSwap';
import { ScrollStack } from './ScrollStack';
import { LoopArchitecture } from './LoopArchitecture';
import { MagicBento } from './MagicBento';
import {
  LatencyBarChartCard,
  RingChartCard,
  UnitEconomicsCard,
} from './BklitCharts';

interface OverviewViewProps {
  onNavigate: (view: AppView) => void;
  onRunVoiceSample: (utterance: string, language: LanguageCode) => void;
}

const WHISPERS = [
  {
    lang: 'Tamil',
    text: '“என் கணவர் இறந்து இரண்டு மாதம் ஆச்சு, எனக்கு விதவை ஓய்வூதியம் கிடைக்குமா?”',
  },
  {
    lang: 'Tanglish',
    text: '“College scholarship-ku urgent-aa income certificate venum, eppadi apply panradhu?”',
  },
  {
    lang: 'Hindi',
    text: '“मेरी किसान किस्त रुकी हुई है, पोर्टल पर लैंड सीडिंग नहीं दिख रहा है।”',
  },
  {
    lang: 'Hinglish',
    text: '“Main apni mummy ke liye old age pension check kar raha hoon, age 63 hai.”',
  },
];

export function OverviewView({ onNavigate, onRunVoiceSample }: OverviewViewProps) {
  const heroRef = useRef<HTMLElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: heroRef,
    offset: ['start start', 'end start'],
  });

  const orbScale = useTransform(scrollYProgress, [0, 0.9], [1, 0.72]);
  const orbOpacity = useTransform(scrollYProgress, [0, 0.85], [1, 0.12]);
  const [whisperIdx, setWhisperIdx] = useState(0);

  useEffect(() => {
    const id = window.setInterval(() => {
      setWhisperIdx((prev) => (prev + 1) % WHISPERS.length);
    }, 4200);
    return () => window.clearInterval(id);
  }, []);

  const currentWhisper = WHISPERS[whisperIdx];

  return (
    <div className="relative text-[#F5F3EE]">
      {/* SLIDE 1 — HERO STAGE */}
      <section
        ref={heroRef}
        className="min-h-screen relative flex flex-col items-center justify-center overflow-hidden px-6 pt-24 pb-16"
      >
        <motion.div
          style={{ scale: orbScale, opacity: orbOpacity }}
          className="relative flex flex-col items-center justify-center"
        >
          {/* Ambient radial aura behind Orb */}
          <div
            aria-hidden="true"
            className="absolute w-[420px] h-[420px] rounded-full bg-[#E8622C]/[0.08] blur-[90px] pointer-events-none"
          />

          <div className="relative flex items-center justify-center">
            <VoiceOrb
              size={300}
              mode="idle"
              followCursor
              onClick={() => onNavigate('citizen')}
              ariaLabel="Launch Citizen Voice assistant"
            />
          </div>
        </motion.div>

        <div className="relative z-10 -mt-4 max-w-3xl mx-auto text-center">
          <h1
            style={{
              fontSize: 'clamp(3.25rem, 6.5vw, 5.5rem)',
              lineHeight: 1.02,
              letterSpacing: '-0.025em',
              textWrap: 'balance',
            }}
            className="font-display font-normal text-[#F5F3EE]"
          >
            Public services, <span className="italic text-[#F49342]">spoken</span> simply.
          </h1>

          <p className="mt-5 text-base sm:text-lg text-[#9A9892] max-w-lg mx-auto leading-relaxed">
            Voice-first navigation in Tamil, Tanglish, Hindi & Hinglish—from unstructured need to
            verified checklist and draft application.
          </p>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-5">
            <button
              type="button"
              onClick={() => onNavigate('citizen')}
              className="bg-[#E8622C] hover:bg-[#F2723E] text-[#09090B] font-medium rounded-full px-7 py-3.5 text-sm transition-colors cursor-pointer whitespace-nowrap"
            >
              Start Speaking
            </button>

            <a
              href="#architecture"
              className="text-sm text-[#9A9892] hover:text-[#F5F3EE] transition-colors whitespace-nowrap"
            >
              Explore Architecture ↓
            </a>
          </div>

          {/* Quiet cycling whisper line */}
          <div className="mt-10 h-10 flex items-center justify-center">
            <AnimatePresence mode="wait">
              <motion.p
                key={whisperIdx}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
                className="text-xs sm:text-sm text-[#9A9892] text-center max-w-xl"
              >
                <span className="text-[#F49342] mr-2">{currentWhisper.lang}</span>
                <span>{currentWhisper.text}</span>
              </motion.p>
            </AnimatePresence>
          </div>
        </div>
      </section>

      {/* SLIDE 2 — REAL INDIAN VOICES (CardSwap) */}
      <section className="max-w-6xl mx-auto py-28 sm:py-32 px-6 border-t border-white/[0.06]">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-14 items-center">
          <div className="lg:col-span-5 space-y-4">
            <div className="text-xs font-mono-tabular text-[#E8622C]">Real Indian Voices</div>
            <h2 className="font-display text-4xl sm:text-5xl text-[#F5F3EE] leading-[1.08] tracking-tight">
              Built for how India actually speaks.
            </h2>
            <p className="text-sm sm:text-base text-[#9A9892] leading-relaxed">
              Citizens rarely speak in clean form fields. They switch mid-sentence between Tamil,
              Hindi, and English—and often call on behalf of an aging parent.
            </p>
            <p className="text-sm text-[#9A9892] leading-relaxed">
              VaaniSeva separates proxy callers from applicants and turns messy spoken intent into
              statutory precision.
            </p>
          </div>

          <div className="lg:col-span-7">
            <CardSwap onRunUtterance={onRunVoiceSample} />
          </div>
        </div>
      </section>

      {/* SLIDE 3 — END-TO-END JOURNEY (ScrollStack) */}
      <section className="max-w-5xl mx-auto py-24 sm:py-28 px-6 border-t border-white/[0.06]">
        <div className="mb-14 max-w-2xl">
          <div className="text-xs font-mono-tabular text-[#E8622C]">End-to-End Journey</div>
          <h2 className="mt-2 font-display text-4xl sm:text-5xl text-[#F5F3EE] leading-[1.08] tracking-tight">
            From spoken anxiety to verified readiness.
          </h2>
        </div>

        <ScrollStack />
      </section>

      {/* SLIDE 4 — TWO-LOOP ARCHITECTURE & NOVELTY */}
      <section
        id="architecture"
        className="max-w-6xl mx-auto py-24 sm:py-28 px-6 border-t border-white/[0.06] space-y-12"
      >
        <div className="max-w-2xl">
          <div className="text-xs font-mono-tabular text-[#E8622C]">Two-Loop Architecture</div>
          <h2 className="mt-2 font-display text-4xl sm:text-5xl text-[#F5F3EE] leading-[1.08] tracking-tight">
            Deterministic today. Self-expanding tomorrow.
          </h2>
        </div>

        <LoopArchitecture />
        <MagicBento />
      </section>

      {/* SLIDE 5 — MEASURED PROOF & UNIT ECONOMICS */}
      <section className="max-w-6xl mx-auto py-24 sm:py-28 px-6 border-t border-white/[0.06] space-y-12">
        <div className="max-w-2xl">
          <div className="text-xs font-mono-tabular text-[#E8622C]">Measured Proof</div>
          <h2 className="mt-2 font-display text-4xl sm:text-5xl text-[#F5F3EE] leading-[1.08] tracking-tight">
            Engineered for population scale.
          </h2>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <RingChartCard />
          <LatencyBarChartCard />
          <UnitEconomicsCard onOpenInspector={() => onNavigate('inspector')} />
        </div>
      </section>

      {/* SLIDE 6 — MINIMAL CLOSING STAGE */}
      <section className="border-t border-white/[0.06] py-28 px-6">
        <div className="max-w-3xl mx-auto text-center flex flex-col items-center">
          <VoiceOrb
            size={120}
            mode="idle"
            followCursor={false}
            onClick={() => onNavigate('citizen')}
            ariaLabel="Launch Citizen Voice"
          />

          <h2 className="mt-6 font-display text-4xl sm:text-5xl text-[#F5F3EE] tracking-tight">
            Ready to test a real citizen journey?
          </h2>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
            <button
              type="button"
              onClick={() => onNavigate('citizen')}
              className="bg-[#E8622C] hover:bg-[#F2723E] text-[#09090B] font-medium rounded-full px-7 py-3.5 text-sm transition-colors cursor-pointer whitespace-nowrap"
            >
              Launch Citizen Voice
            </button>
            <button
              type="button"
              onClick={() => onNavigate('inspector')}
              className="rounded-full border border-white/15 bg-[#111114] hover:bg-[#17171B] text-[#F5F3EE] font-medium px-6 py-3.5 text-sm transition-colors cursor-pointer whitespace-nowrap"
            >
              Open Judge Inspector
            </button>
          </div>

          <p className="mt-16 text-xs text-[#9A9892]">
            Unofficial citizen preparation assistant. Never guarantees official approval or collects
            OTPs.
          </p>
        </div>
      </section>
    </div>
  );
}
