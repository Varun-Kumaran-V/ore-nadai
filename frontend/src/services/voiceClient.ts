import type {
  AdminPacksResponse,
  ApprovePackResponse,
  CitationClause,
  ClientEvent,
  CompilePackRequest,
  CompilePackResponse,
  ConnectionConfig,
  ConnectionStatus,
  DemandJob,
  LanguageCode,
  PackDetail,
  ServerEvent,
  SessionAuditResponse,
  StagingPacksResponse,
  TelemetryResponse,
} from '../types/contract';

export const SESSION_STORAGE_KEY = 'ore_nadai_session_id';
export const CONFIG_STORAGE_KEY = 'ore_nadai_connection_config_v2';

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

function getEnvDefault(key: string): string {
  const env = (import.meta as unknown as { env?: Record<string, string | undefined> }).env;
  const val = env?.[key];
  return val && val.trim().length > 0 ? val.trim() : '';
}

export function loadConnectionConfig(): ConnectionConfig {
  const fallback: ConnectionConfig = {
    restBaseUrl: getEnvDefault('VITE_API_BASE_URL'),
    wsBaseUrl: getEnvDefault('VITE_WS_BASE_URL'),
  };
  if (typeof window === 'undefined') return fallback;
  try {
    const raw = window.localStorage.getItem(CONFIG_STORAGE_KEY);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw) as Partial<ConnectionConfig>;
    return {
      restBaseUrl: typeof parsed.restBaseUrl === 'string' ? parsed.restBaseUrl.trim() : fallback.restBaseUrl,
      wsBaseUrl: typeof parsed.wsBaseUrl === 'string' ? parsed.wsBaseUrl.trim() : fallback.wsBaseUrl,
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
export type ConnectionStateHandler = (status: ConnectionStatus) => void;

interface BackendRuleNode {
  rule_id?: string;
  description?: string;
  citation_id?: string;
  children?: BackendRuleNode[];
}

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
      children?: BackendRuleNode[];
    };
    exclusions?: BackendRuleNode[];
  };
}

function flattenRuleLeaves(nodes: BackendRuleNode[] | undefined): Array<{
  rule_id: string;
  description: string;
  citation_id: string;
}> {
  if (!nodes) return [];
  const leaves: Array<{ rule_id: string; description: string; citation_id: string }> = [];
  for (const node of nodes) {
    if (Array.isArray(node.children) && node.children.length > 0) {
      leaves.push(...flattenRuleLeaves(node.children));
    } else {
      leaves.push({
        rule_id: node.rule_id ?? `RULE-${leaves.length + 1}`,
        description: node.description ?? '',
        citation_id: node.citation_id ?? '',
      });
    }
  }
  return leaves;
}

export class VoiceClient {
  private ws: WebSocket | null = null;
  private config: ConnectionConfig;
  private sessionId: string;
  private listeners = new Set<ServerEventHandler>();
  private statusListeners = new Set<ConnectionStateHandler>();
  private mode: ConnectionStatus = 'connecting';
  private connectTimeout: number | null = null;
  private destroyed = false;

  constructor(sessionId: string, config: ConnectionConfig) {
    this.sessionId = sessionId;
    this.config = config;
  }

  public getMode(): ConnectionStatus {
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

  private setMode(next: ConnectionStatus): void {
    this.mode = next;
    this.statusListeners.forEach((fn) => fn(next));
  }

  private restBase(): string {
    return this.config.restBaseUrl.replace(/\/+$/, '');
  }

  private wsUrl(): string {
    const encodedId = encodeURIComponent(this.sessionId);
    const configured = this.config.wsBaseUrl.replace(/\/+$/, '');
    if (configured) {
      return `${configured}/ws/citizen/${encodedId}`;
    }
    const proto =
      typeof window !== 'undefined' && window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = typeof window !== 'undefined' ? window.location.host : 'localhost:5173';
    return `${proto}//${host}/ws/citizen/${encodedId}`;
  }

  public connect(): void {
    if (this.destroyed) return;
    this.closeSocket();
    this.setMode('connecting');

    const url = this.wsUrl();
    try {
      const ws = new WebSocket(url);
      this.ws = ws;

      this.connectTimeout = window.setTimeout(() => {
        if (ws.readyState !== WebSocket.OPEN) {
          this.markOffline();
        }
      }, 4000);

      ws.onopen = () => {
        this.clearConnectTimeout();
        this.setMode('live');
      };

      ws.onmessage = (msg) => {
        try {
          const parsed = JSON.parse(String(msg.data)) as ServerEvent;
          this.emitEvent(parsed);
        } catch {
          // ignore malformed event frames
        }
      };

      ws.onerror = () => {
        this.markOffline();
      };

      ws.onclose = () => {
        this.clearConnectTimeout();
        if (!this.destroyed) {
          this.setMode('offline');
        }
      };
    } catch {
      this.markOffline();
    }
  }

  private clearConnectTimeout(): void {
    if (this.connectTimeout !== null) {
      window.clearTimeout(this.connectTimeout);
      this.connectTimeout = null;
    }
  }

  private markOffline(): void {
    if (this.destroyed) return;
    this.closeSocket();
    this.setMode('offline');
  }

  private closeSocket(): void {
    this.clearConnectTimeout();
    if (this.ws) {
      this.ws.onopen = null;
      this.ws.onmessage = null;
      this.ws.onerror = null;
      this.ws.onclose = null;
      try {
        this.ws.close();
      } catch {
        // ignore close errors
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
    this.connect();
  }

  public sendEvent(event: Omit<ClientEvent, 'session_id'>): boolean {
    const fullEvent: ClientEvent = {
      ...event,
      session_id: this.sessionId,
    };

    if (this.mode === 'live' && this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(fullEvent));
      return true;
    }

    if (this.mode === 'connecting' && this.ws) {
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
      return true;
    }

    return false;
  }

  public async fetchHealth(): Promise<{
    status: string;
    env: string;
    currency: string;
    mock_speech_mode: string | boolean;
  }> {
    const res = await fetch(`${this.restBase()}/health`);
    if (!res.ok) throw new Error(`health_failed_${res.status}`);
    return await res.json();
  }

  public async fetchAdminPacks(): Promise<AdminPacksResponse> {
    const res = await fetch(`${this.restBase()}/api/admin/packs`);
    if (!res.ok) throw new Error(`packs_failed_${res.status}`);
    return await res.json();
  }

  public async fetchPackDetail(packId: string): Promise<PackDetail | null> {
    const res = await fetch(`${this.restBase()}/api/admin/packs/${encodeURIComponent(packId)}`);
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`pack_detail_failed_${res.status}`);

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
      ...flattenRuleLeaves(raw.eligibility_rules?.inclusion?.children),
      ...flattenRuleLeaves(raw.eligibility_rules?.exclusions),
    ];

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
  }

  public async fetchTelemetry(): Promise<TelemetryResponse> {
    const res = await fetch(`${this.restBase()}/api/admin/telemetry`);
    if (!res.ok) throw new Error(`telemetry_failed_${res.status}`);
    return await res.json();
  }

  public async fetchSessionAudit(): Promise<SessionAuditResponse> {
    const res = await fetch(
      `${this.restBase()}/api/admin/sessions/${encodeURIComponent(this.sessionId)}/audit`
    );
    if (!res.ok) throw new Error(`audit_failed_${res.status}`);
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
  }

  public async prewarmTtsCache(): Promise<{ ok: boolean; warmed_prompts: number }> {
    const res = await fetch(`${this.restBase()}/api/admin/cache/prewarm`, {
      method: 'POST',
    });
    if (!res.ok) throw new Error(`prewarm_failed_${res.status}`);
    const data = (await res.json()) as { warmed?: number; warmed_prompts?: number };
    return { ok: true, warmed_prompts: data.warmed ?? data.warmed_prompts ?? 0 };
  }

  public async fetchCompilerQueue(): Promise<{ jobs: DemandJob[] }> {
    const res = await fetch(`${this.restBase()}/api/admin/compiler/queue`);
    if (!res.ok) throw new Error(`queue_failed_${res.status}`);
    return await res.json();
  }

  public async fetchStagingPacks(): Promise<StagingPacksResponse> {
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

  public destroy(): void {
    this.destroyed = true;
    this.closeSocket();
    this.listeners.clear();
    this.statusListeners.clear();
  }
}
