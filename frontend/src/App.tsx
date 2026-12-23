import { useCallback, useEffect, useRef, useState } from 'react';
import { MotionConfig } from 'motion/react';
import type {
  AppView,
  AssistantResponsePayload,
  AudioOutPayload,
  ConnectionConfig,
  DocPlan,
  FSMState,
  InspectorDebugPayload,
  LanguageCode,
  MockForm,
  ServerEvent,
  SessionRestoredPayload,
  SlotRecord,
  TranscriptPayload,
} from './types/contract';
import {
  loadConnectionConfig,
  loadOrCreateSessionId,
  resetStoredSessionId,
  VaaniClient,
} from './services/vaaniClient';
import { Navbar } from './components/Navbar';
import { OverviewView } from './components/OverviewView';
import { CitizenVoiceView } from './components/CitizenVoiceView';
import { InspectorView } from './components/InspectorView';
import { CitationDrawer } from './components/CitationDrawer';

export default function App() {
  const [activeView, setActiveView] = useState<AppView>(() => {
    if (typeof window !== 'undefined' && window.location.search.includes('autostart=1')) {
      return 'citizen';
    }
    return 'overview';
  });

  const [sessionId, setSessionId] = useState<string>(() => loadOrCreateSessionId());
  const [config, setConfig] = useState<ConnectionConfig>(() => loadConnectionConfig());
  const [connectionStatus, setConnectionStatus] = useState<'live' | 'demo' | 'connecting'>(
    'connecting'
  );

  // Core FSM & Conversation State
  const [fsmState, setFsmState] = useState<FSMState>('INTAKE');
  const [prevNonTrustState, setPrevNonTrustState] = useState<FSMState>('INTAKE');
  const [language, setLanguage] = useState<LanguageCode>('tanglish');
  const [lowLiteracyMode, setLowLiteracyMode] = useState(false);
  const [sunlightMode, setSunlightMode] = useState(false);

  const [activePackId, setActivePackId] = useState<string | null>(null);
  const [proxyMode, setProxyMode] = useState(false);
  const [userTranscript, setUserTranscript] = useState<string | null>(null);
  const [assistantResponse, setAssistantResponse] =
    useState<AssistantResponsePayload | null>(null);
  const [slots, setSlots] = useState<Record<string, SlotRecord>>({});
  const [eligibilityVerdict, setEligibilityVerdict] = useState<string | null>(null);
  const [docPlan, setDocPlan] = useState<DocPlan | null>(null);
  const [mockForm, setMockForm] = useState<MockForm | null>(null);

  // Audio playback & barge-in state
  const [pendingAudioOut, setPendingAudioOut] = useState<{
    audioBase64: string;
    format: string;
    key: number;
  } | null>(null);
  const [ttsCancelledSignal, setTtsCancelledSignal] = useState(0);

  // Inspector telemetry state
  const [latestDebug, setLatestDebug] = useState<InspectorDebugPayload | null>(null);
  const [turnsHistory, setTurnsHistory] = useState<InspectorDebugPayload[]>([]);

  // Citation drawer state
  const [citationDrawerOpen, setCitationDrawerOpen] = useState(false);
  const [selectedCitationId, setSelectedCitationId] = useState<string | null>(null);

  const clientRef = useRef<VaaniClient | null>(null);

  const handleServerEvent = useCallback((ev: ServerEvent) => {
    if (ev.state !== 'TRUST_SIDEBAR') {
      setPrevNonTrustState(ev.state);
    }
    setFsmState(ev.state);

    switch (ev.event_type) {
      case 'session_restored': {
        const p = ev.payload as unknown as SessionRestoredPayload;
        setLanguage(p.language ?? 'tanglish');
        setLowLiteracyMode(Boolean(p.low_literacy_mode));
        setActivePackId(p.active_pack_id ?? null);
        setProxyMode(Boolean(p.proxy_mode));
        const normalizedSlots: Record<string, SlotRecord> = {};
        for (const [k, v] of Object.entries(p.slots ?? {})) {
          normalizedSlots[k] = { ...v, name: v.name || k };
        }
        setSlots(normalizedSlots);
        const rawElig = p.last_eligibility;
        setEligibilityVerdict(
          typeof rawElig === 'string' ? rawElig : rawElig?.verdict ?? null
        );
        setDocPlan(p.last_doc_plan ?? null);
        setMockForm(p.last_mock_form ?? null);
        if (p.last_response) {
          setAssistantResponse(p.last_response);
        }
        break;
      }

      case 'transcript': {
        const p = ev.payload as unknown as TranscriptPayload;
        setUserTranscript(p.transcript);
        break;
      }

      case 'assistant_response': {
        const p = ev.payload as unknown as AssistantResponsePayload;
        setAssistantResponse(p);
        if (p.active_pack_id !== undefined) {
          setActivePackId(p.active_pack_id);
        }
        if (p.eligibility_verdict !== undefined) {
          setEligibilityVerdict(p.eligibility_verdict ?? null);
        }
        if (p.doc_plan !== undefined) {
          setDocPlan(p.doc_plan ?? null);
        }
        if (p.mock_form !== undefined) {
          setMockForm(p.mock_form ?? null);
        }
        break;
      }

      case 'audio_out': {
        const p = ev.payload as unknown as AudioOutPayload;
        if (p.audio_base64) {
          setPendingAudioOut({
            audioBase64: p.audio_base64,
            format: p.format || 'audio/wav',
            key: Date.now(),
          });
        }
        break;
      }

      case 'tts_cancelled': {
        setTtsCancelledSignal((n) => n + 1);
        break;
      }

      case 'inspector_debug': {
        const p = ev.payload as unknown as InspectorDebugPayload;
        const normalizedSlots: Record<string, SlotRecord> = {};
        for (const [k, v] of Object.entries(p.slots ?? {})) {
          normalizedSlots[k] = { ...v, name: v.name || k };
        }
        setLatestDebug({ ...p, slots: normalizedSlots });
        setSlots(normalizedSlots);
        setProxyMode(Boolean(p.proxy_mode));
        if (p.active_pack_id) {
          setActivePackId(p.active_pack_id);
        }
        setTurnsHistory((prev) => {
          const exists = prev.some((t) => t.turn_index === p.turn_index);
          if (exists) {
            return prev.map((t) => (t.turn_index === p.turn_index ? p : t));
          }
          return [...prev, p];
        });
        break;
      }

      case 'error': {
        break;
      }
    }
  }, []);

  useEffect(() => {
    const client = new VaaniClient(sessionId, config);
    clientRef.current = client;

    const unsubEvent = client.onEvent(handleServerEvent);
    const unsubStatus = client.onStatusChange(setConnectionStatus);
    client.connect();

    return () => {
      unsubEvent();
      unsubStatus();
      client.destroy();
      clientRef.current = null;
    };
  }, []);

  const handleUpdateConfig = (next: ConnectionConfig) => {
    setConfig(next);
    clientRef.current?.updateConfig(next);
  };

  const resetLocalUiState = () => {
    setFsmState('INTAKE');
    setPrevNonTrustState('INTAKE');
    setActivePackId(null);
    setProxyMode(false);
    setUserTranscript(null);
    setAssistantResponse(null);
    setSlots({});
    setEligibilityVerdict(null);
    setDocPlan(null);
    setMockForm(null);
    setLatestDebug(null);
    setTurnsHistory([]);
  };

  const handleNewSession = () => {
    const freshId = resetStoredSessionId();
    setSessionId(freshId);
    resetLocalUiState();
    clientRef.current?.setSessionId(freshId);
  };

  const handleSetPreferences = (lang: LanguageCode, lowLiteracy: boolean) => {
    setLanguage(lang);
    setLowLiteracyMode(lowLiteracy);
    clientRef.current?.sendEvent({
      event_type: 'set_preferences',
      payload: {
        language: lang,
        low_literacy_mode: lowLiteracy,
      },
    });
  };

  const handleSendText = (text: string) => {
    setUserTranscript(text);
    clientRef.current?.sendEvent({
      event_type: 'text_input',
      payload: {
        text,
        language,
        low_literacy_mode: lowLiteracyMode,
        tts_enabled: false,
      },
    });
  };

  const handleSendAudioChunk = (audioBase64: string) => {
    clientRef.current?.sendEvent({
      event_type: 'audio_chunk',
      payload: {
        audio_base64: audioBase64,
        language,
        tts_enabled: true,
      },
    });
  };

  const handleUpdateSlot = (
    slotPatch: Record<string, { value: string | number | boolean; unit?: string | null }>
  ) => {
    clientRef.current?.sendEvent({
      event_type: 'update_slot',
      payload: {
        slots: slotPatch,
        tts_enabled: false,
      },
    });
  };

  const handleCancelTts = () => {
    clientRef.current?.sendEvent({
      event_type: 'cancel_tts',
      payload: {},
    });
  };

  const handleRunVoiceSample = (utterance: string, lang: LanguageCode) => {
    setActiveView('citizen');
    window.scrollTo({ top: 0, behavior: 'smooth' });
    handleSetPreferences(lang, lowLiteracyMode);
    handleSendText(utterance);
  };

  const handleNavigate = (view: AppView) => {
    setActiveView(view);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleOpenCitation = (cid: string) => {
    setSelectedCitationId(cid);
    setCitationDrawerOpen(true);
  };

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen bg-[#09090B] text-[#F5F3EE] relative">
        <div className="film-grain-overlay" aria-hidden="true" />

        <Navbar
          activeView={activeView}
          onSelectView={handleNavigate}
          connectionStatus={connectionStatus}
          config={config}
          sessionId={sessionId}
          onUpdateConfig={handleUpdateConfig}
          onNewSession={handleNewSession}
        />

        <main>
          {activeView === 'overview' && (
            <OverviewView
              onNavigate={handleNavigate}
              onRunVoiceSample={handleRunVoiceSample}
            />
          )}

          {activeView === 'citizen' && (
            <CitizenVoiceView
              fsmState={fsmState}
              language={language}
              lowLiteracyMode={lowLiteracyMode}
              sunlightMode={sunlightMode}
              onToggleSunlight={() => setSunlightMode((s) => !s)}
              onSetPreferences={handleSetPreferences}
              onSendText={handleSendText}
              onSendAudioChunk={handleSendAudioChunk}
              onUpdateSlot={handleUpdateSlot}
              onCancelTts={handleCancelTts}
              onOpenCitation={handleOpenCitation}
              onResumeFromTrust={() => {
                if (clientRef.current?.getMode() === 'live') {
                  handleSendText('Resume');
                } else {
                  setFsmState(prevNonTrustState);
                }
              }}
              userTranscript={userTranscript}
              assistantResponse={assistantResponse}
              slots={slots}
              eligibilityVerdict={eligibilityVerdict}
              docPlan={docPlan}
              mockForm={mockForm}
              pendingAudioOut={pendingAudioOut}
              ttsCancelledSignal={ttsCancelledSignal}
            />
          )}

          {activeView === 'inspector' && clientRef.current && (
            <InspectorView
              client={clientRef.current}
              currentState={fsmState}
              latestDebug={latestDebug}
              turns={turnsHistory}
              slots={slots}
              activePackId={activePackId}
              proxyMode={proxyMode}
            />
          )}
        </main>

        {clientRef.current && (
          <CitationDrawer
            open={citationDrawerOpen}
            citationId={selectedCitationId}
            activePackId={activePackId ?? 'TN-DWP'}
            client={clientRef.current}
            onClose={() => setCitationDrawerOpen(false)}
          />
        )}
      </div>
    </MotionConfig>
  );
}
