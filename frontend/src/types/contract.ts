export type AppView = 'overview' | 'citizen' | 'inspector';

export type LanguageCode = 'ta' | 'tanglish' | 'hi' | 'hinglish' | 'en';

export type FSMState =
  | 'INTAKE'
  | 'DISAMBIGUATE'
  | 'SLOT_FILL'
  | 'CONFIRM'
  | 'ELIGIBILITY_EVAL'
  | 'DOC_CHECK'
  | 'PREREQUISITE_PLAN'
  | 'MOCK_FORM_OR_REFERRAL'
  | 'TRUST_SIDEBAR'
  | 'MULTIMODAL_FALLBACK'
  | 'ESCALATE'
  | 'EMERGENCY_ESCALATE'
  | 'COMPLETE';

export type ClientEventType =
  | 'audio_chunk'
  | 'text_input'
  | 'update_slot'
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

export interface SlotRecord {
  name: string;
  value: string | number | boolean | null;
  unit: string | null;
  status: 'candidate' | 'confirmed' | 'missing' | 'unknown_by_user' | string;
  confidence: number;
  source_turn?: number;
  high_stakes?: boolean;
}

export interface RuleTraceItem {
  rule_id: string;
  rule_kind: 'inclusion' | 'exclusion' | string;
  description: string;
  slot: string;
  operator: string;
  expected_value: string | number | boolean;
  actual_value: string | number | boolean | null;
  outcome: 'PASS' | 'FAIL' | 'UNKNOWN' | string;
  citation_id: string;
}

export interface DocItem {
  doc_id: string;
  title?: string;
  local_title?: string;
  name_en?: string;
  name_ta?: string;
  name_hi?: string;
  required?: boolean;
  status?: 'available' | 'missing' | 'expired' | 'pending' | string;
  notes?: string;
  citation_id?: string | null;
  prerequisite_pack_id?: string | null;
}

export interface PrerequisiteStep {
  step_number: number;
  pack_id: string;
  pack_name_en?: string;
  title: string;
  reason: string;
  office_name?: string;
  depends_on_pack_id?: string | null;
}

export type DocWarning =
  | string
  | {
      warning_id: string;
      severity?: string;
      message_en: string;
      remediation_en?: string;
    };

export interface DocPlan {
  required_documents: DocItem[];
  expired_document_ids: string[];
  prerequisite_pack_ids: string[];
  steps: PrerequisiteStep[];
  warnings: DocWarning[];
}

export interface MockFormField {
  field_id: string;
  label_en: string;
  label_local?: string;
  label_ta?: string;
  label_hi?: string;
  value: string | number | boolean | null;
  slot_name?: string;
  source_slot?: string;
  required?: boolean;
}

export interface OperatorHandoffCard {
  portal_name?: string;
  portal_url?: string;
  service_code?: string;
  scheme_code?: string;
  service_center_type?: string;
  operator_summary?: string;
  instructions_en?: string;
  estimated_fee_inr?: string | number;
  sla_days?: number;
  verification_note?: string;
}

export interface MockForm {
  watermark: string;
  official_submission: boolean;
  form_id: string;
  pack_id: string;
  fields: MockFormField[];
  operator_handoff_card: OperatorHandoffCard;
  referrals: Record<string, unknown>;
}

export interface DisambiguateCandidate {
  pack_id: string;
  title: string;
  local_title?: string;
  summary: string;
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
  active_pack_id: string | null;
  citations: string[];
  eligibility_verdict?: 'ELIGIBLE' | 'INELIGIBLE' | 'PROVISIONAL' | string | null;
  doc_plan?: DocPlan | null;
  mock_form?: MockForm | null;
  support_case?: SupportCase | null;
  audio_chunks_plan?: string[][];
  boundary_violations_blocked?: string[];
  candidates?: DisambiguateCandidate[];
  referrals?: Record<string, unknown> | null;
  missing_slots?: string[];
  next_question_slot?: string | null;
}

export interface SessionRestoredPayload {
  restored: boolean;
  turn_count: number;
  language: LanguageCode;
  low_literacy_mode: boolean;
  active_pack_id: string | null;
  proxy_mode: boolean;
  slots: Record<string, SlotRecord>;
  last_eligibility: string | { verdict?: string } | null;
  last_doc_plan: DocPlan | null;
  last_mock_form: MockForm | null;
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

export interface InspectorDebugPayload {
  session_id: string;
  turn_index: number;
  fsm_state: FSMState;
  active_pack_id: string | null;
  proxy_mode: boolean;
  caller_role: string;
  slots: Record<string, SlotRecord>;
  rule_trace: RuleTraceItem[];
  citations: string[];
  latency_ms: LatencyBreakdown;
  cost_inr: number;
  cost_usd: number;
  guard_events: string[];
  cache_hit?: boolean;
}

export interface PackSummary {
  pack_id: string;
  title?: string;
  name_en?: string;
  name_ta?: string;
  name_hi?: string;
  jurisdiction: string;
  department?: string;
  version: string;
  status: 'LIVE' | 'STAGING' | string;
  rule_count?: number;
  hotword_count?: number;
}

export interface DemandJob {
  job_id: string;
  topic?: string;
  detected_topic?: string;
  query?: string;
  language: string;
  request_count?: number;
  pack_id?: string | null;
  status: string;
  created_at?: string;
}

export interface AdminPacksResponse {
  live: PackSummary[];
  staging: string[];
  queue: DemandJob[];
}

export interface CitationClause {
  citation_id: string;
  title: string;
  source_document: string;
  clause_text: string;
  effective_date?: string;
  url?: string;
}

export interface PackDetail extends PackSummary {
  description: string;
  citations: Record<string, CitationClause>;
  rules: Array<{
    rule_id: string;
    description: string;
    citation_id: string;
  }>;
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
  active_pack_id: string | null;
  language: LanguageCode;
  proxy_mode: boolean;
  slots: Record<string, SlotRecord>;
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

export interface SyntheticTestResult {
  case_id: string;
  category: string;
  description: string;
  expected: string;
  actual: string;
  passed: boolean;
}

export interface CitationProofItem {
  rule_id: string;
  citation_id: string;
  source_url: string;
  grounded: boolean;
  matched_evidence: string;
}

export interface QAReportSummary {
  pack_id: string;
  citation_alignment_score: number;
  passed: boolean;
  citation_proofs: CitationProofItem[];
  synthetic_tests: SyntheticTestResult[];
  failures: string[];
}

export interface StagedPackEntry {
  pack_id: string;
  filename: string;
  service_pack: Record<string, unknown>;
  qa_report: QAReportSummary | null;
}

export interface StagingPacksResponse {
  count: number;
  packs: StagedPackEntry[];
}

export interface CompilePackRequest {
  pack_id: string;
  service_name: string;
  source_url: string;
  raw_text?: string | null;
  job_id?: string | null;
}

export interface CompilePackResponse {
  status: string;
  pack_id: string;
  staged_file: string;
  qa_report: QAReportSummary;
}

export interface ApprovePackResponse {
  status: string;
  pack_id: string;
  message: string;
}

export type ConnectionStatus = 'live' | 'offline' | 'connecting';

export interface ConnectionConfig {
  restBaseUrl: string;
  wsBaseUrl: string;
}
