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
  reviewerAgent?: string | null;
  workerAgent?: string | null;
}

export interface ApprovalInfo {
  risk: string;
  tone: 'rose' | 'amber';
  requestedBy: Exclude<ActorName, 'All'>;
  waiting: string;
  reason: string;
  requestId?: string | null;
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
  lastHeartbeatAt?: string | null;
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
  checks?: string;
  reviewEvidence?: Record<string, string>;
  approval: ApprovalInfo | null;
  criteria: TaskCriterion[];
  diffSnippet: DiffLine[];
  verdicts: TaskVerdict[];
  audit: AuditEntry[];
  hasReport?: boolean;
  screenshotPaths?: string[];
  evidencePaths?: string[];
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
  { id: 'projects', label: 'Projects' },
  { id: 'health', label: 'All Tasks' },
] as const;
