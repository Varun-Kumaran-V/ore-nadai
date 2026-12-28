import { useCallback, useEffect, useRef, useState } from 'react';
import { MotionConfig } from 'motion/react';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import type {
  AppView,
  AssistantResponsePayload,
  AudioOutPayload,
  ConnectionConfig,
  ConnectionStatus,
  FSMState,
  InspectorDebugPayload,
  ServerEvent,
  SessionRestoredPayload,
  TranscriptPayload,
} from './types/contract';
import {
  loadConnectionConfig,
  loadOrCreateSessionId,
  resetStoredSessionId,
  VoiceClient,
} from './services/voiceClient';
import { photoToJpegBase64 } from './utils/photo';
import { Navbar } from './components/Navbar';
import { OverviewView } from './components/OverviewView';
import { CitizenVoiceView } from './components/CitizenVoiceView';
import { InspectorView } from './components/InspectorView';

export default function App() {
  const [activeView, setActiveView] = useState<AppView>(() => {
    if (typeof window !== 'undefined' && window.location.search.includes('autostart=1')) {
      return 'citizen';
    }
    return 'overview';
  });

  const [sessionId, setSessionId] = useState<string>(() => loadOrCreateSessionId());
  const [config, setConfig] = useState<ConnectionConfig>(() => loadConnectionConfig());
  const [connectionStatus, setConnectionStatus] = useState<ConnectionStatus>('connecting');
  const [refreshNonce, setRefreshNonce] = useState(0);
  const [clientInstance, setClientInstance] = useState<VoiceClient | null>(null);

  // Core FSM & Conversation State
  const [fsmState, setFsmState] = useState<FSMState>('INTAKE');
  const [lowLiteracyMode, setLowLiteracyMode] = useState(false);
  const [sunlightMode, setSunlightMode] = useState(false);

  const [proxyMode, setProxyMode] = useState(false);
  const [userTranscript, setUserTranscript] = useState<string | null>(null);
  const [assistantResponse, setAssistantResponse] =
    useState<AssistantResponsePayload | null>(null);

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

  const clientRef = useRef<VoiceClient | null>(null);

  const handleServerEvent = useCallback((ev: ServerEvent) => {
    setFsmState(ev.state);

    switch (ev.event_type) {
      case 'session_restored': {
        const p = ev.payload as unknown as SessionRestoredPayload;
        setLowLiteracyMode(Boolean(p.low_literacy_mode));
        setProxyMode(Boolean(p.proxy_mode));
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
        setLatestDebug(p);
        setProxyMode(Boolean(p.proxy_mode));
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
    const client = new VoiceClient(sessionId, config);
    clientRef.current = client;
    setClientInstance(client);

    const unsubEvent = client.onEvent(handleServerEvent);
    const unsubStatus = client.onStatusChange(setConnectionStatus);
    client.connect();

    return () => {
      unsubEvent();
      unsubStatus();
      client.destroy();
      clientRef.current = null;
      setClientInstance(null);
    };
  }, []);

  const handleRetryConnection = () => {
    clientRef.current?.connect();
    setRefreshNonce((n) => n + 1);
  };

  const handleUpdateConfig = (next: ConnectionConfig) => {
    setConfig(next);
    clientRef.current?.updateConfig(next);
    setRefreshNonce((n) => n + 1);
  };

  const resetLocalUiState = () => {
    setFsmState('INTAKE');
    setProxyMode(false);
    setUserTranscript(null);
    setAssistantResponse(null);
    setLatestDebug(null);
    setTurnsHistory([]);
  };

  const handleNewSession = () => {
    const freshId = resetStoredSessionId();
    setSessionId(freshId);
    resetLocalUiState();
    clientRef.current?.setSessionId(freshId);
    setRefreshNonce((n) => n + 1);
  };

  const handleSetSlowAudio = (lowLiteracy: boolean) => {
    setLowLiteracyMode(lowLiteracy);
    clientRef.current?.sendEvent({
      event_type: 'set_preferences',
      payload: {
        low_literacy_mode: lowLiteracy,
      },
    });
  };

  const handleSendText = (text: string) => {
    const sent = clientRef.current?.sendEvent({
      event_type: 'text_input',
      payload: {
        text,
        low_literacy_mode: lowLiteracyMode,
        tts_enabled: false,
      },
    });
    if (sent) {
      setUserTranscript(text);
    }
  };

  const handleSendAudioChunk = (audioBase64: string) => {
    clientRef.current?.sendEvent({
      event_type: 'audio_chunk',
      payload: {
        audio_base64: audioBase64,
        tts_enabled: true,
      },
    });
  };

  const handleSendPhoto = async (file: File) => {
    const imageBase64 = await photoToJpegBase64(file);
    clientRef.current?.sendEvent({
      event_type: 'status_photo',
      payload: {
        image_base64: imageBase64,
        mime_type: 'image/jpeg',
        tts_enabled: true,
      },
    });
  };

  const handleCancelTts = () => {
    clientRef.current?.sendEvent({
      event_type: 'cancel_tts',
      payload: {},
    });
  };

  const handleRunVoiceSample = (utterance: string) => {
    setActiveView('citizen');
    window.scrollTo({ top: 0, behavior: 'smooth' });
    handleSendText(utterance);
  };

  const handleNavigate = (view: AppView) => {
    setActiveView(view);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const isOffline = connectionStatus === 'offline';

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

        {isOffline && (
          <div
            role="alert"
            className="fixed top-[72px] left-1/2 -translate-x-1/2 z-40 w-[min(94vw,680px)] rounded-xl bg-[#7F1D1D]/95 border border-[#EF4444]/60 px-4 py-2.5 shadow-xl backdrop-blur-md flex items-center justify-between gap-3 text-xs sm:text-sm text-white"
          >
            <div className="flex items-center gap-2 min-w-0">
              <AlertTriangle className="w-4 h-4 text-[#FCA5A5] shrink-0" />
              <span className="font-medium truncate">
                Backend Offline (start uvicorn on :8000)
              </span>
            </div>
            <button
              type="button"
              onClick={handleRetryConnection}
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white text-[#7F1D1D] text-xs font-semibold hover:bg-[#FEE2E2] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              <RefreshCw className="w-3 h-3" />
              Retry
            </button>
          </div>
        )}

        <main>
          {activeView === 'overview' && (
            <OverviewView
              client={clientInstance}
              connectionStatus={connectionStatus}
              refreshNonce={refreshNonce}
              onNavigate={handleNavigate}
              onRunVoiceSample={handleRunVoiceSample}
            />
          )}

          {activeView === 'citizen' && (
            <CitizenVoiceView
              fsmState={fsmState}
              connectionStatus={connectionStatus}
              lowLiteracyMode={lowLiteracyMode}
              sunlightMode={sunlightMode}
              onToggleSunlight={() => setSunlightMode((s) => !s)}
              onSetSlowAudio={handleSetSlowAudio}
              onSendText={handleSendText}
              onSendAudioChunk={handleSendAudioChunk}
              onSendPhoto={handleSendPhoto}
              onCancelTts={handleCancelTts}
              onResumeFromTrust={() => handleSendText('Resume')}
              onNewCall={handleNewSession}
              userTranscript={userTranscript}
              assistantResponse={assistantResponse}
              pendingAudioOut={pendingAudioOut}
              ttsCancelledSignal={ttsCancelledSignal}
            />
          )}

          {activeView === 'inspector' && clientInstance && (
            <InspectorView
              client={clientInstance}
              connectionStatus={connectionStatus}
              refreshNonce={refreshNonce}
              currentState={fsmState}
              latestDebug={latestDebug}
              turns={turnsHistory}
              proxyMode={proxyMode}
            />
          )}
        </main>
      </div>
    </MotionConfig>
  );
}
