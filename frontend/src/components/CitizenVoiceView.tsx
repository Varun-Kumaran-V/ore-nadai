import { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import {
  AlertTriangle,
  BookOpen,
  Check,
  ChevronLeft,
  ChevronRight,
  Keyboard,
  Languages,
  Phone,
  Printer,
  RotateCcw,
  Send,
  ShieldCheck,
  Sun,
  Volume2,
  X,
} from 'lucide-react';
import type {
  AssistantResponsePayload,
  ConnectionStatus,
  DocPlan,
  FSMState,
  MockForm,
  SlotRecord,
} from '../types/contract';
import {
  arrayBufferToBase64,
  base64ToArrayBuffer,
  computeRms,
  encodeWavPcm16,
  mergeFloat32Chunks,
} from '../utils/audio';
import { PhotoButton } from './PhotoButton';
import { replyLang, SupportCaseCard } from './SupportCaseCard';
import { VoiceOrb, type OrbMode } from './VoiceOrb';

interface CitizenVoiceViewProps {
  fsmState: FSMState;
  connectionStatus: ConnectionStatus;
  lowLiteracyMode: boolean;
  sunlightMode: boolean;
  onToggleSunlight: () => void;
  onSetSlowAudio: (lowLiteracy: boolean) => void;
  onSendText: (text: string) => void;
  onSendAudioChunk: (audioBase64: string) => void;
  onSendPhoto: (file: File) => Promise<void>;
  onUpdateSlot: (
    slots: Record<string, { value: string | number | boolean; unit?: string | null }>
  ) => void;
  onCancelTts: () => void;
  onOpenCitation: (citationId: string) => void;
  onResumeFromTrust: () => void;
  onNewCall: () => void;
  userTranscript: string | null;
  assistantResponse: AssistantResponsePayload | null;
  slots: Record<string, SlotRecord>;
  eligibilityVerdict: string | null;
  docPlan: DocPlan | null;
  mockForm: MockForm | null;
  pendingAudioOut: { audioBase64: string; format: string; key: number } | null;
  ttsCancelledSignal: number;
}

const PROGRESS_STEPS = ['Problem', 'Questions', 'Confirm', 'Answer'];
const SUPPORT_ANSWERS = {
  ta: { yes: 'ஆமா, சரி', no: 'இல்ல, தப்பா இருக்கு' },
  hi: { yes: 'हाँ, सही है', no: 'नहीं, ग़लत है' },
  en: { yes: 'Yes, correct', no: 'No, something is wrong' },
};
// Live search and speech can take a few seconds. After this the orb is free again.
const LONGEST_WAIT_MS = 30000;

function getStepIndex(state: FSMState): number {
  switch (state) {
    case 'INTAKE':
    case 'DISAMBIGUATE':
    case 'MULTIMODAL_FALLBACK':
      return 0;
    case 'SLOT_FILL':
      return 1;
    case 'CONFIRM':
    case 'ELIGIBILITY_EVAL':
      return 2;
    case 'DOC_CHECK':
    case 'PREREQUISITE_PLAN':
    case 'MOCK_FORM_OR_REFERRAL':
    case 'COMPLETE':
      return 3;
    default:
      return 2;
  }
}

export function CitizenVoiceView({
  fsmState,
  connectionStatus,
  lowLiteracyMode,
  sunlightMode,
  onToggleSunlight,
  onSetSlowAudio,
  onSendText,
  onSendAudioChunk,
  onSendPhoto,
  onUpdateSlot,
  onCancelTts,
  onOpenCitation,
  onResumeFromTrust,
  onNewCall,
  userTranscript,
  assistantResponse,
  slots,
  eligibilityVerdict,
  docPlan,
  mockForm,
  pendingAudioOut,
  ttsCancelledSignal,
}: CitizenVoiceViewProps) {
  const [orbMode, setOrbMode] = useState<OrbMode>('idle');
  const [micVolume, setMicVolume] = useState(0);
  const [keyboardOpen, setKeyboardOpen] = useState(false);
  const [textDraft, setTextDraft] = useState('');
  const [micError, setMicError] = useState<string | null>(null);
  const [editingSlotKey, setEditingSlotKey] = useState<string | null>(null);
  const [editSlotValue, setEditSlotValue] = useState('');
  const [editSlotUnit, setEditSlotUnit] = useState<string>('');
  const [formTab, setFormTab] = useState<'draft' | 'handoff'>('draft');
  const [chunkIdx, setChunkIdx] = useState(0);
  const [checkedDocs, setCheckedDocs] = useState<Record<string, boolean>>({});

  // WebAudio capture refs
  const audioCtxRef = useRef<AudioContext | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const chunksRef = useRef<Float32Array[]>([]);
  const activeAudioSourceRef = useRef<AudioBufferSourceNode | null>(null);
  const playbackCtxRef = useRef<AudioContext | null>(null);

  // Auto-open keyboard input on MULTIMODAL_FALLBACK
  useEffect(() => {
    if (fsmState === 'MULTIMODAL_FALLBACK') {
      setKeyboardOpen(true);
    }
  }, [fsmState]);

  // Reset audio chunk index when doc plan changes
  useEffect(() => {
    setChunkIdx(0);
  }, [assistantResponse?.audio_chunks_plan]);

  // The reply has arrived, so stop showing "Checking…"
  useEffect(() => {
    setOrbMode((mode) => (mode === 'processing' ? 'idle' : mode));
  }, [assistantResponse]);

  const waitForReply = () => {
    setOrbMode('processing');
    window.setTimeout(() => {
      setOrbMode((mode) => (mode === 'processing' ? 'idle' : mode));
    }, LONGEST_WAIT_MS);
  };

  const sendPhoto = async (file: File) => {
    if (connectionStatus === 'offline') {
      setMicError('Backend offline — start uvicorn on :8000 and click Retry above.');
      return;
    }
    if (orbMode === 'speaking') stopPlayback(true);
    setMicError(null);
    waitForReply();
    try {
      await onSendPhoto(file);
    } catch {
      setOrbMode('idle');
      setMicError('That file could not be opened as a photo. Try another one.');
    }
  };

  const stopPlayback = (notifyServer: boolean) => {
    if (activeAudioSourceRef.current) {
      try {
        activeAudioSourceRef.current.stop();
      } catch {
        // ignore
      }
      activeAudioSourceRef.current = null;
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    setOrbMode((prev) => (prev === 'speaking' ? 'idle' : prev));
    if (notifyServer) {
      onCancelTts();
    }
  };

  useEffect(() => {
    stopPlayback(false);
  }, [ttsCancelledSignal]);

  // Play incoming WAV base64 audio_out
  useEffect(() => {
    if (!pendingAudioOut?.audioBase64) return;
    let cancelled = false;

    const playWav = async () => {
      try {
        stopPlayback(false);
        const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        if (!playbackCtxRef.current) {
          playbackCtxRef.current = new Ctx();
        }
        const ctx = playbackCtxRef.current;
        if (ctx.state === 'suspended') {
          await ctx.resume();
        }
        const buf = base64ToArrayBuffer(pendingAudioOut.audioBase64);
        const audioBuffer = await ctx.decodeAudioData(buf.slice(0));
        if (cancelled) return;

        const src = ctx.createBufferSource();
        src.buffer = audioBuffer;
        src.connect(ctx.destination);
        activeAudioSourceRef.current = src;
        setOrbMode('speaking');

        src.onended = () => {
          if (activeAudioSourceRef.current === src) {
            activeAudioSourceRef.current = null;
            setOrbMode('idle');
          }
        };
        src.start(0);
      } catch {
        setOrbMode('idle');
      }
    };

    playWav();
    return () => {
      cancelled = true;
    };
  }, [pendingAudioOut]);

  const stopRecordingAndSend = async () => {
    if (processorRef.current) {
      processorRef.current.disconnect();
      processorRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    const sampleRate = audioCtxRef.current?.sampleRate ?? 16000;
    if (audioCtxRef.current) {
      await audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }

    const merged = mergeFloat32Chunks(chunksRef.current);
    chunksRef.current = [];
    setMicVolume(0);
    waitForReply();

    const wavBuffer = encodeWavPcm16(merged, sampleRate);
    const b64 = arrayBufferToBase64(wavBuffer);
    onSendAudioChunk(b64);
  };

  const startRecording = async () => {
    setMicError(null);
    if (orbMode === 'speaking') {
      stopPlayback(true);
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setMicError('Microphone unavailable in this browser. Use the keyboard input below.');
      setKeyboardOpen(true);
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          noiseSuppression: true,
          echoCancellation: true,
          autoGainControl: true,
        },
      });
      streamRef.current = stream;

      const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new Ctx({ sampleRate: 16000 });
      audioCtxRef.current = ctx;

      const source = ctx.createMediaStreamSource(stream);
      const processor = ctx.createScriptProcessor(2048, 1, 1);
      processorRef.current = processor;
      chunksRef.current = [];

      processor.onaudioprocess = (e) => {
        const input = e.inputBuffer.getChannelData(0);
        chunksRef.current.push(new Float32Array(input));
        const rms = computeRms(input);
        setMicVolume(Math.min(1, rms * 6.5));
      };

      source.connect(processor);
      processor.connect(ctx.destination);
      setOrbMode('listening');
    } catch {
      setMicError('Microphone permission declined. Use the keyboard input below.');
      setKeyboardOpen(true);
      setOrbMode('idle');
    }
  };

  const handleOrbClick = () => {
    if (connectionStatus === 'offline') {
      setMicError('Backend offline — start uvicorn on :8000 and click Retry above.');
      return;
    }
    if (orbMode === 'speaking') {
      // Instant <=300ms barge-in
      stopPlayback(true);
      return;
    }
    if (orbMode === 'listening') {
      stopRecordingAndSend();
      return;
    }
    startRecording();
  };

  const handleSendTextSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (connectionStatus === 'offline') {
      setMicError('Backend offline — start uvicorn on :8000 and click Retry above.');
      return;
    }
    const trimmed = textDraft.trim();
    if (!trimmed) return;
    if (orbMode === 'speaking') stopPlayback(true);
    waitForReply();
    onSendText(trimmed);
    setTextDraft('');
  };

  const openSlotEditor = (slot: SlotRecord) => {
    setEditingSlotKey(slot.name);
    setEditSlotValue(String(slot.value ?? ''));
    setEditSlotUnit(slot.unit ?? '');
  };

  const submitSlotEdit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingSlotKey) return;
    const numericVal = Number(editSlotValue);
    const finalVal =
      editSlotValue.trim() !== '' && !Number.isNaN(numericVal)
        ? numericVal
        : editSlotValue.trim();

    onUpdateSlot({
      [editingSlotKey]: {
        value: finalVal,
        unit: editSlotUnit.trim() || null,
      },
    });
    setEditingSlotKey(null);
  };

  const speakChunkLocal = (items: string[]) => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(items.join('. '));
    utter.rate = 0.82;
    setOrbMode('speaking');
    utter.onend = () => setOrbMode('idle');
    window.speechSynthesis.speak(utter);
  };

  const activeStep = getStepIndex(fsmState);
  const slotList = Object.values(slots).filter((slot) => slot.name !== 'is_proxy_caller');
  const supportCase = assistantResponse?.support_case;
  const confirmsSupport = assistantResponse?.response_intent === 'support_confirm';
  const supportAnswers = SUPPORT_ANSWERS[replyLang(assistantResponse?.language)];
  const activeChunks = assistantResponse?.audio_chunks_plan ?? [];

  // Theme tokens supporting optional Sunlight High-Contrast Mode
  const pageBg = sunlightMode ? 'bg-[#FAF8F5] text-[#141413]' : 'bg-[#09090B] text-[#F5F3EE]';
  const cardSurface = sunlightMode
    ? 'bg-white border-[#141413]/12 text-[#141413] shadow-sm'
    : 'bg-[#111114] border-white/[0.08] text-[#F5F3EE]';
  const subSurface = sunlightMode
    ? 'bg-[#FAF8F5] border-[#141413]/10 text-[#141413]'
    : 'bg-[#09090B] border-white/[0.08] text-[#F5F3EE]';
  const mutedText = sunlightMode ? 'text-[#57534E]' : 'text-[#9A9892]';
  const accentBg = sunlightMode
    ? 'bg-[#D44E1A] hover:bg-[#B84114] text-white'
    : 'bg-[#E8622C] hover:bg-[#F2723E] text-[#09090B]';
  const accentText = sunlightMode ? 'text-[#D44E1A]' : 'text-[#F49342]';

  const isOffline = connectionStatus === 'offline';

  const statusLabel = isOffline
    ? 'Backend offline — start uvicorn on :8000'
    : orbMode === 'listening'
      ? 'Listening — tap Orb to send'
      : orbMode === 'speaking'
        ? 'Speaking — tap Orb to interrupt'
        : orbMode === 'processing'
          ? 'Checking…'
          : 'Tap the Orb to speak';

  return (
    <div className={`min-h-screen transition-colors duration-200 ${pageBg}`}>
      <div className="max-w-3xl mx-auto pt-24 pb-20 px-4 sm:px-6 space-y-6">
        {/* Compact Top Utility Bar */}
        <div
          className={`rounded-2xl border px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-3 ${cardSurface}`}
        >
          {/* The language is picked from what the caller says, so there is nothing to choose */}
          <span className="flex items-center gap-2 text-sm font-medium">
            <Languages className="w-4 h-4 text-[#E8622C]" />
            தமிழ் · हिन्दी · English
          </span>

          {/* Slow Audio + Sunlight Mode Toggles */}
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => {
                stopPlayback(true);
                onNewCall();
              }}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                sunlightMode
                  ? 'border-black/15 text-[#57534E]'
                  : 'border-white/10 text-[#9A9892] hover:text-[#F5F3EE]'
              }`}
            >
              <RotateCcw className="w-3.5 h-3.5" />
              New Call
            </button>

            <button
              type="button"
              role="switch"
              aria-checked={lowLiteracyMode}
              onClick={() => onSetSlowAudio(!lowLiteracyMode)}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                lowLiteracyMode
                  ? 'border-[#E8622C] text-[#E8622C] bg-[#E8622C]/10'
                  : sunlightMode
                    ? 'border-black/15 text-[#57534E]'
                    : 'border-white/10 text-[#9A9892] hover:text-[#F5F3EE]'
              }`}
            >
              <Volume2 className="w-3.5 h-3.5" />
              Slow Audio
            </button>

            <button
              type="button"
              role="switch"
              aria-checked={sunlightMode}
              onClick={onToggleSunlight}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                sunlightMode
                  ? 'border-[#D44E1A] text-[#D44E1A] bg-[#D44E1A]/10'
                  : 'border-white/10 text-[#9A9892] hover:text-[#F5F3EE]'
              }`}
            >
              <Sun className="w-3.5 h-3.5" />
              Sunlight Mode
            </button>
          </div>
        </div>

        {/* Minimal 5-Step Progress Indicator */}
        <div className="flex items-center justify-between gap-2 px-1">
          {PROGRESS_STEPS.map((label, idx) => {
            const done = idx < activeStep;
            const current = idx === activeStep;
            return (
              <div key={label} className="flex-1 flex flex-col items-center gap-1.5">
                <div
                  className={`h-1 w-full rounded-full transition-colors ${
                    done
                      ? 'bg-[#22C55E]'
                      : current
                        ? 'bg-[#E8622C]'
                        : sunlightMode
                          ? 'bg-black/10'
                          : 'bg-white/10'
                  }`}
                />
                <span
                  className={`text-[11px] font-medium ${
                    current
                      ? accentText
                      : done
                        ? 'text-[#22C55E]'
                        : mutedText
                  }`}
                >
                  {label}
                </span>
              </div>
            );
          })}
        </div>

        {/* Central Interactive VoiceOrb */}
        <div className="flex flex-col items-center justify-center pt-2">
          <VoiceOrb
            size={210}
            mode={orbMode}
            volume={micVolume}
            followCursor={false}
            onClick={handleOrbClick}
            ariaLabel={statusLabel}
          />

          <div className="mt-2 flex items-center gap-3">
            <span className={`text-xs font-medium ${mutedText}`}>{statusLabel}</span>
            <button
              type="button"
              onClick={() => setKeyboardOpen((v) => !v)}
              aria-label="Toggle keyboard text input"
              aria-expanded={keyboardOpen}
              className={`p-1.5 rounded-full border transition-colors cursor-pointer ${
                keyboardOpen
                  ? 'border-[#E8622C] text-[#E8622C]'
                  : sunlightMode
                    ? 'border-black/15 text-[#57534E] hover:text-[#141413]'
                    : 'border-white/10 text-[#9A9892] hover:text-[#F5F3EE]'
              }`}
            >
              <Keyboard className="w-3.5 h-3.5" />
            </button>
            <PhotoButton
              iconOnly
              label="Send a photo of an SMS, passbook or status page"
              onPick={sendPhoto}
              className={`p-1.5 ${
                sunlightMode
                  ? 'border-black/15 text-[#57534E] hover:text-[#141413]'
                  : 'border-white/10 text-[#9A9892] hover:text-[#F5F3EE]'
              }`}
            />
          </div>

          {micError && <p className="mt-2 text-xs text-[#F59E0B] text-center">{micError}</p>}

          {/* Sleek Single-Line Keyboard Input Bar */}
          <AnimatePresence>
            {keyboardOpen && (
              <motion.div
                initial={{ opacity: 0, y: -6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                className="w-full mt-4 space-y-2.5"
              >
                <form onSubmit={handleSendTextSubmit} className="flex items-center gap-2">
                  <label htmlFor="citizen-text-input" className="sr-only">
                    Type in Tamil, Hindi or English
                  </label>
                  <input
                    id="citizen-text-input"
                    type="text"
                    value={textDraft}
                    onChange={(e) => setTextDraft(e.target.value)}
                    placeholder="தமிழ், हिन्दी, English, எப்படி வேணா type பண்ணுங்க"
                    className={`flex-1 rounded-full border px-4 py-2.5 text-sm focus:outline-none focus:border-[#E8622C] ${
                      sunlightMode
                        ? 'bg-white border-black/15 text-[#141413] placeholder:text-[#78716C]'
                        : 'bg-[#111114] border-white/15 text-[#F5F3EE] placeholder:text-[#9A9892]'
                    }`}
                  />
                  <button
                    type="submit"
                    disabled={isOffline}
                    aria-label="Send message"
                    className={`px-4 py-2.5 rounded-full text-sm font-medium inline-flex items-center gap-1.5 whitespace-nowrap shrink-0 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${accentBg}`}
                  >
                    <Send className="w-3.5 h-3.5" />
                    Send
                  </button>
                </form>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Clean Live Caption Block */}
        <div className={`rounded-2xl border p-6 space-y-3 ${cardSurface}`}>
          {userTranscript && (
            <div className={`text-xs truncate ${mutedText}`}>You: “{userTranscript}”</div>
          )}

          <p className={`text-xl sm:text-[22px] leading-[1.45] font-normal ${!assistantResponse?.text ? mutedText : ''}`}>
            {assistantResponse?.text ??
              (isOffline
                ? 'Backend offline — start uvicorn on :8000 and click Retry.'
                : 'சொல்லுங்க, என்ன ஆச்சு? बताइए, क्या हुआ? Tell me what happened.')}
          </p>

          {/* Clickable Citation Pills */}
          {assistantResponse?.citations && assistantResponse.citations.length > 0 && (
            <div className="pt-2 flex flex-wrap items-center gap-2">
              <span className={`text-xs ${mutedText}`}>Sources:</span>
              {assistantResponse.citations.map((cid) => (
                <button
                  key={cid}
                  type="button"
                  onClick={() => onOpenCitation(cid)}
                  className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-mono-tabular border transition-colors cursor-pointer ${
                    sunlightMode
                      ? 'border-[#D44E1A]/30 text-[#D44E1A] hover:bg-[#D44E1A]/10'
                      : 'border-[#F49342]/30 text-[#F49342] hover:bg-[#F49342]/10'
                  }`}
                >
                  <BookOpen className="w-3 h-3" />
                  {cid}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Confirmed Slot Chips (Click any to edit via update_slot) */}
        {slotList.length > 0 && fsmState !== 'EMERGENCY_ESCALATE' && (
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`text-xs ${mutedText}`}>Confirmed details (tap to edit):</span>
              {slotList.map((slot) => (
                <button
                  key={slot.name}
                  type="button"
                  onClick={() => openSlotEditor(slot)}
                  className={`px-3 py-1 rounded-full text-xs border transition-colors cursor-pointer ${
                    sunlightMode
                      ? 'bg-white border-black/15 text-[#141413] hover:border-[#D44E1A]'
                      : 'bg-[#17171B] border-white/10 text-[#F5F3EE] hover:border-[#E8622C]'
                  }`}
                >
                  <span className={mutedText}>{slot.name.replace(/_/g, ' ')}: </span>
                  <span className="font-mono-tabular font-medium">
                    {String(slot.value)} {slot.unit ?? ''}
                  </span>
                </button>
              ))}
            </div>

            {editingSlotKey && (
              <form
                onSubmit={submitSlotEdit}
                className={`rounded-xl border p-3.5 flex flex-wrap items-center gap-2 ${cardSurface}`}
              >
                <span className="text-xs font-mono-tabular text-[#E8622C]">
                  {editingSlotKey}
                </span>
                <input
                  type="text"
                  value={editSlotValue}
                  onChange={(e) => setEditSlotValue(e.target.value)}
                  aria-label="New slot value"
                  className={`px-3 py-1.5 rounded-lg border text-xs font-mono-tabular w-32 focus:outline-none focus:border-[#E8622C] ${subSurface}`}
                />
                <input
                  type="text"
                  value={editSlotUnit}
                  onChange={(e) => setEditSlotUnit(e.target.value)}
                  placeholder="unit (e.g. monthly)"
                  aria-label="Slot unit"
                  className={`px-3 py-1.5 rounded-lg border text-xs font-mono-tabular w-36 focus:outline-none focus:border-[#E8622C] ${subSurface}`}
                />
                <button
                  type="submit"
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${accentBg}`}
                >
                  Update & Recompute
                </button>
                <button
                  type="button"
                  onClick={() => setEditingSlotKey(null)}
                  aria-label="Cancel edit"
                  className={`p-1.5 rounded-lg ${mutedText}`}
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              </form>
            )}
          </div>
        )}

        {/* What the support case needs next, or its reason and fix */}
        {supportCase && (
          <SupportCaseCard
            supportCase={supportCase}
            language={assistantResponse?.language}
            theme={{ cardSurface, subSurface, mutedText, accentBg }}
            onSendPhoto={sendPhoto}
          />
        )}
        {confirmsSupport && (
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => {
                waitForReply();
                onSendText(supportAnswers.yes);
              }}
              className={`px-6 py-3 rounded-full text-base font-medium cursor-pointer ${accentBg}`}
            >
              {supportAnswers.yes}
            </button>
            <button
              type="button"
              onClick={() => {
                waitForReply();
                onSendText(supportAnswers.no);
              }}
              className={`px-6 py-3 rounded-full text-base font-medium border cursor-pointer ${cardSurface}`}
            >
              {supportAnswers.no}
            </button>
          </div>
        )}

        {/* Single Focused State Card */}
        <AnimatePresence mode="wait">
          <motion.div
            key={fsmState}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
          >
            {/* DISAMBIGUATE or MULTIMODAL_FALLBACK */}
            {(fsmState === 'DISAMBIGUATE' || fsmState === 'MULTIMODAL_FALLBACK') &&
              assistantResponse?.candidates && (
                <div className={`rounded-2xl border p-5 space-y-3 ${cardSurface}`}>
                  <div className={`text-xs font-medium ${mutedText}`}>
                    Or apply for something new
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {assistantResponse.candidates.map((cand) => (
                      <button
                        key={cand.pack_id}
                        type="button"
                        onClick={() => onSendText(cand.title)}
                        className={`text-left rounded-xl border p-4 transition-colors cursor-pointer ${subSurface} hover:border-[#E8622C]`}
                      >
                        <div className="text-xs font-mono-tabular text-[#E8622C]">
                          {cand.pack_id}
                        </div>
                        <div className="mt-1 text-sm font-medium">{cand.title}</div>
                        {cand.local_title && (
                          <div className={`text-xs mt-0.5 ${mutedText}`}>{cand.local_title}</div>
                        )}
                        <p className={`mt-2 text-xs ${mutedText}`}>{cand.summary}</p>
                      </button>
                    ))}
                  </div>
                </div>
              )}

            {/* CONFIRM */}
            {fsmState === 'CONFIRM' && !confirmsSupport && (
              <div className={`rounded-2xl border p-6 space-y-4 ${cardSurface}`}>
                <div className="text-xs font-mono-tabular text-[#F49342]">
                  Confirm High-Stakes Details
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  {slotList.slice(0, 3).map((s) => (
                    <div key={s.name} className={`rounded-xl border p-3 ${subSurface}`}>
                      <div className={`text-[11px] ${mutedText}`}>
                        {s.name.replace(/_/g, ' ')}
                      </div>
                      <div className="mt-1 text-base font-mono-tabular font-medium">
                        {String(s.value)} {s.unit ?? ''}
                      </div>
                    </div>
                  ))}
                </div>
                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <button
                    type="button"
                    onClick={() => onSendText('Yes, correct')}
                    className={`px-5 py-2.5 rounded-full text-sm font-medium cursor-pointer ${accentBg}`}
                  >
                    Yes, Correct
                  </button>
                  {slotList[0] && (
                    <button
                      type="button"
                      onClick={() => openSlotEditor(slotList[0])}
                      className={`px-5 py-2.5 rounded-full text-sm font-medium border cursor-pointer ${
                        sunlightMode
                          ? 'border-black/15 text-[#141413]'
                          : 'border-white/15 text-[#F5F3EE] hover:bg-white/[0.05]'
                      }`}
                    >
                      Edit Detail
                    </button>
                  )}
                </div>
              </div>
            )}

            {/* ELIGIBILITY_EVAL */}
            {fsmState === 'ELIGIBILITY_EVAL' && (
              <div className={`rounded-2xl border p-6 space-y-4 ${cardSurface}`}>
                <div className="flex items-center justify-between gap-3">
                  <span
                    className={`px-3 py-1 rounded-full text-xs font-mono-tabular font-medium ${
                      eligibilityVerdict === 'ELIGIBLE'
                        ? 'bg-[#22C55E]/15 text-[#22C55E]'
                        : eligibilityVerdict === 'PROVISIONAL'
                          ? 'bg-[#F59E0B]/15 text-[#F59E0B]'
                          : 'bg-[#EF4444]/15 text-[#EF4444]'
                    }`}
                  >
                    {eligibilityVerdict ?? 'EVALUATED'}
                  </span>
                  <span className={`text-xs font-mono-tabular ${mutedText}`}>
                    {assistantResponse?.active_pack_id}
                  </span>
                </div>

                {docPlan?.warnings && docPlan.warnings.length > 0 && (
                  <div className="rounded-xl bg-[#EF4444]/10 border border-[#EF4444]/25 p-3.5 text-xs text-[#EF4444] space-y-1">
                    {docPlan.warnings.map((w, i) => (
                      <div key={i}>
                        {typeof w === 'string'
                          ? w
                          : `${w.message_en}${w.remediation_en ? ` — ${w.remediation_en}` : ''}`}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* DOC_CHECK / PREREQUISITE_PLAN / MOCK_FORM_OR_REFERRAL / COMPLETE */}
            {(fsmState === 'DOC_CHECK' ||
              fsmState === 'PREREQUISITE_PLAN' ||
              fsmState === 'MOCK_FORM_OR_REFERRAL' ||
              fsmState === 'COMPLETE') && (
              <div className="space-y-5">
                {/* Prerequisite Steps */}
                {docPlan && docPlan.steps.length > 0 && (
                  <div className={`rounded-2xl border p-5 space-y-3 ${cardSurface}`}>
                    <div className="text-xs font-mono-tabular text-[#F59E0B]">
                      Prerequisite Sequence Required
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      {docPlan.steps.map((step) => (
                        <div key={step.step_number} className={`rounded-xl border p-4 ${subSurface}`}>
                          <div className="text-xs font-mono-tabular text-[#E8622C]">
                            Step {step.step_number} · {step.pack_id}
                          </div>
                          <div className="mt-1 text-sm font-medium">{step.title}</div>
                          <p className={`mt-1 text-xs ${mutedText}`}>{step.reason}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Document Checklist */}
                {docPlan && docPlan.required_documents.length > 0 && (
                  <div className={`rounded-2xl border p-5 space-y-3 ${cardSurface}`}>
                    <div className="flex items-center justify-between gap-2">
                      <h2 className="text-sm font-medium">Personalized Document Checklist</h2>
                      {eligibilityVerdict && (
                        <span
                          className={`text-xs font-mono-tabular font-medium ${
                            eligibilityVerdict === 'ELIGIBLE'
                              ? 'text-[#22C55E]'
                              : eligibilityVerdict === 'PROVISIONAL'
                                ? 'text-[#F59E0B]'
                                : 'text-[#EF4444]'
                          }`}
                        >
                          {eligibilityVerdict}
                        </span>
                      )}
                    </div>

                    {docPlan.warnings.map((w, i) => (
                      <div
                        key={i}
                        className="rounded-xl bg-[#F59E0B]/10 border border-[#F59E0B]/25 p-3 text-xs text-[#F59E0B]"
                      >
                        {typeof w === 'string'
                          ? w
                          : `${w.message_en}${w.remediation_en ? ` — ${w.remediation_en}` : ''}`}
                      </div>
                    ))}

                    {lowLiteracyMode && activeChunks.length > 0 ? (
                      <div className={`rounded-xl border p-4 space-y-4 ${subSurface}`}>
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-medium text-[#E8622C]">
                            Guided Audio Chunk {chunkIdx + 1} of {activeChunks.length}
                          </span>
                          <button
                            type="button"
                            onClick={() => speakChunkLocal(activeChunks[chunkIdx])}
                            className={`px-3 py-1.5 rounded-full text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer ${accentBg}`}
                          >
                            <Volume2 className="w-3.5 h-3.5" />
                            Listen Slowly
                          </button>
                        </div>

                        <ul className="space-y-2">
                          {activeChunks[chunkIdx].map((item) => (
                            <li key={item} className="text-base font-medium flex items-center gap-2">
                              <span className="w-2 h-2 rounded-full bg-[#E8622C]" />
                              {item}
                            </li>
                          ))}
                        </ul>

                        <div className="flex items-center justify-between pt-2">
                          <button
                            type="button"
                            disabled={chunkIdx === 0}
                            onClick={() => setChunkIdx((c) => Math.max(0, c - 1))}
                            className="px-4 py-2 rounded-full border border-white/15 text-xs font-medium inline-flex items-center gap-1 disabled:opacity-40 cursor-pointer"
                          >
                            <ChevronLeft className="w-4 h-4" />
                            Previous
                          </button>
                          <button
                            type="button"
                            disabled={chunkIdx >= activeChunks.length - 1}
                            onClick={() =>
                              setChunkIdx((c) => Math.min(activeChunks.length - 1, c + 1))
                            }
                            className="px-4 py-2 rounded-full border border-white/15 text-xs font-medium inline-flex items-center gap-1 disabled:opacity-40 cursor-pointer"
                          >
                            Next
                            <ChevronRight className="w-4 h-4" />
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="space-y-2">
                        {docPlan.required_documents.map((doc) => {
                          const isExpired = docPlan.expired_document_ids.includes(doc.doc_id);
                          const isChecked = Boolean(checkedDocs[doc.doc_id]);
                          return (
                            <label
                              key={doc.doc_id}
                              className={`flex items-start justify-between gap-3 rounded-xl border p-3.5 cursor-pointer transition-colors ${
                                isExpired
                                  ? 'border-[#EF4444]/40 bg-[#EF4444]/[0.06]'
                                  : subSurface
                              }`}
                            >
                              <div className="flex items-start gap-3">
                                <input
                                  type="checkbox"
                                  checked={isChecked}
                                  onChange={() =>
                                    setCheckedDocs((prev) => ({
                                      ...prev,
                                      [doc.doc_id]: !prev[doc.doc_id],
                                    }))
                                  }
                                  className="mt-0.5 accent-[#E8622C] w-4 h-4"
                                />
                                <div>
                                  <div className="text-sm font-medium">
                                    {doc.title ?? doc.name_en ?? doc.doc_id}
                                  </div>
                                  {(doc.local_title ?? doc.name_ta) && (
                                    <div className={`text-xs ${mutedText}`}>
                                      {doc.local_title ?? doc.name_ta}
                                    </div>
                                  )}
                                  {doc.notes && (
                                    <div className="mt-1 text-xs text-[#F59E0B]">{doc.notes}</div>
                                  )}
                                </div>
                              </div>
                              <span
                                className={`text-[11px] font-mono-tabular whitespace-nowrap ${
                                  isExpired
                                    ? 'text-[#EF4444]'
                                    : doc.status === 'missing' || doc.status === 'pending'
                                      ? 'text-[#F59E0B]'
                                      : 'text-[#22C55E]'
                                }`}
                              >
                                {isExpired ? 'EXPIRED' : doc.status?.toUpperCase() ?? 'REQUIRED'}
                              </span>
                            </label>
                          );
                        })}
                      </div>
                    )}
                  </div>
                )}

                {/* Watermarked Printable Mock Application Draft */}
                {mockForm && (
                  <div
                    id="printable-mock-form"
                    className="rounded-2xl bg-white text-[#141413] border border-black/15 p-6 shadow-xl space-y-5"
                  >
                    <div className="rounded-lg bg-[#FEF3C7] border border-[#F59E0B]/40 px-3.5 py-2 text-center text-xs font-mono-tabular font-semibold tracking-wide text-[#92400E]">
                      {mockForm.watermark}
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-black/10 pb-3">
                      <div>
                        <div className="text-xs font-mono-tabular text-[#57534E]">
                          {mockForm.form_id} · {mockForm.pack_id}
                        </div>
                        <h2 className="font-display text-2xl text-[#141413]">
                          Citizen Preparation Summary
                        </h2>
                      </div>

                      <div className="flex items-center gap-2">
                        <div className="inline-flex rounded-full bg-black/[0.05] p-0.5 text-xs">
                          <button
                            type="button"
                            onClick={() => setFormTab('draft')}
                            className={`px-3 py-1 rounded-full font-medium cursor-pointer ${
                              formTab === 'draft' ? 'bg-white shadow-sm text-[#141413]' : 'text-[#57534E]'
                            }`}
                          >
                            Draft Fields
                          </button>
                          <button
                            type="button"
                            onClick={() => setFormTab('handoff')}
                            className={`px-3 py-1 rounded-full font-medium cursor-pointer ${
                              formTab === 'handoff'
                                ? 'bg-white shadow-sm text-[#141413]'
                                : 'text-[#57534E]'
                            }`}
                          >
                            Operator Handoff
                          </button>
                        </div>

                        <button
                          type="button"
                          onClick={() => window.print()}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#141413] text-white text-xs font-medium cursor-pointer"
                        >
                          <Printer className="w-3.5 h-3.5" />
                          Print
                        </button>
                      </div>
                    </div>

                    {formTab === 'draft' ? (
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        {mockForm.fields.map((f) => (
                          <div
                            key={f.field_id}
                            className="rounded-xl bg-[#FAF8F5] border border-black/10 p-3"
                          >
                            <div className="text-[11px] text-[#57534E]">
                              {f.label_en}{' '}
                              {(f.label_local ?? f.label_ta)
                                ? `· ${f.label_local ?? f.label_ta}`
                                : ''}
                            </div>
                            <div className="mt-1 text-sm font-medium text-[#141413]">
                              {f.value !== null && f.value !== undefined && f.value !== ''
                                ? String(f.value)
                                : '—'}
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="space-y-4">
                        <div className="rounded-xl bg-[#FAF8F5] border border-black/10 p-4 space-y-2 text-xs">
                          <div className="font-mono-tabular text-[#D44E1A]">
                            {mockForm.operator_handoff_card.portal_name ?? 'e-Sevai / CSC'} · Code{' '}
                            {mockForm.operator_handoff_card.scheme_code ??
                              mockForm.operator_handoff_card.service_code ??
                              mockForm.pack_id}
                          </div>
                          <p className="text-sm text-[#141413]">
                            {mockForm.operator_handoff_card.instructions_en ??
                              mockForm.operator_handoff_card.operator_summary ??
                              'Carry original documents to your nearest e-Sevai / CSC centre.'}
                          </p>
                          <div className="flex flex-wrap gap-4 pt-1 text-[#57534E] font-mono-tabular">
                            {mockForm.operator_handoff_card.estimated_fee_inr !== undefined && (
                              <span>
                                Fee: ₹{mockForm.operator_handoff_card.estimated_fee_inr}
                              </span>
                            )}
                            {mockForm.operator_handoff_card.sla_days !== undefined && (
                              <span>SLA: {mockForm.operator_handoff_card.sla_days} days</span>
                            )}
                          </div>
                        </div>

                        {(() => {
                          const ref = mockForm.referrals ?? {};
                          const links: Array<{ label: string; number: string }> = [];
                          const helplines = ref.helpline_numbers;
                          if (Array.isArray(helplines)) {
                            for (const h of helplines) {
                              if (h && typeof h === 'object' && 'number' in h) {
                                const entry = h as { number?: string; label?: string };
                                if (entry.number) {
                                  links.push({
                                    label: entry.label || 'Helpline',
                                    number: entry.number,
                                  });
                                }
                              }
                            }
                          }
                          if (links.length === 0) {
                            for (const [k, v] of Object.entries(ref)) {
                              if (typeof v === 'string' && /^[\d+\-\s()]{3,}$/.test(v.trim())) {
                                links.push({ label: k, number: v });
                              }
                            }
                          }
                          return links.length > 0 ? (
                            <div className="flex flex-wrap gap-2">
                              {links.map((item) => (
                                <a
                                  key={`${item.label}-${item.number}`}
                                  href={`tel:${item.number}`}
                                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-black/[0.06] text-xs font-mono-tabular text-[#141413] hover:bg-black/10"
                                >
                                  <Phone className="w-3 h-3" />
                                  {item.label}: {item.number}
                                </a>
                              ))}
                            </div>
                          ) : null;
                        })()}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* TRUST_SIDEBAR */}
            {fsmState === 'TRUST_SIDEBAR' && (
              <div className={`rounded-2xl border p-6 space-y-4 ${cardSurface}`}>
                <div className="flex items-center gap-2 text-sm font-medium text-[#22C55E]">
                  <ShieldCheck className="w-4 h-4" />
                  <span>Privacy & Authority Guarantees</span>
                </div>
                <ul className={`space-y-2 text-xs leading-relaxed ${mutedText}`}>
                  <li className="flex items-start gap-2">
                    <Check className="w-3.5 h-3.5 text-[#22C55E] mt-0.5 shrink-0" />
                    <span>Aadhaar numbers and OTPs are redacted automatically before logging.</span>
                  </li>
                  <li className="flex items-start gap-2">
                    <Check className="w-3.5 h-3.5 text-[#22C55E] mt-0.5 shrink-0" />
                    <span>
                      Ore Nadai is an unofficial assistant—drafts are never submitted without you.
                    </span>
                  </li>
                </ul>
                <button
                  type="button"
                  onClick={onResumeFromTrust}
                  className={`px-5 py-2 rounded-full text-xs font-medium cursor-pointer ${accentBg}`}
                >
                  Resume Journey
                </button>
              </div>
            )}

            {/* ESCALATE */}
            {fsmState === 'ESCALATE' && assistantResponse?.response_intent !== 'support_hand_over' && (
              <div className={`rounded-2xl border p-6 space-y-4 ${cardSurface}`}>
                <div className="text-xs font-mono-tabular text-[#F59E0B]">
                  Boundary Referral
                </div>
                <div className="flex flex-wrap gap-3">
                  <a
                    href="tel:15100"
                    className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-[#F59E0B]/15 text-[#F59E0B] text-xs font-mono-tabular font-medium"
                  >
                    <Phone className="w-3.5 h-3.5" />
                    NALSA Legal Aid: 15100
                  </a>
                  <a
                    href="tel:1100"
                    className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-white/[0.08] text-xs font-mono-tabular font-medium"
                  >
                    <Phone className="w-3.5 h-3.5" />
                    CM Helpline: 1100
                  </a>
                </div>
              </div>
            )}

            {/* EMERGENCY_ESCALATE */}
            {fsmState === 'EMERGENCY_ESCALATE' && (
              <div className="rounded-2xl bg-[#EF4444]/15 border border-[#EF4444]/40 p-6 space-y-4 text-[#F5F3EE]">
                <div className="flex items-center gap-2 text-sm font-medium text-[#EF4444]">
                  <AlertTriangle className="w-4 h-4" />
                  <span>Immediate Emergency Support</span>
                </div>
                <div className="flex flex-wrap gap-3">
                  <a
                    href="tel:181"
                    className="inline-flex items-center gap-2 px-5 py-3 rounded-full bg-[#EF4444] text-white text-sm font-medium"
                  >
                    <Phone className="w-4 h-4" />
                    Call Women Helpline 181
                  </a>
                  <a
                    href="tel:112"
                    className="inline-flex items-center gap-2 px-5 py-3 rounded-full bg-[#111114] border border-white/20 text-white text-sm font-medium"
                  >
                    <Phone className="w-4 h-4" />
                    Call Emergency 112
                  </a>
                </div>
              </div>
            )}
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}
