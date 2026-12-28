export type AppView = 'overview' | 'citizen' | 'inspector';

export type LanguageCode = 'ta' | 'tanglish' | 'hi' | 'hinglish' | 'en';

export type FSMState =
  | 'INTAKE'
  | 'DISAMBIGUATE'
  | 'SLOT_FILL'
  | 'CONFIRM'
  | 'REFERRAL'
  | 'TRUST_SIDEBAR'
  | 'MULTIMODAL_FALLBACK'
  | 'ESCALATE'
  | 'EMERGENCY_ESCALATE'
  | 'COMPLETE';

export type ClientEventType =
  | 'audio_chunk'
  | 'text_input'
  | 'status_photo'
  | 'cancel_tts'
  | 'barge_in'
  | 'set_preferences';

export type ServerEventType =
  | 'session_restored'
  | 'transcript'
  | 'assistant_response'
  | 'audio_out'
  | 'tts_cancelled'
  | 'inspector_debug'
  | 'error';

export interface ClientEvent<T = unknown> {
  event_type: ClientEventType;
  session_id: string;
  payload: T;
}

export interface ServerEvent<T = unknown> {
  event_type: ServerEventType;
  session_id: string;
  state: FSMState;
  payload: T;
}

export interface SupportSource {
  name: string;
  url: string;
  published?: string | null;
}

export interface OfficialPage {
  url: string;
  asks_for: { en: string; ta: string; hi: string };
}

/** While questions are open, only `open_page` can be set. The rest arrives with the answer. */
export interface SupportCase {
  open_page?: OfficialPage | null;
  proven?: boolean;
  scheme?: string;
  about?: string;
  place?: string;
  record?: { number: string; shown: string; practice: boolean } | null;
  phone?: string | null;
  notice?: string;
  live_news?: Array<{ text: string; source: string; url: string; published?: string | null }>;
  still_possible?: Array<{ reason: string; how_to_be_sure: string }>;
  reason?: string;
  how_we_know?: string;
  fix?: string[];
  where_to_go?: string;
  take_with_you?: string[];
  news?: { text: string; sources: SupportSource[] } | null;
  sources?: SupportSource[];
  letter?: string | null;
}

export interface AssistantResponsePayload {
  text: string;
  response_intent: string;
  language: LanguageCode;
  support_case?: SupportCase | null;
  boundary_violations_blocked?: string[];
}

export interface SessionRestoredPayload {
  restored: boolean;
  turn_count: number;
  language: LanguageCode;
  low_literacy_mode: boolean;
  proxy_mode: boolean;
  last_response?: AssistantResponsePayload | null;
}

export interface TranscriptPayload {
  transcript: string;
  language: LanguageCode;
  confidence: number;
  stt_ms: number;
}

export interface AudioOutPayload {
  audio_base64: string;
  format: string;
  cache_hit: boolean;
  char_count: number;
}

export interface LatencyBreakdown {
  stt_ms: number;
  llm_ms: number;
  fsm_ms: number;
  tts_ms: number;
  total_ms: number;
}

/** What the call has established so far, and what it proves. */
export interface CaseFacts {
  known: Record<string, string>;
  waiting_for: string | null;
  confirmed: boolean;
  reason: string | null;
  proof: string | null;
  still_possible: string[];
}

export interface InspectorDebugPayload {
  session_id: string;
  turn_index: number;
  fsm_state: FSMState;
  proxy_mode: boolean;
  caller_role: string;
  case: CaseFacts | null;
  latency_ms: LatencyBreakdown;
  cost_inr: number;
  cost_usd: number;
  guard_events: string[];
  cache_hit?: boolean;
}

export interface DemandJob {
  job_id: string;
  detected_topic: string;
  query: string;
  language: string;
  status: string;
  created_at?: string;
}

export interface GuideSummary {
  schemes: number;
  reasons: number;
  questions: number;
  sources: number;
  checked_on: string;
}

export interface TelemetryResponse {
  total_sessions: number;
  total_turns: number;
  avg_total_ms: number;
  median_total_ms: number;
  total_cost_inr: number;
  total_cost_usd: number;
  cache_hit_rate: number;
}

export interface SessionAuditResponse {
  session_id: string;
  state: FSMState;
  language: LanguageCode;
  proxy_mode: boolean;
  audit_trail: Array<{
    turn: number;
    from_state: FSMState;
    to_state: FSMState;
    event: string;
    timestamp: string;
  }>;
  telemetry_turns: InspectorDebugPayload[];
  total_cost_inr: number;
  total_cost_usd: number;
}

export type ConnectionStatus = 'live' | 'offline' | 'connecting';

export interface ConnectionConfig {
  restBaseUrl: string;
  wsBaseUrl: string;
}
