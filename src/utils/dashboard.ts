import {
  CHART_BUCKETS,
  DELIVERY_META,
  STATUS_META,
  STATUS_ORDER,
  type ActivityEvent,
  type ActorName,
  type ChartPoint,
  type ChartRange,
  type HealthFilter,
  type ProjectRecord,
  type SortDir,
  type SortKey,
  type TaskRecord,
  type TaskStatus,
} from '../data/dashboardData';

export function formatTTL(sec: number): string {
  if (sec <= 0) return '0s';
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return m > 0 ? `${m}m ${String(s).padStart(2, '0')}s` : `${s}s`;
}

export function formatLeaseTTL(task: Pick<TaskRecord, 'leaseHolder' | 'leaseTtlKnown' | 'ttlSec'>): string {
  if (!task.leaseHolder) return '—';
  if (task.leaseTtlKnown === false) return 'unknown';
  return formatTTL(task.ttlSec);
}

export function isLeaseActive(task: Pick<TaskRecord, 'leaseHolder' | 'leaseTtlKnown' | 'ttlSec'>): boolean {
  if (!task.leaseHolder) return false;
  if (task.leaseTtlKnown === false) return true;
  return task.ttlSec > 0;
}

export function scopeTasks(tasks: TaskRecord[], scope: string): TaskRecord[] {
  return scope === 'ALL' ? tasks : tasks.filter((t) => t.project === scope);
}

export function scopeProjects(projects: ProjectRecord[], scope: string): ProjectRecord[] {
  return scope === 'ALL' ? projects : projects.filter((p) => p.id === scope);
}

export function scopeEvents(
  events: ActivityEvent[],
  scope: string,
  actorFilter: ActorName = 'All',
): ActivityEvent[] {
  return events.filter((e) => {
    if (scope !== 'ALL' && e.project !== scope) return false;
    if (actorFilter !== 'All' && e.actor !== actorFilter) return false;
    return true;
  });
}

export interface OverviewMetrics {
  projectCount: number;
  planLockedCount: number;
  inProgress: number;
  awaitingReview: number;
  pendingOwner: number;
  passedCount: number;
  totalTasks: number;
  completionRate: number;
  activeLeases: number;
  workerLeases: number;
  reviewerLeases: number;
  earliestTTL: string;
  hasExpiringSoonLease: boolean;
  pendingDelivery: number;
  deadLetters: number;
}

export function computeOverviewMetrics(
  tasks: TaskRecord[],
  projects: ProjectRecord[],
): OverviewMetrics {
  const activeLeaseRows = tasks.filter((t) => isLeaseActive(t));
  const knownLeaseRows = activeLeaseRows.filter((t) => t.leaseTtlKnown !== false && t.ttlSec > 0);
  const workerLeases = activeLeaseRows.filter((t) => t.leaseHolder === 'Worker').length;
  const reviewerLeases = activeLeaseRows.filter((t) => t.leaseHolder === 'Reviewer').length;
  const earliestSec = knownLeaseRows.length
    ? Math.min(...knownLeaseRows.map((t) => t.ttlSec))
    : 0;

  const passedCount = tasks.filter((t) => t.status === 'PASS').length;
  const totalTasks = tasks.length;

  let earliestTTL = '—';
  if (knownLeaseRows.length > 0) {
    earliestTTL = formatTTL(earliestSec);
  } else if (activeLeaseRows.length > 0) {
    earliestTTL = 'unknown';
  }

  return {
    projectCount: projects.length,
    planLockedCount: projects.filter((p) => p.binding === 'Plan Locked').length,
    inProgress: tasks.filter((t) => t.status === 'IN_PROGRESS').length,
    awaitingReview: tasks.filter((t) => t.status === 'AWAITING_REVIEW').length,
    pendingOwner: tasks.filter((t) => t.status === 'PENDING_APPROVAL').length,
    passedCount,
    totalTasks,
    completionRate: totalTasks > 0 ? Math.round((passedCount / totalTasks) * 100) : 0,
    activeLeases: activeLeaseRows.length,
    workerLeases,
    reviewerLeases,
    earliestTTL,
    hasExpiringSoonLease: knownLeaseRows.some((t) => t.ttlSec < 60),
    pendingDelivery: tasks.filter((t) => t.delivery === 'QUEUED' || t.delivery === 'RETRYING')
      .length,
    deadLetters: tasks.filter((t) => t.delivery === 'DEAD_LETTER').length,
  };
}

export function filterAndSortHealthTasks(
  tasks: TaskRecord[],
  filter: HealthFilter,
  search: string,
  sortKey: SortKey,
  sortDir: SortDir,
): TaskRecord[] {
  const query = search.trim().toLowerCase();
  const filtered = tasks.filter((t) => {
    if (filter === 'leased' && !isLeaseActive(t)) return false;
    if (filter === 'pending' && t.delivery !== 'QUEUED' && t.delivery !== 'RETRYING') return false;
    if (filter === 'failed' && t.delivery !== 'RETRYING' && t.delivery !== 'DEAD_LETTER') {
      return false;
    }
    if (filter in STATUS_META && t.status !== filter) return false;

    if (query) {
      const statusLabel = STATUS_META[t.status].label;
      const deliveryLabel = DELIVERY_META[t.delivery].label;
      const hay = `${t.id} ${t.project} ${t.title} ${statusLabel} ${t.leaseHolder ?? ''} ${deliveryLabel} ${t.deliveryNote}`.toLowerCase();
      if (!hay.includes(query)) return false;
    }
    return true;
  });

  const dir = sortDir === 'asc' ? 1 : -1;
  return [...filtered].sort((a, b) => {
    if (sortKey === 'ttl') {
      return (a.ttlSec - b.ttlSec) * dir;
    }
    if (sortKey === 'id') {
      return a.id.localeCompare(b.id) * dir;
    }
    return String(a[sortKey] ?? '').localeCompare(String(b[sortKey] ?? '')) * dir;
  });
}

export interface StatusBreakdownItem {
  key: TaskStatus;
  label: string;
  color: string;
  count: number;
  pct: number;
}

export function computeStatusBreakdown(tasks: TaskRecord[]): StatusBreakdownItem[] {
  const total = tasks.length;
  return STATUS_ORDER.map((key) => {
    const count = tasks.filter((t) => t.status === key).length;
    return {
      key,
      label: STATUS_META[key].label,
      color: STATUS_META[key].color,
      count,
      pct: total > 0 ? Math.round((count / total) * 100) : 0,
    };
  });
}

export function buildReviewChartSeries(tasks: TaskRecord[], range: ChartRange): ChartPoint[] {
  const buckets = CHART_BUCKETS[range];
  const counts = new Map<string, { reports: number; pass: number }>();
  buckets.forEach((lbl) => counts.set(lbl, { reports: 0, pass: 0 }));

  tasks.forEach((task) => {
    task.verdicts.forEach((v) => {
      const key =
        range === 'daily' ? v.hourBucket : range === 'weekly' ? v.dayBucket : v.weekBucket;
      const entry = counts.get(key);
      if (entry) {
        entry.reports += 1;
        if (v.verdict === 'PASS') entry.pass += 1;
      }
    });
  });

  return buckets.map((lbl) => {
    const entry = counts.get(lbl) ?? { reports: 0, pass: 0 };
    return { lbl, reports: entry.reports, pass: entry.pass };
  });
}

export function computeChartTotals(points: ChartPoint[]): {
  totalReports: number;
  totalPass: number;
  passRate: number;
} {
  const totalReports = points.reduce((acc, p) => acc + p.reports, 0);
  const totalPass = points.reduce((acc, p) => acc + p.pass, 0);
  return {
    totalReports,
    totalPass,
    passRate: totalReports > 0 ? Math.round((totalPass / totalReports) * 100) : 0,
  };
}

export function buildSmoothSplinePath(coords: { x: number; y: number }[]): string {
  if (coords.length === 0) return '';
  let d = `M ${coords[0].x.toFixed(1)},${coords[0].y.toFixed(1)}`;
  for (let i = 1; i < coords.length; i++) {
    const p0 = coords[i - 1];
    const p1 = coords[i];
    const cx = (p0.x + p1.x) / 2;
    d += ` C ${cx.toFixed(1)},${p0.y.toFixed(1)} ${cx.toFixed(1)},${p1.y.toFixed(1)} ${p1.x.toFixed(1)},${p1.y.toFixed(1)}`;
  }
  return d;
}

export interface ReviewHistoryRow {
  key: string;
  task: TaskRecord;
  verdict: 'PASS' | 'REWORK' | 'BLOCKED';
  run: string;
  time: string;
  add: number;
  del: number;
  note: string;
  addPct: number;
}

export function flattenReviewHistory(tasks: TaskRecord[]): ReviewHistoryRow[] {
  const rows: ReviewHistoryRow[] = [];
  tasks.forEach((task) => {
    task.verdicts.forEach((v, idx) => {
      const total = Math.max(1, v.add + v.del);
      rows.push({
        key: `${task.id}-${v.run}-${idx}`,
        task,
        verdict: v.verdict,
        run: v.run,
        time: v.time,
        add: v.add,
        del: v.del,
        note: v.note,
        addPct: Math.round((v.add / total) * 100),
      });
    });
  });
  return rows;
}

export function tickTaskLeases(tasks: TaskRecord[], nowMs: number = Date.now()): TaskRecord[] {
  return tasks.map((t) => {
    if (!t.leaseHolder) return t;
    if (t.leaseUntil) {
      const targetMs = Date.parse(t.leaseUntil);
      if (Number.isFinite(targetMs)) {
        const remaining = Math.max(0, Math.floor((targetMs - nowMs) / 1000));
        if (remaining === t.ttlSec && t.leaseTtlKnown === true) return t;
        return {
          ...t,
          leaseTtlKnown: true,
          ttlSec: remaining,
        };
      }
      if (/^\d+(\.\d+)?$/.test(t.leaseUntil.trim())) {
        const rawNum = Number(t.leaseUntil.trim());
        if (Number.isFinite(rawNum) && rawNum > 0) {
          const epochMs = rawNum < 10_000_000_000 ? rawNum * 1000 : rawNum;
          const remaining = Math.max(0, Math.floor((epochMs - nowMs) / 1000));
          return { ...t, leaseTtlKnown: true, ttlSec: remaining };
        }
      }
      return { ...t, leaseTtlKnown: false, ttlSec: 0 };
    }
    if (t.leaseTtlKnown === false || t.ttlSec <= 0) {
      return t;
    }
    // Decrement without wrapping or inventing renewals
    return {
      ...t,
      ttlSec: Math.max(0, t.ttlSec - 1),
    };
  });
}

export interface PaletteItem {
  id: string;
  group: 'Tasks' | 'Repositories' | 'Sections';
  label: string;
  sublabel: string;
  taskId?: string;
  repoId?: string;
  sectionId?: string;
  status?: TaskStatus;
}

export function searchPaletteItems(
  query: string,
  tasks: TaskRecord[],
  projects: ProjectRecord[],
  sections: ReadonlyArray<{ id: string; label: string }>,
): PaletteItem[] {
  const q = query.trim().toLowerCase();
  const matchedTasks: PaletteItem[] = tasks
    .filter((t) => {
      if (!q) return true;
      const statusLabel = STATUS_META[t.status].label;
      return `${t.id} ${t.title} ${t.project} ${statusLabel}`.toLowerCase().includes(q);
    })
    .slice(0, 6)
    .map((t) => ({
      id: `task-${t.id}`,
      group: 'Tasks',
      label: t.title,
      sublabel: t.id,
      taskId: t.id,
      status: t.status,
    }));

  const matchedRepos: PaletteItem[] = projects
    .filter(
      (p) => !q || `${p.name} ${p.description} ${p.branch} ${p.binding}`.toLowerCase().includes(q),
    )
    .map((p) => ({
      id: `repo-${p.id}`,
      group: 'Repositories',
      label: p.name,
      sublabel: p.branch,
      repoId: p.id,
    }));

  const matchedSections: PaletteItem[] = sections
    .filter((s) => !q || s.label.toLowerCase().includes(q))
    .map((s) => ({
      id: `sec-${s.id}`,
      group: 'Sections',
      label: s.label,
      sublabel: `#${s.id}`,
      sectionId: s.id,
    }));

  return [...matchedTasks, ...matchedRepos, ...matchedSections];
}
