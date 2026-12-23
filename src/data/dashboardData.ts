export type TaskStatus =
  | 'PASS'
  | 'IN_PROGRESS'
  | 'AWAITING_REVIEW'
  | 'PENDING'
  | 'REWORK'
  | 'PENDING_APPROVAL'
  | 'BLOCKED';

export type DeliveryState = 'DELIVERED' | 'QUEUED' | 'RETRYING' | 'DEAD_LETTER' | 'UNKNOWN';

export type ActorName = 'All' | 'Worker' | 'Reviewer' | 'Owner' | 'System';

export type ChartRange = 'daily' | 'weekly' | 'monthly';

export type SortKey = 'id' | 'status' | 'ttl' | 'delivery' | 'attempts';

export type SortDir = 'asc' | 'desc';

export type HealthFilter =
  | 'all'
  | 'leased'
  | 'pending'
  | 'failed'
  | TaskStatus;

export interface ProjectRecord {
  id: string;
  name: string;
  description: string;
  branch: string;
  head: string;
  binding: 'Plan Locked' | 'Unbound';
  bindingCode: string;
  criteriaLocked: number;
}

export interface ApprovalInfo {
  risk: string;
  tone: 'rose' | 'amber';
  requestedBy: Exclude<ActorName, 'All'>;
  waiting: string;
  reason: string;
}

export interface TaskCriterion {
  state: 'pass' | 'pending' | 'fail';
  text: string;
}

export interface DiffLine {
  type: 'hdr' | 'add' | 'del' | 'ctx';
  text: string;
}

export interface TaskVerdict {
  verdict: 'PASS' | 'REWORK' | 'BLOCKED';
  run: string;
  time: string;
  hourBucket: string;
  dayBucket: string;
  weekBucket: string;
  add: number;
  del: number;
  note: string;
}

export interface AuditEntry {
  ts: string;
  msg: string;
}

export interface TaskRecord {
  id: string;
  project: string;
  title: string;
  status: TaskStatus;
  leaseHolder: 'Worker' | 'Reviewer' | null;
  leaseUntil?: string | null;
  leaseTtlKnown?: boolean;
  ttlSec: number;
  ttlMax: number;
  delivery: DeliveryState;
  deliveryNote: string;
  attempts: string;
  run: string;
  files: number;
  add: number;
  del: number;
  planLabel: string;
  summary: string;
  approval: ApprovalInfo | null;
  criteria: TaskCriterion[];
  diffSnippet: DiffLine[];
  verdicts: TaskVerdict[];
  audit: AuditEntry[];
  hasReport?: boolean;
  screenshotPaths?: string[];
}

export interface ActivityEvent {
  dot: 'cyan' | 'indigo' | 'mint' | 'amber' | 'rose';
  actor: Exclude<ActorName, 'All'>;
  project: string;
  taskId: string;
  msg: string;
  rel: string;
  utc: string;
}

export interface ChartPoint {
  lbl: string;
  reports: number;
  pass: number;
}

export interface StatusMeta {
  label: string;
  color: string;
  textClass: string;
  dotClass: string;
  surfaceClass: string;
}

export const STATUS_ORDER: TaskStatus[] = [
  'PASS',
  'IN_PROGRESS',
  'AWAITING_REVIEW',
  'PENDING',
  'REWORK',
  'PENDING_APPROVAL',
  'BLOCKED',
];

export const STATUS_META: Record<TaskStatus, StatusMeta> = {
  PASS: {
    label: 'Passed',
    color: '#16e2b3',
    textClass: 'text-mint',
    dotClass: 'bg-mint',
    surfaceClass: 'bg-mint/10 text-mint border-mint/25',
  },
  IN_PROGRESS: {
    label: 'In Progress',
    color: '#22d3ee',
    textClass: 'text-cyan',
    dotClass: 'bg-cyan',
    surfaceClass: 'bg-cyan/10 text-cyan border-cyan/25',
  },
  AWAITING_REVIEW: {
    label: 'Awaiting Review',
    color: '#8b5cf6',
    textClass: 'text-[#c4b5fd]',
    dotClass: 'bg-[#8b5cf6]',
    surfaceClass: 'bg-[#8b5cf6]/12 text-[#c4b5fd] border-[#8b5cf6]/35',
  },
  PENDING: {
    label: 'Pending',
    color: '#60a5fa',
    textClass: 'text-[#93c5fd]',
    dotClass: 'bg-[#60a5fa]',
    surfaceClass: 'bg-[#3b82f6]/12 text-[#93c5fd] border-[#3b82f6]/35',
  },
  REWORK: {
    label: 'Rework',
    color: '#f97316',
    textClass: 'text-[#fdba74]',
    dotClass: 'bg-[#f97316]',
    surfaceClass: 'bg-[#f97316]/12 text-[#fdba74] border-[#f97316]/35',
  },
  PENDING_APPROVAL: {
    label: 'Needs Approval',
    color: '#eab308',
    textClass: 'text-[#fde047]',
    dotClass: 'bg-amber',
    surfaceClass: 'bg-amber/12 text-[#fde047] border-amber/35',
  },
  BLOCKED: {
    label: 'Blocked',
    color: '#f43f5e',
    textClass: 'text-[#fda4af]',
    dotClass: 'bg-rose',
    surfaceClass: 'bg-rose/12 text-[#fda4af] border-rose/35',
  },
};

export const DELIVERY_META: Record<
  DeliveryState,
  { textClass: string; surfaceClass: string; label: string }
> = {
  DELIVERED: {
    textClass: 'text-mint',
    surfaceClass: 'bg-mint/10 text-mint border-mint/25',
    label: 'Delivered',
  },
  QUEUED: {
    textClass: 'text-[#93c5fd]',
    surfaceClass: 'bg-[#3b82f6]/12 text-[#93c5fd] border-[#3b82f6]/35',
    label: 'Queued',
  },
  RETRYING: {
    textClass: 'text-[#fdba74]',
    surfaceClass: 'bg-[#f97316]/12 text-[#fdba74] border-[#f97316]/35',
    label: 'Retrying',
  },
  DEAD_LETTER: {
    textClass: 'text-[#fda4af]',
    surfaceClass: 'bg-rose/12 text-[#fda4af] border-rose/35',
    label: 'Failed',
  },
  UNKNOWN: {
    textClass: 'text-muted',
    surfaceClass: 'bg-white/[0.04] text-muted border-line-strong',
    label: 'Unknown',
  },
};

export const CHART_BUCKETS: Record<ChartRange, string[]> = {
  daily: ['09:00', '10:00', '11:00', '12:00', '13:00', '14:00'],
  weekly: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
  monthly: ['Week 1', 'Week 2', 'Week 3', 'Week 4'],
};

export const PROJECTS: ProjectRecord[] = [
  {
    id: 'claudex-core',
    name: 'claudex-core',
    description: 'Core queue and sync service',
    branch: 'main',
    head: '9f4c2a1',
    binding: 'Plan Locked',
    bindingCode: 'plan-9f4c',
    criteriaLocked: 6,
  },
  {
    id: 'billing-api',
    name: 'billing-api',
    description: 'Payments and webhook service',
    branch: 'release/v2.4',
    head: 'c81e0b4',
    binding: 'Plan Locked',
    bindingCode: 'plan-3c8b',
    criteriaLocked: 5,
  },
  {
    id: 'merchant-portal',
    name: 'merchant-portal',
    description: 'Customer dashboard interface',
    branch: 'feat/webhooks-ui',
    head: '5a2d9e7',
    binding: 'Plan Locked',
    bindingCode: 'plan-7a12',
    criteriaLocked: 4,
  },
  {
    id: 'infra-scripts',
    name: 'infra-scripts',
    description: 'Release and tooling scripts',
    branch: 'main',
    head: 'e4b71d3',
    binding: 'Unbound',
    bindingCode: 'None',
    criteriaLocked: 0,
  },
];

export const INITIAL_TASKS: TaskRecord[] = [
  {
    id: 'T-104',
    project: 'claudex-core',
    title: 'Safe read-only database mode',
    status: 'IN_PROGRESS',
    leaseHolder: 'Worker',
    ttlSec: 274,
    ttlMax: 420,
    delivery: 'DELIVERED',
    deliveryNote: 'Delivered in 18ms',
    attempts: '1 / 3',
    run: 'Run 1/3',
    files: 3,
    add: 142,
    del: 38,
    planLabel: 'Locked · plan-9f4c',
    summary:
      'Opens dashboard database reads in read-only mode so polling never blocks active task updates.',
    approval: null,
    criteria: [
      { state: 'pass', text: 'Dashboard opens database in read-only mode' },
      { state: 'pass', text: 'Falls back to cached snapshot when busy' },
      { state: 'pending', text: 'Test simultaneous reads and writes' },
    ],
    diffSnippet: [
      { type: 'hdr', text: '@@ database.py @@' },
      { type: 'del', text: '- conn = connect(db_path)' },
      { type: 'add', text: '+ conn = connect_readonly(db_path, timeout=2.0)' },
      { type: 'ctx', text: '  return conn' },
    ],
    verdicts: [],
    audit: [
      { ts: '14:27 UTC', msg: 'Worker renewed task lock for 7 minutes.' },
      { ts: '14:22 UTC', msg: 'Plan locked with 3 checklist items.' },
    ],
  },
  {
    id: 'T-103',
    project: 'billing-api',
    title: 'Verify incoming webhook signatures',
    status: 'IN_PROGRESS',
    leaseHolder: 'Worker',
    ttlSec: 148,
    ttlMax: 420,
    delivery: 'DELIVERED',
    deliveryNote: 'Delivered in 24ms',
    attempts: '1 / 3',
    run: 'Run 1/3',
    files: 4,
    add: 118,
    del: 26,
    planLabel: 'Locked · plan-3c8b',
    summary:
      'Checks webhook signatures and rejects expired requests older than five minutes.',
    approval: null,
    criteria: [
      { state: 'pass', text: 'Compare signatures safely' },
      { state: 'pending', text: 'Reject requests older than 5 minutes' },
      { state: 'pending', text: 'Add tests for invalid signatures' },
    ],
    diffSnippet: [
      { type: 'hdr', text: '@@ webhooks.py @@' },
      { type: 'add', text: '+ if not verify_signature(payload, sig, secret):' },
      { type: 'add', text: '+     raise UnauthorizedError("Invalid signature")' },
      { type: 'ctx', text: '  return True' },
    ],
    verdicts: [],
    audit: [
      { ts: '14:26 UTC', msg: 'Worker saved draft changes.' },
      { ts: '14:19 UTC', msg: 'Task alert delivered to Worker.' },
    ],
  },
  {
    id: 'T-102',
    project: 'merchant-portal',
    title: 'Retry failed CSV uploads automatically',
    status: 'AWAITING_REVIEW',
    leaseHolder: 'Reviewer',
    ttlSec: 49,
    ttlMax: 300,
    delivery: 'QUEUED',
    deliveryNote: 'Waiting for pickup · 12s',
    attempts: '1 / 5',
    run: 'Run 1/3',
    files: 2,
    add: 84,
    del: 14,
    planLabel: 'Locked · plan-7a12',
    summary:
      'Saves failed CSV uploads and retries them automatically up to 5 times.',
    approval: null,
    criteria: [
      { state: 'pass', text: 'Space out retries automatically' },
      { state: 'pass', text: 'Stop cleanly after 5 attempts' },
      { state: 'pass', text: 'No new packages added' },
    ],
    diffSnippet: [
      { type: 'hdr', text: '@@ sync.py @@' },
      { type: 'del', text: '- delay = 5' },
      { type: 'add', text: '+ delay = min(60, 2 ** attempt)' },
    ],
    verdicts: [],
    audit: [
      { ts: '14:25 UTC', msg: 'Reviewer started read-only review.' },
      { ts: '14:24 UTC', msg: 'Review alert placed in queue.' },
    ],
  },
  {
    id: 'T-101',
    project: 'claudex-core',
    title: 'Release expired task locks automatically',
    status: 'AWAITING_REVIEW',
    leaseHolder: null,
    ttlSec: 0,
    ttlMax: 300,
    delivery: 'QUEUED',
    deliveryNote: 'Queued 1m ago',
    attempts: '0 / 5',
    run: 'Run 1/3',
    files: 2,
    add: 62,
    del: 11,
    planLabel: 'Locked · plan-9f4c',
    summary:
      'Frees locks whose timers have run out so other tasks are not stuck waiting.',
    approval: null,
    criteria: [
      { state: 'pass', text: 'Only clear expired locks' },
      { state: 'pass', text: 'Record cleanup in activity log' },
    ],
    diffSnippet: [
      { type: 'hdr', text: '@@ locks.py @@' },
      { type: 'add', text: '+ release_expired_locks(now())' },
    ],
    verdicts: [],
    audit: [{ ts: '14:23 UTC', msg: 'Worker submitted changes for review.' }],
  },
  {
    id: 'T-100',
    project: 'billing-api',
    title: 'Add index to speed up ledger queries',
    status: 'PENDING_APPROVAL',
    leaseHolder: null,
    ttlSec: 0,
    ttlMax: 300,
    delivery: 'DELIVERED',
    deliveryNote: 'Owner notified',
    attempts: '1 / 3',
    run: 'Run 1/3',
    files: 2,
    add: 48,
    del: 4,
    planLabel: 'Locked · plan-3c8b',
    summary:
      'Adds a database index to make tenant billing history queries much faster.',
    approval: {
      risk: 'Database Change',
      tone: 'rose',
      requestedBy: 'Worker',
      waiting: '42m',
      reason: 'Database changes require owner approval before running.',
    },
    criteria: [
      { state: 'pass', text: 'Backup verified before change' },
      { state: 'pending', text: 'Owner approval required' },
    ],
    diffSnippet: [
      { type: 'hdr', text: '@@ 0014_ledger_idx.sql @@' },
      { type: 'add', text: '+ CREATE INDEX idx_ledger_tenant_ts' },
      { type: 'add', text: '+   ON ledger_events (tenant_id, created_at DESC);' },
    ],
    verdicts: [],
    audit: [{ ts: '13:47 UTC', msg: 'Paused for owner approval (Database Change).' }],
  },
  {
    id: 'T-099',
    project: 'infra-scripts',
    title: 'Update webhook signing keys for v2.4',
    status: 'PENDING_APPROVAL',
    leaseHolder: null,
    ttlSec: 0,
    ttlMax: 300,
    delivery: 'DELIVERED',
    deliveryNote: 'Owner notified',
    attempts: '1 / 3',
    run: 'Run 1/3',
    files: 3,
    add: 31,
    del: 18,
    planLabel: 'Unbound',
    summary:
      'Replaces the old webhook signing key and prepares release tag v2.4.1.',
    approval: {
      risk: 'Release Change',
      tone: 'amber',
      requestedBy: 'Reviewer',
      waiting: '1h 15m',
      reason: 'Key updates and releases require explicit owner approval.',
    },
    criteria: [
      { state: 'pending', text: 'Lock plan before releasing' },
      { state: 'pending', text: 'Owner approval required' },
    ],
    diffSnippet: [
      { type: 'hdr', text: '@@ config/scopes.yaml @@' },
      { type: 'del', text: '- webhook_sign_key: legacy-v1' },
      { type: 'add', text: '+ webhook_sign_key: rotated-v2' },
    ],
    verdicts: [],
    audit: [{ ts: '13:14 UTC', msg: 'Paused for owner approval (Release Change).' }],
  },
  {
    id: 'T-098',
    project: 'infra-scripts',
    title: 'Fix empty file crash in search index',
    status: 'REWORK',
    leaseHolder: null,
    ttlSec: 0,
    ttlMax: 300,
    delivery: 'RETRYING',
    deliveryNote: 'Retry 2 of 5 · 30s wait',
    attempts: '2 / 5',
    run: 'Run 2/3',
    files: 2,
    add: 94,
    del: 17,
    planLabel: 'Unbound',
    summary:
      'Reviewer asked for a small fix so empty markdown files do not crash indexing.',
    approval: null,
    criteria: [
      { state: 'pass', text: 'Read files using UTF-8 encoding' },
      { state: 'fail', text: 'Skip empty files safely' },
    ],
    diffSnippet: [
      { type: 'hdr', text: '@@ indexer.py @@' },
      { type: 'del', text: '- text = path.read_text()' },
      { type: 'add', text: '+ text = path.read_text(encoding="utf-8-sig")' },
      { type: 'add', text: '+ if not text.strip(): return None' },
    ],
    verdicts: [
      {
        verdict: 'REWORK',
        run: 'Run 2/3',
        time: '18m ago',
        hourBucket: '14:00',
        dayBucket: 'Sun',
        weekBucket: 'Week 4',
        add: 94,
        del: 17,
        note: 'Empty files still trigger an error.',
      },
    ],
    audit: [
      { ts: '14:18 UTC', msg: 'Retrying notification (attempt 2 of 5).' },
      { ts: '14:06 UTC', msg: 'Reviewer requested rework on empty files.' },
    ],
  },
  {
    id: 'T-097',
    project: 'billing-api',
    title: 'Send server error alerts to Slack',
    status: 'BLOCKED',
    leaseHolder: null,
    ttlSec: 0,
    ttlMax: 300,
    delivery: 'DEAD_LETTER',
    deliveryNote: 'Stopped after 5 attempts',
    attempts: '5 / 5',
    run: 'Run 3/3',
    files: 1,
    add: 29,
    del: 6,
    planLabel: 'Locked · plan-3c8b',
    summary:
      'Paused because the review alert failed five times in a row.',
    approval: null,
    criteria: [
      { state: 'pass', text: 'Format concise error message' },
      { state: 'fail', text: 'Deliver review alert' },
    ],
    diffSnippet: [
      { type: 'hdr', text: '@@ alerts.py @@' },
      { type: 'add', text: '+ if event.status >= 500:' },
      { type: 'add', text: '+     send_alert(event.id, event.status)' },
    ],
    verdicts: [
      {
        verdict: 'BLOCKED',
        run: 'Run 3/3',
        time: '34m ago',
        hourBucket: '13:00',
        dayBucket: 'Sat',
        weekBucket: 'Week 4',
        add: 29,
        del: 6,
        note: 'Alert delivery failed after 5 attempts.',
      },
    ],
    audit: [{ ts: '13:55 UTC', msg: 'Alert stopped after 5 failed attempts.' }],
  },
  {
    id: 'T-096',
    project: 'claudex-core',
    title: 'Standardize export timestamps to UTC',
    status: 'PASS',
    leaseHolder: null,
    ttlSec: 0,
    ttlMax: 300,
    delivery: 'DELIVERED',
    deliveryNote: 'Delivered in 11ms',
    attempts: '1 / 3',
    run: 'Run 1/3',
    files: 2,
    add: 64,
    del: 18,
    planLabel: 'Locked · plan-9f4c',
    summary:
      'Exports now use consistent UTC timestamps across all files.',
    approval: null,
    criteria: [
      { state: 'pass', text: 'All timestamps saved in UTC' },
      { state: 'pass', text: 'Tests cover timezone edge cases' },
    ],
    diffSnippet: [
      { type: 'hdr', text: '@@ export.py @@' },
      { type: 'del', text: '- return datetime.now().isoformat()' },
      { type: 'add', text: '+ return utc_now_iso()' },
    ],
    verdicts: [
      {
        verdict: 'PASS',
        run: 'Run 1/3',
        time: '22m ago',
        hourBucket: '14:00',
        dayBucket: 'Sun',
        weekBucket: 'Week 4',
        add: 64,
        del: 18,
        note: 'All exports now match UTC format.',
      },
    ],
    audit: [{ ts: '14:07 UTC', msg: 'Reviewer marked task as Passed.' }],
  },
  {
    id: 'T-095',
    project: 'merchant-portal',
    title: 'Improve keyboard navigation in settings',
    status: 'PASS',
    leaseHolder: null,
    ttlSec: 0,
    ttlMax: 300,
    delivery: 'DELIVERED',
    deliveryNote: 'Delivered in 14ms',
    attempts: '1 / 3',
    run: 'Run 1/3',
    files: 3,
    add: 112,
    del: 31,
    planLabel: 'Locked · plan-7a12',
    summary:
      'Makes the settings panel easier to use with a keyboard and Escape key.',
    approval: null,
    criteria: [
      { state: 'pass', text: 'Escape closes the panel' },
      { state: 'pass', text: 'Focus returns to the button' },
    ],
    diffSnippet: [
      { type: 'hdr', text: '@@ settings.ts @@' },
      { type: 'add', text: '+ if (event.key === "Escape") closePanel();' },
    ],
    verdicts: [
      {
        verdict: 'PASS',
        run: 'Run 1/3',
        time: '51m ago',
        hourBucket: '13:00',
        dayBucket: 'Fri',
        weekBucket: 'Week 3',
        add: 112,
        del: 31,
        note: 'Keyboard checks passed on desktop and mobile.',
      },
    ],
    audit: [],
  },
  {
    id: 'T-094',
    project: 'billing-api',
    title: 'Prevent duplicate refund requests',
    status: 'PASS',
    leaseHolder: null,
    ttlSec: 0,
    ttlMax: 300,
    delivery: 'DELIVERED',
    deliveryNote: 'Delivered in 19ms',
    attempts: '1 / 3',
    run: 'Run 1/3',
    files: 2,
    add: 87,
    del: 9,
    planLabel: 'Locked · plan-3c8b',
    summary:
      'Stops accidental double refunds when a client retries a request.',
    approval: null,
    criteria: [{ state: 'pass', text: 'Duplicate request returns saved result' }],
    diffSnippet: [
      { type: 'add', text: '+ if seen(request_id): return saved_result(request_id)' },
    ],
    verdicts: [
      {
        verdict: 'PASS',
        run: 'Run 1/3',
        time: '1h ago',
        hourBucket: '12:00',
        dayBucket: 'Thu',
        weekBucket: 'Week 3',
        add: 87,
        del: 9,
        note: 'Duplicate checks run before saving.',
      },
    ],
    audit: [],
  },
  {
    id: 'T-093',
    project: 'claudex-core',
    title: 'Fix lock renewal conflicts under load',
    status: 'PASS',
    leaseHolder: null,
    ttlSec: 0,
    ttlMax: 300,
    delivery: 'DELIVERED',
    deliveryNote: 'Delivered in 15ms',
    attempts: '2 / 3',
    run: 'Run 2/3',
    files: 4,
    add: 156,
    del: 42,
    planLabel: 'Locked · plan-9f4c',
    summary:
      'Prevents conflicts when multiple tasks renew locks at the same time.',
    approval: null,
    criteria: [{ state: 'pass', text: 'Passed 50 simultaneous renewals' }],
    diffSnippet: [{ type: 'add', text: '+ with atomic_lock_transaction():' }],
    verdicts: [
      {
        verdict: 'PASS',
        run: 'Run 2/3',
        time: '1h 20m ago',
        hourBucket: '11:00',
        dayBucket: 'Wed',
        weekBucket: 'Week 2',
        add: 156,
        del: 42,
        note: 'Conflicts resolved cleanly.',
      },
      {
        verdict: 'REWORK',
        run: 'Run 1/3',
        time: '2h 10m ago',
        hourBucket: '10:00',
        dayBucket: 'Tue',
        weekBucket: 'Week 2',
        add: 110,
        del: 28,
        note: 'Add retry loop when database is busy.',
      },
    ],
    audit: [],
  },
  {
    id: 'T-092',
    project: 'merchant-portal',
    title: 'Add progress bars to project cards',
    status: 'PASS',
    leaseHolder: null,
    ttlSec: 0,
    ttlMax: 300,
    delivery: 'DELIVERED',
    deliveryNote: 'Delivered in 13ms',
    attempts: '1 / 3',
    run: 'Run 1/3',
    files: 1,
    add: 74,
    del: 12,
    planLabel: 'Locked · plan-7a12',
    summary:
      'Shows task progress clearly on each project card.',
    approval: null,
    criteria: [{ state: 'pass', text: 'Works cleanly on desktop and mobile' }],
    diffSnippet: [{ type: 'add', text: '+ .progress-bar { display: flex; height: 7px; }' }],
    verdicts: [
      {
        verdict: 'PASS',
        run: 'Run 1/3',
        time: '2h ago',
        hourBucket: '09:00',
        dayBucket: 'Mon',
        weekBucket: 'Week 1',
        add: 74,
        del: 12,
        note: 'Layout verified across screen sizes.',
      },
    ],
    audit: [],
  },
];

export const EVENTS: ActivityEvent[] = [
  { dot: 'cyan', actor: 'Worker', project: 'claudex-core', taskId: 'T-104', msg: 'Renewed lock on safe read-only database mode.', rel: '1m ago', utc: '2026-12-22 14:27 UTC' },
  { dot: 'indigo', actor: 'System', project: 'merchant-portal', taskId: 'T-102', msg: 'Queued review alert for CSV upload retries.', rel: '2m ago', utc: '2026-12-22 14:26 UTC' },
  { dot: 'cyan', actor: 'Worker', project: 'billing-api', taskId: 'T-103', msg: 'Saved draft changes for webhook signature checks.', rel: '4m ago', utc: '2026-12-22 14:24 UTC' },
  { dot: 'indigo', actor: 'Reviewer', project: 'merchant-portal', taskId: 'T-102', msg: 'Started read-only review of CSV upload retries.', rel: '5m ago', utc: '2026-12-22 14:23 UTC' },
  { dot: 'mint', actor: 'Reviewer', project: 'claudex-core', taskId: 'T-096', msg: 'Marked UTC timestamp task as Passed.', rel: '9m ago', utc: '2026-12-22 14:19 UTC' },
  { dot: 'amber', actor: 'System', project: 'infra-scripts', taskId: 'T-098', msg: 'Retrying alert delivery (attempt 2 of 5).', rel: '11m ago', utc: '2026-12-22 14:17 UTC' },
  { dot: 'indigo', actor: 'Worker', project: 'claudex-core', taskId: 'T-101', msg: 'Submitted expired lock cleanup for review.', rel: '14m ago', utc: '2026-12-22 14:14 UTC' },
  { dot: 'amber', actor: 'Reviewer', project: 'infra-scripts', taskId: 'T-098', msg: 'Requested rework to handle empty files safely.', rel: '18m ago', utc: '2026-12-22 14:10 UTC' },
  { dot: 'rose', actor: 'System', project: 'billing-api', taskId: 'T-097', msg: 'Alert stopped after 5 failed delivery attempts.', rel: '34m ago', utc: '2026-12-22 13:54 UTC' },
  { dot: 'amber', actor: 'Owner', project: 'billing-api', taskId: 'T-100', msg: 'Approval needed for ledger index update.', rel: '42m ago', utc: '2026-12-22 13:46 UTC' },
  { dot: 'mint', actor: 'Reviewer', project: 'merchant-portal', taskId: 'T-095', msg: 'Marked keyboard navigation task as Passed.', rel: '51m ago', utc: '2026-12-22 13:37 UTC' },
  { dot: 'amber', actor: 'Owner', project: 'infra-scripts', taskId: 'T-099', msg: 'Approval needed for webhook key rotation.', rel: '1h 15m', utc: '2026-12-22 13:13 UTC' },
];

export const HEALTH_FILTER_CHIPS: { id: HealthFilter; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'leased', label: 'Active Lock' },
  { id: 'pending', label: 'Pending' },
  { id: 'failed', label: 'Retrying / Failed' },
  { id: 'AWAITING_REVIEW', label: 'Awaiting Review' },
  { id: 'IN_PROGRESS', label: 'In Progress' },
  { id: 'PENDING', label: 'Pending' },
  { id: 'REWORK', label: 'Rework' },
  { id: 'PENDING_APPROVAL', label: 'Needs Approval' },
  { id: 'BLOCKED', label: 'Blocked' },
  { id: 'PASS', label: 'Passed' },
];

export const NAV_SECTIONS = [
  { id: 'overview', label: 'Overview' },
  { id: 'approvals', label: 'Pending Approvals' },
  { id: 'health', label: 'Task Queue & Status' },
  { id: 'activity', label: 'Activity Feed' },
  { id: 'reviews', label: 'Review History' },
  { id: 'projects', label: 'Projects' },
] as const;
