import { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { ArrowLeft, ArrowRight } from 'lucide-react';

export interface VoiceCardItem {
  id: string;
  label: string;
  utterance: string;
  contextNote: string;
  packId: string;
}

const VOICE_CARDS: VoiceCardItem[] = [
  {
    id: 'tamil-pension',
    label: 'Tamil · Old age pension',
    utterance: 'அம்மாவுக்கு முதியோர் பென்ஷன் ரெண்டு மாசமா வரல, மதுரை',
    contextNote: 'Reads the proof you share and finds why the payment failed.',
    packId: 'PENSION',
  },
  {
    id: 'mixed-gas',
    label: 'Tamil + English · Gas subsidy',
    utterance: 'Gas subsidy varala, reason enna-nu theriyala',
    contextNote: 'Checks this year’s refill limit and the Aadhaar scan rule.',
    packId: 'LPG',
  },
  {
    id: 'mixed-ration',
    label: 'Hindi + English · Ration',
    utterance: 'Mera ration band ho gaya, dukaan wala nahi de raha',
    contextNote: 'Finds out whether the card is blocked, unused or waiting for e-KYC.',
    packId: 'RATION',
  },
  {
    id: 'hindi-pmkisan',
    label: 'Hindi · PM-KISAN',
    utterance: 'पापा को पीएम किसान की किस्त नहीं आई',
    contextNote: 'Checks e-KYC, land records, family rule and the last payment date.',
    packId: 'PM-KISAN',
  },
];

interface CardSwapProps {
  onRunUtterance: (utterance: string) => void;
}

export function CardSwap({ onRunUtterance }: CardSwapProps) {
  const [order, setOrder] = useState<number[]>([0, 1, 2, 3]);
  const [hovered, setHovered] = useState(false);

  const rotateNext = () => {
    setOrder((prev) => [...prev.slice(1), prev[0]]);
  };

  const rotatePrev = () => {
    setOrder((prev) => [prev[prev.length - 1], ...prev.slice(0, -1)]);
  };

  const bringToFront = (idx: number) => {
    setOrder((prev) => {
      const pos = prev.indexOf(idx);
      if (pos <= 0) return prev;
      return [...prev.slice(pos), ...prev.slice(0, pos)];
    });
  };

  return (
    <div
      className="relative flex flex-col items-center lg:items-end lg:pr-6"
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <div className="relative w-full max-w-[440px] h-[300px] sm:h-[320px] select-none">
        <AnimatePresence initial={false}>
          {order.map((cardIdx, stackPos) => {
            const card = VOICE_CARDS[cardIdx];
            const isFront = stackPos === 0;
            const offsetY = stackPos * (hovered ? 16 : 11);
            const offsetX = stackPos * (hovered ? 12 : 6);
            const scale = 1 - stackPos * 0.055;
            const rotateZ = stackPos * (hovered ? 1.8 : 1.0);
            const opacity = 1 - stackPos * 0.16;

            return (
              <motion.div
                key={card.id}
                style={{
                  zIndex: VOICE_CARDS.length - stackPos,
                  originX: 0.5,
                  originY: 0.8,
                }}
                initial={{ scale: 0.9, opacity: 0, y: 24 }}
                animate={{
                  x: offsetX,
                  y: offsetY,
                  scale,
                  rotate: rotateZ,
                  opacity,
                }}
                exit={{ x: -240, opacity: 0, rotate: -8 }}
                transition={{ type: 'spring', stiffness: 230, damping: 24 }}
                drag={isFront ? 'x' : false}
                dragConstraints={{ left: 0, right: 0 }}
                dragElastic={0.45}
                onDragEnd={(_, info) => {
                  if (Math.abs(info.offset.x) > 75 || Math.abs(info.velocity.x) > 380) {
                    rotateNext();
                  }
                }}
                onClick={() => {
                  if (!isFront) bringToFront(cardIdx);
                }}
                className={`absolute inset-0 rounded-2xl border p-6 sm:p-7 flex flex-col justify-between transition-colors ${
                  isFront
                    ? 'bg-[#17171B] border-white/15 shadow-[0_24px_60px_rgba(0,0,0,0.65)] cursor-grab active:cursor-grabbing'
                    : 'bg-[#111114] border-white/[0.08] cursor-pointer hover:border-white/15'
                }`}
              >
                <div>
                  <div className="flex items-center justify-between gap-3 text-xs text-[#9A9892]">
                    <span className="font-medium text-[#F49342]">{card.label}</span>
                    <span className="font-mono-tabular">{card.packId}</span>
                  </div>

                  <p className="mt-5 font-display text-2xl sm:text-[26px] leading-[1.22] text-[#F5F3EE] italic">
                    “{card.utterance}”
                  </p>
                </div>

                <div className="pt-4 border-t border-white/[0.07] flex items-center justify-between gap-3">
                  <span className="text-xs text-[#9A9892] line-clamp-2">{card.contextNote}</span>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onRunUtterance(card.utterance);
                    }}
                    className="px-3.5 py-2 rounded-full bg-[#E8622C] hover:bg-[#F2723E] text-[#09090B] text-xs font-medium whitespace-nowrap shrink-0 transition-colors cursor-pointer"
                  >
                    Run in Citizen Voice →
                  </button>
                </div>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>

      {/* Controls below deck */}
      <div className="mt-10 flex items-center gap-3 w-full max-w-[440px] justify-between">
        <span className="text-xs text-[#9A9892]">
          Drag card or select a voice sample ({order[0] + 1} / {VOICE_CARDS.length})
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={rotatePrev}
            aria-label="Previous voice sample"
            className="w-9 h-9 rounded-full border border-white/10 bg-[#111114] hover:bg-[#17171B] flex items-center justify-center text-[#F5F3EE] transition-colors cursor-pointer"
          >
            <ArrowLeft className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={rotateNext}
            aria-label="Next voice sample"
            className="w-9 h-9 rounded-full border border-white/10 bg-[#111114] hover:bg-[#17171B] flex items-center justify-center text-[#F5F3EE] transition-colors cursor-pointer"
          >
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
