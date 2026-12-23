import type {
  AdminPacksResponse,
  ApprovePackResponse,
  CitationClause,
  ClientEvent,
  CompilePackRequest,
  CompilePackResponse,
  ConnectionConfig,
  DemandJob,
  LanguageCode,
  PackDetail,
  ServerEvent,
  SessionAuditResponse,
  StagingPacksResponse,
  TelemetryResponse,
} from '../types/contract';
import {
  buildDemoAudit,
  buildDemoSessionRestoredEvent,
  buildDemoTelemetry,
  createInitialDemoSession,
  DEMO_ADMIN_PACKS,
  DEMO_PACK_DETAILS,
  DemoSession,
  processDemoTextTurn,
  processDemoUpdateSlot,
} from '../utils/demoEngine';

export const SESSION_STORAGE_KEY = 'vaaniseva_session_id';
export const CONFIG_STORAGE_KEY = 'vaaniseva_connection_config';

export function generateSessionId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `sess-${crypto.randomUUID().slice(0, 12)}`;
  }
  return `sess-${Math.random().toString(36).slice(2, 10)}`;
}

export function loadOrCreateSessionId(): string {
  if (typeof window === 'undefined') return generateSessionId();
  const existing = window.sessionStorage.getItem(SESSION_STORAGE_KEY);
  if (existing && existing.trim().length > 0) return existing;
  const fresh = generateSessionId();
  window.sessionStorage.setItem(SESSION_STORAGE_KEY, fresh);
  return fresh;
}

export function resetStoredSessionId(): string {
  const fresh = generateSessionId();
  if (typeof window !== 'undefined') {
    window.sessionStorage.setItem(SESSION_STORAGE_KEY, fresh);
  }
  return fresh;
}

function getEnvDefault(key: string, fallback: string): string {
  const env = (import.meta as unknown as { env?: Record<string, string | undefined> }).env;
  const val = env?.[key];
  return val && val.trim().length > 0 ? val.trim() : fallback;
}

export function loadConnectionConfig(): ConnectionConfig {
  const fallback: ConnectionConfig = {
    restBaseUrl: getEnvDefault('VITE_API_BASE_URL', 'http://localhost:8000'),
    wsBaseUrl: getEnvDefault('VITE_WS_BASE_URL', 'ws://localhost:8000'),
    offlineDemoMode: false,
  };
  if (typeof window === 'undefined') return fallback;
  try {
    const raw = window.localStorage.getItem(CONFIG_STORAGE_KEY);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw) as Partial<ConnectionConfig>;
    return {
      restBaseUrl: parsed.restBaseUrl || fallback.restBaseUrl,
      wsBaseUrl: parsed.wsBaseUrl || fallback.wsBaseUrl,
      offlineDemoMode: Boolean(parsed.offlineDemoMode),
    };
  } catch {
    return fallback;
  }
}

export function saveConnectionConfig(cfg: ConnectionConfig): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(CONFIG_STORAGE_KEY, JSON.stringify(cfg));
  } catch {
    // ignore storage quota failures
  }
}

export type ServerEventHandler = (event: ServerEvent) => void;
export type ConnectionStateHandler = (status: 'live' | 'demo' | 'connecting') => void;

interface BackendServicePackJson {
  pack_id: string;
  version: string;
  status: string;
  name_en: string;
  name_ta?: string;
  name_hi?: string;
  description_en?: string;
  jurisdiction: string;
  official_sources?: Array<{
    citation_id: string;
    title: string;
    url: string;
    issued_date?: string | null;
    excerpt?: string | null;
  }>;
  eligibility_rules?: {
    inclusion?: {
      children?: Array<{
        rule_id?: string;
        description?: string;
        citation_id?: string;
      }>;
    };
    exclusions?: Array<{
      rule_id?: string;
      description?: string;
      citation_id?: string;
    }>;
  };
}

export class VaaniClient {
  private ws: WebSocket | null = null;
  private config: ConnectionConfig;
  private sessionId: string;
  private demoSession: DemoSession;
  private listeners = new Set<ServerEventHandler>();
  private statusListeners = new Set<ConnectionStateHandler>();
  private mode: 'live' | 'demo' | 'connecting' = 'connecting';
  private reconnectTimer: number | null = null;
  private destroyed = false;

  constructor(sessionId: string, config: ConnectionConfig) {
    this.sessionId = sessionId;
    this.config = config;
    this.demoSession = this.loadDemoSession(sessionId);
  }

  private loadDemoSession(sessionId: string): DemoSession {
    if (typeof window !== 'undefined') {
      try {
        const raw = window.sessionStorage.getItem(`vaaniseva_demo_${sessionId}`);
        if (raw) return JSON.parse(raw) as DemoSession;
      } catch {
        // ignore
      }
    }
    return createInitialDemoSession(sessionId, 'tanglish', false);
  }

  private persistDemoSession(): void {
    if (typeof window === 'undefined') return;
    try {
      window.sessionStorage.setItem(
        `vaaniseva_demo_${this.sessionId}`,
        JSON.stringify(this.demoSession)
      );
    } catch {
      // ignore
    }
  }

  public getMode(): 'live' | 'demo' | 'connecting' {
    return this.mode;
  }

  public getSessionId(): string {
    return this.sessionId;
  }

  public getConfig(): ConnectionConfig {
    return this.config;
  }

  public onEvent(fn: ServerEventHandler): () => void {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  public onStatusChange(fn: ConnectionStateHandler): () => void {
    this.statusListeners.add(fn);
    fn(this.mode);
    return () => this.statusListeners.delete(fn);
  }

  private emitEvent(ev: ServerEvent): void {
    this.listeners.forEach((fn) => fn(ev));
  }

  private setMode(next: 'live' | 'demo' | 'connecting'): void {
    this.mode = next;
    this.statusListeners.forEach((fn) => fn(next));
  }

  private restBase(): string {
    return this.config.restBaseUrl.replace(/\/+$/, '');
  }

  public connect(): void {
    if (this.destroyed) return;
    this.closeSocket();

    if (this.config.offlineDemoMode) {
      this.setMode('demo');
      this.emitEvent(buildDemoSessionRestoredEvent(this.demoSession));
      return;
    }

    this.setMode('connecting');
    const cleanBase = this.config.wsBaseUrl.replace(/\/+$/, '');
    const url = `${cleanBase}/ws/citizen/${encodeURIComponent(this.sessionId)}`;

    try {
      const ws = new WebSocket(url);
      this.ws = ws;

      const connectTimeout = window.setTimeout(() => {
        if (ws.readyState !== WebSocket.OPEN) {
          ws.close();
          this.fallbackToDemo();
        }
      }, 3500);

      ws.onopen = () => {
        window.clearTimeout(connectTimeout);
        this.setMode('live');
      };

      ws.onmessage = (msg) => {
        try {
          const parsed = JSON.parse(String(msg.data)) as ServerEvent;
          this.emitEvent(parsed);
        } catch {
          // ignore malformed event
        }
      };

      ws.onerror = () => {
        window.clearTimeout(connectTimeout);
        this.fallbackToDemo();
      };

      ws.onclose = () => {
        window.clearTimeout(connectTimeout);
        if (!this.destroyed && this.mode === 'live') {
          this.fallbackToDemo();
        }
      };
    } catch {
      this.fallbackToDemo();
    }
  }

  private fallbackToDemo(): void {
    if (this.destroyed) return;
    this.closeSocket();
    if (this.mode !== 'demo') {
      this.setMode('demo');
      this.emitEvent(buildDemoSessionRestoredEvent(this.demoSession));
    }
  }

  private closeSocket(): void {
    if (this.reconnectTimer !== null) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws) {
      this.ws.onopen = null;
      this.ws.onmessage = null;
      this.ws.onerror = null;
      this.ws.onclose = null;
      try {
        this.ws.close();
      } catch {
        // ignore
      }
      this.ws = null;
    }
  }

  public updateConfig(nextConfig: ConnectionConfig): void {
    this.config = nextConfig;
    saveConnectionConfig(nextConfig);
    this.connect();
  }

  public setSessionId(nextSessionId: string): void {
    this.sessionId = nextSessionId;
    this.demoSession = this.loadDemoSession(nextSessionId);
    this.connect();
  }

  public sendEvent(event: Omit<ClientEvent, 'session_id'>): void {
    const fullEvent: ClientEvent = {
      ...event,
      session_id: this.sessionId,
    };

    if (this.mode === 'live' && this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(fullEvent));
      return;
    }

    if (this.mode === 'connecting' && this.ws && !this.config.offlineDemoMode) {
      const targetWs = this.ws;
      targetWs.addEventListener(
        'open',
        () => {
          if (targetWs.readyState === WebSocket.OPEN) {
            targetWs.send(JSON.stringify(fullEvent));
          }
        },
        { once: true }
      );
      return;
    }

    // Handle locally in Offline Demo Simulator
    this.handleDemoClientEvent(fullEvent);
  }

  private handleDemoClientEvent(event: ClientEvent): void {
    switch (event.event_type) {
      case 'set_preferences': {
        const p = event.payload as { language?: LanguageCode; low_literacy_mode?: boolean };
        this.demoSession = {
          ...this.demoSession,
          language: p.language ?? this.demoSession.language,
          low_literacy_mode:
            typeof p.low_literacy_mode === 'boolean'
              ? p.low_literacy_mode
              : this.demoSession.low_literacy_mode,
        };
        this.persistDemoSession();
        this.emitEvent(buildDemoSessionRestoredEvent(this.demoSession));
        break;
      }

      case 'cancel_tts':
      case 'barge_in': {
        this.emitEvent({
          event_type: 'tts_cancelled',
          session_id: this.sessionId,
          state: this.demoSession.state,
          payload: { cancelled: true },
        });
        break;
      }

      case 'text_input': {
        const p = event.payload as { text?: string };
        const text = String(p.text ?? '').trim();
        if (!text) return;
        const { updatedSession, events } = processDemoTextTurn(this.demoSession, text, {
          isVoice: false,
        });
        this.demoSession = updatedSession;
        this.persistDemoSession();
        window.setTimeout(() => {
          events.forEach((ev) => this.emitEvent(ev));
        }, 120);
        break;
      }

      case 'audio_chunk': {
        const p = event.payload as { mock_transcript?: string };
        const transcript =
          p.mock_transcript ||
          'Enga amma widow pension venum, age 52, Madurai, monthly income 5000';
        const { updatedSession, events } = processDemoTextTurn(this.demoSession, transcript, {
          isVoice: true,
        });
        this.demoSession = updatedSession;
        this.persistDemoSession();
        window.setTimeout(() => {
          events.forEach((ev) => this.emitEvent(ev));
        }, 160);
        break;
      }

      case 'update_slot': {
        const p = event.payload as {
          slots?: Record<string, { value: string | number | boolean; unit?: string | null }>;
        };
        if (!p.slots) return;
        const { updatedSession, events } = processDemoUpdateSlot(this.demoSession, p.slots);
        this.demoSession = updatedSession;
        this.persistDemoSession();
        events.forEach((ev) => this.emitEvent(ev));
        break;
      }
    }
  }

  public async fetchHealth(): Promise<{
    status: string;
    env: string;
    currency: string;
    mock_speech_mode: boolean;
  }> {
    if (this.config.offlineDemoMode || this.mode === 'demo') {
      return {
        status: 'demo_simulator',
        env: 'offline_browser',
        currency: 'INR',
        mock_speech_mode: true,
      };
    }
    try {
      const res = await fetch(`${this.restBase()}/health`);
      if (!res.ok) throw new Error('health_failed');
      return await res.json();
    } catch {
      return {
        status: 'demo_simulator',
        env: 'offline_browser',
        currency: 'INR',
        mock_speech_mode: true,
      };
    }
  }

  public async fetchAdminPacks(): Promise<AdminPacksResponse> {
    if (this.config.offlineDemoMode || this.mode === 'demo') {
      return DEMO_ADMIN_PACKS;
    }
    try {
      const res = await fetch(`${this.restBase()}/api/admin/packs`);
      if (!res.ok) throw new Error('packs_failed');
      return await res.json();
    } catch {
      return DEMO_ADMIN_PACKS;
    }
  }

  public async fetchPackDetail(packId: string): Promise<PackDetail | null> {
    if (this.config.offlineDemoMode || this.mode === 'demo') {
      return DEMO_PACK_DETAILS[packId] ?? null;
    }
    try {
      const res = await fetch(
        `${this.restBase()}/api/admin/packs/${encodeURIComponent(packId)}`
      );
      if (!res.ok) throw new Error('pack_detail_failed');
      const raw = (await res.json()) as BackendServicePackJson;
      const citations: Record<string, CitationClause> = {};
      for (const src of raw.official_sources ?? []) {
        citations[src.citation_id] = {
          citation_id: src.citation_id,
          title: src.title,
          source_document: src.url,
          clause_text: src.excerpt || src.title,
          effective_date: src.issued_date ?? undefined,
          url: src.url,
        };
      }
      const rules = [
        ...(raw.eligibility_rules?.inclusion?.children ?? []),
        ...(raw.eligibility_rules?.exclusions ?? []),
      ].map((r, idx) => ({
        rule_id: r.rule_id ?? `RULE-${idx + 1}`,
        description: r.description ?? '',
        citation_id: r.citation_id ?? '',
      }));

      return {
        pack_id: raw.pack_id,
        title: raw.name_en,
        name_en: raw.name_en,
        name_ta: raw.name_ta,
        name_hi: raw.name_hi,
        jurisdiction: raw.jurisdiction,
        department: raw.jurisdiction,
        version: raw.version,
        status: raw.status,
        description: raw.description_en ?? '',
        citations,
        rules,
      };
    } catch {
      return DEMO_PACK_DETAILS[packId] ?? null;
    }
  }

  public async fetchTelemetry(): Promise<TelemetryResponse> {
    if (this.config.offlineDemoMode || this.mode === 'demo') {
      return buildDemoTelemetry(this.demoSession);
    }
    try {
      const res = await fetch(`${this.restBase()}/api/admin/telemetry`);
      if (!res.ok) throw new Error('telemetry_failed');
      return await res.json();
    } catch {
      return buildDemoTelemetry(this.demoSession);
    }
  }

  public async fetchSessionAudit(): Promise<SessionAuditResponse> {
    if (this.config.offlineDemoMode || this.mode === 'demo') {
      return buildDemoAudit(this.demoSession);
    }
    try {
      const res = await fetch(
        `${this.restBase()}/api/admin/sessions/${encodeURIComponent(this.sessionId)}/audit`
      );
      if (!res.ok) throw new Error('audit_failed');
      const raw = (await res.json()) as {
        session: {
          session_id: string;
          state: SessionAuditResponse['state'];
          active_pack_id: string | null;
          language: LanguageCode;
          proxy_mode: boolean;
          slots: SessionAuditResponse['slots'];
          audit_trail: Array<{
            turn_index: number;
            from_state: SessionAuditResponse['state'];
            to_state: SessionAuditResponse['state'];
            reason: string;
            timestamp: string;
          }>;
        };
        telemetry_turns: SessionAuditResponse['telemetry_turns'];
        total_cost_inr: number;
        total_cost_usd: number;
      };
      return {
        session_id: raw.session.session_id,
        state: raw.session.state,
        active_pack_id: raw.session.active_pack_id,
        language: raw.session.language,
        proxy_mode: raw.session.proxy_mode,
        slots: raw.session.slots,
        audit_trail: raw.session.audit_trail.map((a) => ({
          turn: a.turn_index,
          from_state: a.from_state,
          to_state: a.to_state,
          event: a.reason,
          timestamp: a.timestamp,
        })),
        telemetry_turns: raw.telemetry_turns ?? [],
        total_cost_inr: raw.total_cost_inr ?? 0,
        total_cost_usd: raw.total_cost_usd ?? 0,
      };
    } catch {
      return buildDemoAudit(this.demoSession);
    }
  }

  public async prewarmTtsCache(): Promise<{ ok: boolean; warmed_prompts: number }> {
    if (this.config.offlineDemoMode || this.mode === 'demo') {
      return { ok: true, warmed_prompts: 18 };
    }
    try {
      const res = await fetch(`${this.restBase()}/api/admin/cache/prewarm`, {
        method: 'POST',
      });
      if (!res.ok) throw new Error('prewarm_failed');
      const data = (await res.json()) as { warmed?: number; warmed_prompts?: number };
      return { ok: true, warmed_prompts: data.warmed ?? data.warmed_prompts ?? 0 };
    } catch {
      return { ok: false, warmed_prompts: 0 };
    }
  }

  public async fetchCompilerQueue(): Promise<{ jobs: DemandJob[] }> {
    if (this.config.offlineDemoMode || this.mode === 'demo') {
      return { jobs: DEMO_ADMIN_PACKS.queue };
    }
    const res = await fetch(`${this.restBase()}/api/admin/compiler/queue`);
    if (!res.ok) throw new Error(`queue_failed_${res.status}`);
    return await res.json();
  }

  public async fetchStagingPacks(): Promise<StagingPacksResponse> {
    if (this.config.offlineDemoMode || this.mode === 'demo') {
      return {
        count: DEMO_ADMIN_PACKS.staging.length,
        packs: DEMO_ADMIN_PACKS.staging.map((id) => ({
          pack_id: id,
          filename: `${id.toLowerCase().replace('-', '_')}.json`,
          service_pack: { pack_id: id, status: 'STAGING' },
          qa_report: null,
        })),
      };
    }
    const res = await fetch(`${this.restBase()}/api/admin/compiler/staging`);
    if (!res.ok) throw new Error(`staging_failed_${res.status}`);
    return await res.json();
  }

  public async compileServicePack(req: CompilePackRequest): Promise<CompilePackResponse> {
    const res = await fetch(`${this.restBase()}/api/admin/compiler/compile`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body?.detail?.message || body?.detail || `compile_failed_${res.status}`);
    }
    return await res.json();
  }

  public async approveStagingPack(packId: string): Promise<ApprovePackResponse> {
    const res = await fetch(
      `${this.restBase()}/api/admin/compiler/approve/${encodeURIComponent(packId)}`,
      { method: 'POST' }
    );
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body?.detail || `approve_failed_${res.status}`);
    }
    return await res.json();
  }

  public getDemoSessionSnapshot(): DemoSession {
    return this.demoSession;
  }

  public destroy(): void {
    this.destroyed = true;
    this.closeSocket();
    this.listeners.clear();
    this.statusListeners.clear();
  }
}
