import {
  CHART_BUCKETS,
  type ActivityEvent,
  type ActorName,
  type ApprovalInfo,
  type DeliveryState,
  type DiffLine,
  type ProjectRecord,
  type TaskCriterion,
  type TaskRecord,
  type TaskStatus,
  type TaskVerdict,
} from './dashboardData';

export interface QueueProjectPayload {
  key: string;
  projectName?: string | null;
  planTitle?: string | null;
  description?: string | null;
  branch?: string | null;
  head?: string | null;
  bindingState?: string | null;
  bindingCode?: string | null;
  criteriaLocked?: number | null;
  reviewerAgent?: string | null;
  workerAgent?: string | null;
  hasDatabase?: boolean;
}

export interface QueueVerdictPayload {
  verdict: string;
  run?: string | number | null;
  maxRuns?: number | null;
  timestamp?: string | null;
  add?: number | null;
  del?: number | null;
  note?: string | null;
}

export interface QueueTaskPayload {
  id: string;
  projectKey: string;
  title?: string | null;
  status?: string | null;
  rework?: boolean;
  leaseHolder?: string | null;
  leaseUntil?: string | null;
  lastHeartbeatAt?: string | null;
  leaseTtlMax?: number | null;
  deliveryStatus?: string | null;
  deliveryAttempts?: number | null;
  deliveryMaxAttempts?: number | null;
  deliveryNote?: string | null;
  run?: string | number | null;
  maxRuns?: number | null;
  files?: number | null;
  add?: number | null;
  del?: number | null;
  planLabel?: string | null;
  summary?: string | null;
  checks?: string | null;
  reviewEvidence?: Record<string, string> | null;
  approval?: Partial<ApprovalInfo> | null;
  criteria?: Array<{ state?: string; text?: string }>;
  diffSnippet?: Array<{ type?: string; text?: string }>;
  verdicts?: QueueVerdictPayload[];
  audit?: Array<{ ts?: string; msg?: string }>;
  updatedAt?: string | null;
  hasReport?: boolean | null;
  screenshotPaths?: Array<string | null>;
  evidencePaths?: Array<string | null>;
}

export interface QueueEventPayload {
  id?: string;
  projectKey?: string;
  taskId?: string;
  actor?: string;
  eventType?: string;
  message?: string;
  ts?: string | null;
  severity?: string | null;
  payload?: Record<string, unknown>;
}

export interface OutboxSummary {
  sending: number;
  queued: number;
  acknowledged: number;
  completed: number;
  failed: number;
  unknown: number;
}

export interface QueueApiPayload {
  generatedAt: string;
  source: 'sqlite-ro' | 'unavailable';
  version?: string;
  queueDirExists: boolean;
  projectCount: number;
  projects: QueueProjectPayload[];
  tasks: QueueTaskPayload[];
  events: QueueEventPayload[];
  outboxSummary?: OutboxSummary;
  errors?: string[];
  message?: string | null;
}

export interface MappedQueueData {
  projects: ProjectRecord[];
  tasks: TaskRecord[];
  events: ActivityEvent[];
  generatedAt: string;
  source: 'sqlite-ro' | 'unavailable';
  queueDirExists: boolean;
  outboxSummary: OutboxSummary;
  errors: string[];
  message: string | null;
}

const EMPTY_OUTBOX: OutboxSummary = {
  sending: 0,
  queued: 0,
  acknowledged: 0,
  completed: 0,
  failed: 0,
  unknown: 0,
};

/**
 * Derive a short, human-readable project label from the first words of the
 * bound plan title, falling back to an 8-character hash prefix.
 */
export function deriveProjectName(
  projectKey: string,
  planTitle?: string | null,
): string {
  const cleaned = (planTitle ?? '')
    .replace(/[#*_`]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  if (cleaned) {
    const words = cleaned.split(' ').filter(Boolean).slice(0, 4);
    const label = words.join(' ').replace(/[,:;.\-]+$/, '');
    if (label) return label;
  }
  const safeKey = projectKey.trim();
  return safeKey ? safeKey.slice(0, 8) : 'unknown';
}

/**
 * Map raw cc-handoff queue statuses to dashboard UI vocabulary.
 */
export function mapQueueStatus(
  rawStatus?: string | null,
  options?: { isRework?: boolean; run?: number | null; verdictCount?: number },
): TaskStatus {
  const status = (rawStatus ?? '').trim().toUpperCase();
  if (status === 'PASSED' || status === 'PASS' || status === 'COMPLETED' || status === 'DONE') {
    return 'PASS';
  }
  if (status === 'READY_FOR_REVIEW' || status === 'AWAITING_REVIEW' || status === 'IN_REVIEW') {
    return 'AWAITING_REVIEW';
  }
  if (status === 'IN_PROGRESS' || status === 'RUNNING') {
    return 'IN_PROGRESS';
  }
  if (status === 'AWAITING_HUMAN_APPROVAL' || status === 'PENDING_APPROVAL') {
    return 'PENDING_APPROVAL';
  }
  if (status === 'NEEDS_HUMAN' || status === 'BLOCKED' || status === 'FAILED') {
    return 'BLOCKED';
  }
  if (status === 'REWORK' || status === 'CHANGES_REQUESTED') {
    return 'REWORK';
  }
  if (status === 'INSTRUCTION_READY') {
    const isRework =
      Boolean(options?.isRework) ||
      (typeof options?.run === 'number' && options.run > 1) ||
      (options?.verdictCount ?? 0) > 0;
    return isRework ? 'REWORK' : 'PENDING';
  }
  if (status === 'PENDING' || status === 'QUEUED') {
    return 'PENDING';
  }
  return 'PENDING';
}

/**
 * Map notification outbox states to dashboard delivery badges.
 */
export function mapDeliveryStatus(raw?: string | null): DeliveryState {
  const status = (raw ?? '').trim().toLowerCase();
  switch (status) {
    case 'completed':
    case 'acknowledged':
    case 'delivered':
    case 'sent':
    case 'ok':
      return 'DELIVERED';
    case 'sending':
    case 'queued':
    case 'pending':
      return 'QUEUED';
    case 'retrying':
      return 'RETRYING';
    case 'failed':
    case 'dead_letter':
    case 'error':
      return 'DEAD_LETTER';
    case 'unknown':
    default:
      return 'UNKNOWN';
  }
}

export function normalizeActor(raw?: string | null): Exclude<ActorName, 'All'> {
  const value = (raw ?? '').trim().toLowerCase();
  if (value.includes('review') || value.includes('codex')) return 'Reviewer';
  if (value.includes('owner') || value.includes('human') || value.includes('user')) return 'Owner';
  if (value.includes('work') || value.includes('claude') || value.includes('agent')) return 'Worker';
  return 'System';
}

export function normalizeLeaseHolder(raw?: string | null): 'Worker' | 'Reviewer' | null {
  const value = (raw ?? '').trim().toLowerCase();
  if (!value) return null;
  if (value.includes('review') || value.includes('codex')) return 'Reviewer';
  return 'Worker';
}

export function parseLeaseUntilMs(raw?: string | null): number | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!trimmed) return null;
  if (/^\d+(\.\d+)?$/.test(trimmed)) {
    const num = Number(trimmed);
    if (!Number.isFinite(num) || num <= 0) return null;
    // Treat Unix seconds vs milliseconds cleanly
    return num < 10_000_000_000 ? num * 1000 : num;
  }
  const parsed = Date.parse(trimmed);
  return Number.isFinite(parsed) ? parsed : null;
}

export function computeLeaseSecondsRemaining(
  leaseUntil: string | null | undefined,
  nowMs: number,
): { known: boolean; remainingSec: number } {
  const targetMs = parseLeaseUntilMs(leaseUntil);
  if (targetMs === null) {
    return { known: false, remainingSec: 0 };
  }
  return {
    known: true,
    remainingSec: Math.max(0, Math.floor((targetMs - nowMs) / 1000)),
  };
}

function formatUtcDisplay(ts?: string | null): string {
  if (!ts) return 'unknown';
  const parsed = Date.parse(ts);
  if (!Number.isFinite(parsed)) return ts;
  return new Date(parsed).toISOString().replace('T', ' ').slice(0, 16) + ' UTC';
}

function formatRelativeTime(ts: string | null | undefined, nowMs: number): string {
  if (!ts) return 'unknown';
  const parsed = Date.parse(ts);
  if (!Number.isFinite(parsed)) return '—';
  const diffSec = Math.max(0, Math.floor((nowMs - parsed) / 1000));
  if (diffSec < 60) return `${diffSec}s ago`;
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ${diffMin % 60}m ago`;
  const diffDays = Math.floor(diffHr / 24);
  return `${diffDays}d ago`;
}

function deriveBuckets(ts?: string | null): {
  hourBucket: string;
  dayBucket: string;
  weekBucket: string;
} {
  const parsed = ts ? Date.parse(ts) : Number.NaN;
  if (!Number.isFinite(parsed)) {
    return {
      hourBucket: CHART_BUCKETS.daily[CHART_BUCKETS.daily.length - 1],
      dayBucket: CHART_BUCKETS.weekly[CHART_BUCKETS.weekly.length - 1],
      weekBucket: CHART_BUCKETS.monthly[CHART_BUCKETS.monthly.length - 1],
    };
  }
  const date = new Date(parsed);
  const hour = date.getUTCHours();
  const hourBucket =
    hour < 10
      ? '09:00'
      : hour < 11
        ? '10:00'
        : hour < 12
          ? '11:00'
          : hour < 13
            ? '12:00'
            : hour < 14
              ? '13:00'
              : '14:00';
  const dayNames = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const dayBucket = dayNames[date.getUTCDay()] ?? 'Mon';
  const weekIdx = Math.min(3, Math.floor((date.getUTCDate() - 1) / 7));
  const weekBucket = CHART_BUCKETS.monthly[weekIdx] ?? 'Week 4';
  return { hourBucket, dayBucket, weekBucket };
}

function mapVerdictValue(raw?: string | null): 'PASS' | 'REWORK' | 'BLOCKED' {
  const v = (raw ?? '').trim().toUpperCase();
  if (v === 'PASS' || v === 'PASSED' || v === 'APPROVED') return 'PASS';
  if (v === 'BLOCKED' || v === 'NEEDS_HUMAN' || v === 'FAIL' || v === 'FAILED') return 'BLOCKED';
  return 'REWORK';
}

function eventDotColor(
  actor: Exclude<ActorName, 'All'>,
  eventType: string,
  severity?: string | null,
): ActivityEvent['dot'] {
  const lowerType = eventType.toLowerCase();
  const sev = (severity ?? '').toLowerCase();
  if (sev === 'error' || sev === 'critical' || lowerType.includes('fail') || lowerType.includes('block')) {
    return 'rose';
  }
  if (lowerType.includes('pass') || lowerType.includes('approv') || lowerType.includes('deliver')) {
    return 'mint';
  }
  if (lowerType.includes('rework') || lowerType.includes('retry') || lowerType.includes('await')) {
    return 'amber';
  }
  if (actor === 'Reviewer') return 'indigo';
  if (actor === 'Owner') return 'amber';
  if (actor === 'Worker') return 'cyan';
  return 'indigo';
}

function formatRunLabel(run: string | number | null | undefined, maxRuns?: number | null): string {
  const runNum = typeof run === 'number' ? run : Number.parseInt(String(run ?? ''), 10);
  if (Number.isFinite(runNum) && runNum > 0) {
    return maxRuns && maxRuns > 0 ? `Run ${runNum}/${maxRuns}` : `Run ${runNum}`;
  }
  if (typeof run === 'string' && run.trim()) return run.trim();
  return 'Run 1';
}

export function mapQueuePayload(
  payload: QueueApiPayload,
  nowMs: number = Date.now(),
): MappedQueueData {
  const projectKeyToName = new Map<string, string>();
  const projects: ProjectRecord[] = (payload.projects ?? []).map((p) => {
    const key = p.key || 'unknown';
    const name = p.projectName?.trim() || deriveProjectName(key, p.planTitle);
    projectKeyToName.set(key, name);
    const isLocked = (p.bindingState ?? '').toLowerCase().includes('lock');
    return {
      id: key,
      name,
      description: p.description?.trim() || (p.planTitle?.trim() || `Queue key ${key.slice(0, 12)}`),
      branch: p.branch?.trim() || 'unknown',
      head: p.head?.trim() || '—',
      binding: isLocked ? 'Plan Locked' : 'Unbound',
      bindingCode: p.bindingCode?.trim() || (isLocked ? 'locked' : 'None'),
      criteriaLocked: typeof p.criteriaLocked === 'number' ? Math.max(0, p.criteriaLocked) : 0,
      reviewerAgent: p.reviewerAgent,
      workerAgent: p.workerAgent,
    };
  });

  // Ensure tasks referencing a project key absent from codex-binding folders still resolve a label
  const ensureProjectLabel = (key: string) => {
    const existing = projectKeyToName.get(key);
    if (existing) return existing;
    const fallback = deriveProjectName(key, null);
    projectKeyToName.set(key, fallback);
    return fallback;
  };

  // Extract verdict events when a project has no dedicated verdicts table
  const eventVerdictsByTask = new Map<string, QueueVerdictPayload[]>();
  for (const ev of payload.events ?? []) {
    const etype = (ev.eventType ?? '').toLowerCase();
    const payloadVerdict =
      typeof ev.payload?.verdict === 'string' ? ev.payload.verdict : null;
    if (
      ev.taskId &&
      (payloadVerdict || etype.includes('verdict') || etype.includes('review_passed') || etype.includes('rework'))
    ) {
      const list = eventVerdictsByTask.get(ev.taskId) ?? [];
      list.push({
        verdict: payloadVerdict ?? (etype.includes('pass') ? 'PASS' : etype.includes('block') ? 'BLOCKED' : 'REWORK'),
        run: (ev.payload?.run as string | number | undefined) ?? null,
        maxRuns: (ev.payload?.max_runs as number | undefined) ?? null,
        timestamp: ev.ts ?? null,
        add: typeof ev.payload?.add === 'number' ? ev.payload.add : null,
        del: typeof ev.payload?.del === 'number' ? ev.payload.del : null,
        note: (typeof ev.payload?.note === 'string' ? ev.payload.note : ev.message) ?? '',
      });
      eventVerdictsByTask.set(ev.taskId, list);
    }
  }

  const tasks: TaskRecord[] = (payload.tasks ?? []).map((t) => {
    const projectKey = t.projectKey || 'unknown';
    ensureProjectLabel(projectKey);
    const runNum = typeof t.run === 'number' ? t.run : Number.parseInt(String(t.run ?? ''), 10);
    const rawVerdicts = (t.verdicts && t.verdicts.length > 0)
      ? t.verdicts
      : (eventVerdictsByTask.get(t.id) ?? []);

    const status = mapQueueStatus(t.status, {
      isRework: t.rework,
      run: Number.isFinite(runNum) ? runNum : null,
      verdictCount: rawVerdicts.length,
    });

    const leaseHolder = t.status?.toUpperCase() === 'IN_REVIEW'
      ? 'Reviewer' : normalizeLeaseHolder(t.leaseHolder);
    const leaseInfo = computeLeaseSecondsRemaining(t.leaseUntil, nowMs);
    const rawTtlMax = typeof t.leaseTtlMax === 'number' && t.leaseTtlMax > 0 ? t.leaseTtlMax : 0;
    const ttlMax = leaseInfo.known ? Math.max(rawTtlMax, leaseInfo.remainingSec, 1) : 0;

    const rawDelivery = (t.deliveryStatus ?? 'unknown').trim().toLowerCase() || 'unknown';
    const delivery = mapDeliveryStatus(rawDelivery);
    const attemptsText =
      typeof t.deliveryAttempts === 'number'
        ? t.deliveryMaxAttempts && t.deliveryMaxAttempts > 0
          ? `${t.deliveryAttempts} / ${t.deliveryMaxAttempts}`
          : String(t.deliveryAttempts)
        : '—';
    const deliveryNote = t.deliveryNote?.trim() || (rawDelivery !== 'unknown' ? `Outbox: ${rawDelivery}` : '');

    const criteria: TaskCriterion[] = (t.criteria ?? [])
      .filter((c) => c && typeof c.text === 'string' && c.text.trim())
      .map((c) => ({
        state: c.state === 'pass' || c.state === 'fail' ? c.state : 'pending',
        text: c.text!.trim(),
      }));

    const diffSnippet: DiffLine[] = (t.diffSnippet ?? [])
      .filter((d) => d && typeof d.text === 'string')
      .map((d) => ({
        type: d.type === 'hdr' || d.type === 'add' || d.type === 'del' ? d.type : 'ctx',
        text: d.text!,
      }));

    const verdicts: TaskVerdict[] = rawVerdicts.map((v) => {
      const buckets = deriveBuckets(v.timestamp);
      return {
        verdict: mapVerdictValue(v.verdict),
        run: formatRunLabel(v.run, v.maxRuns ?? t.maxRuns),
        time: formatRelativeTime(v.timestamp, nowMs),
        hourBucket: buckets.hourBucket,
        dayBucket: buckets.dayBucket,
        weekBucket: buckets.weekBucket,
        add: typeof v.add === 'number' ? v.add : (t.add ?? 0),
        del: typeof v.del === 'number' ? v.del : (t.del ?? 0),
        note: v.note?.trim() || 'Recorded review verdict',
      };
    });

    const approval: ApprovalInfo | null =
      status === 'PENDING_APPROVAL'
        ? {
            risk: t.approval?.risk || 'Owner Approval',
            tone: t.approval?.tone === 'rose' ? 'rose' : 'amber',
            requestedBy: t.approval?.requestedBy || 'System',
            waiting: t.approval?.waiting || formatRelativeTime(t.updatedAt, nowMs),
            reason: t.approval?.reason || 'Your decision is needed before work continues.',
            requestId: t.approval?.requestId ?? null,
          }
        : null;

    return {
      id: t.id,
      project: projectKey,
      title: t.title?.trim() || t.id,
      status,
      leaseHolder,
      leaseUntil: t.leaseUntil ?? null,
      lastHeartbeatAt: t.lastHeartbeatAt ?? null,
      leaseTtlKnown: leaseHolder ? leaseInfo.known : false,
      ttlSec: leaseHolder && leaseInfo.known ? leaseInfo.remainingSec : 0,
      ttlMax,
      delivery,
      deliveryNote,
      attempts: attemptsText,
      run: formatRunLabel(t.run, t.maxRuns),
      files: typeof t.files === 'number' ? t.files : 0,
      add: typeof t.add === 'number' ? t.add : 0,
      del: typeof t.del === 'number' ? t.del : 0,
      planLabel: t.planLabel?.trim() || 'Unbound',
      summary: t.summary?.trim() || '',
      checks: t.checks?.trim() || '',
      reviewEvidence: t.reviewEvidence || {},
      approval,
      criteria,
      diffSnippet,
      verdicts,
      audit: (t.audit ?? [])
        .filter((a) => a && typeof a.msg === 'string' && a.msg.trim())
        .map((a) => ({
          ts: formatUtcDisplay(a.ts),
          msg: a.msg!.trim(),
        })),
      hasReport: Boolean(t.hasReport),
      screenshotPaths: (t.screenshotPaths ?? []).filter(
        (p): p is string => typeof p === 'string' && p.trim().length > 0,
      ),
      evidencePaths: (t.evidencePaths ?? []).filter(
        (p): p is string => typeof p === 'string' && p.trim().length > 0,
      ),
    };
  });

  const events: ActivityEvent[] = (payload.events ?? [])
    .filter((ev) => Boolean(ev.taskId)) // drop task-less rows ("—") that read as noise
    .map((ev) => {
    const actor = normalizeActor(ev.actor);
    const projectKey = ev.projectKey || 'unknown';
    ensureProjectLabel(projectKey);
    return {
      dot: eventDotColor(actor, ev.eventType ?? '', ev.severity),
      actor,
      project: projectKey,
      taskId: ev.taskId || '—',
      msg: ev.message?.trim() || ev.eventType?.replace(/_/g, ' ') || 'Queue event recorded',
      rel: formatRelativeTime(ev.ts, nowMs),
      utc: formatUtcDisplay(ev.ts),
    };
  });

  return {
    projects,
    tasks,
    events,
    generatedAt: payload.generatedAt,
    source: payload.source,
    queueDirExists: Boolean(payload.queueDirExists),
    outboxSummary: { ...EMPTY_OUTBOX, ...(payload.outboxSummary ?? {}) },
    errors: payload.errors ?? [],
    message: payload.message ?? null,
  };
}
