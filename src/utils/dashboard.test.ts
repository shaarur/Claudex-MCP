import { describe, expect, test } from 'vitest';
import { NAV_SECTIONS } from '../data/dashboardData';
import { INITIAL_TASKS, PROJECTS, EVENTS } from './dashboard.fixtures';
import {
  deriveProjectName,
  mapDeliveryStatus,
  mapQueuePayload,
  mapQueueStatus,
} from '../data/fromQueue';
import {
  buildReviewChartSeries,
  buildSmoothSplinePath,
  computeChartTotals,
  computeOverviewMetrics,
  computeStatusBreakdown,
  filterAndSortHealthTasks,
  flattenReviewHistory,
  formatLeaseTTL,
  formatTTL,
  scopeEvents,
  scopeProjects,
  scopeTasks,
  searchPaletteItems,
  tickTaskLeases,
} from './dashboard';

describe('dashboard utilities', () => {
  test('formatTTL formats zero, seconds, and minutes cleanly', () => {
    expect(formatTTL(0)).toBe('0s');
    expect(formatTTL(-5)).toBe('0s');
    expect(formatTTL(49)).toBe('49s');
    expect(formatTTL(65)).toBe('1m 05s');
    expect(formatTTL(274)).toBe('4m 34s');
  });

  test('formatLeaseTTL shows unknown when a lease lacks lease_until', () => {
    expect(formatLeaseTTL({ leaseHolder: null, leaseTtlKnown: false, ttlSec: 0 })).toBe('—');
    expect(formatLeaseTTL({ leaseHolder: 'Worker', leaseTtlKnown: false, ttlSec: 0 })).toBe('unknown');
    expect(formatLeaseTTL({ leaseHolder: 'Worker', leaseTtlKnown: true, ttlSec: 125 })).toBe('2m 05s');
  });

  test('scoping filters tasks, projects, and events accurately', () => {
    const billingTasks = scopeTasks(INITIAL_TASKS, 'billing-api');
    expect(billingTasks.length).toBe(4);
    expect(billingTasks.every((t) => t.project === 'billing-api')).toBe(true);

    const billingProjects = scopeProjects(PROJECTS, 'billing-api');
    expect(billingProjects.length).toBe(1);
    expect(billingProjects[0].name).toBe('billing-api');

    const reviewerEvents = scopeEvents(EVENTS, 'claudex-core', 'Reviewer');
    expect(reviewerEvents.length).toBeGreaterThan(0);
    expect(
      reviewerEvents.every((e) => e.project === 'claudex-core' && e.actor === 'Reviewer'),
    ).toBe(true);
  });

  test('computeOverviewMetrics calculates live queue counts and earliest TTL', () => {
    const metrics = computeOverviewMetrics(INITIAL_TASKS, PROJECTS);
    expect(metrics.projectCount).toBe(4);
    expect(metrics.planLockedCount).toBe(3);
    expect(metrics.inProgress).toBe(2);
    expect(metrics.awaitingReview).toBe(2);
    expect(metrics.pendingOwner).toBe(2);
    expect(metrics.passedCount).toBe(5);
    expect(metrics.totalTasks).toBe(13);
    expect(metrics.completionRate).toBe(38);
    expect(metrics.activeLeases).toBe(3);
    expect(metrics.workerLeases).toBe(2);
    expect(metrics.reviewerLeases).toBe(1);
    expect(metrics.earliestTTL).toBe('49s');
    expect(metrics.hasExpiringSoonLease).toBe(true);
    expect(metrics.pendingDelivery).toBe(3);
    expect(metrics.deadLetters).toBe(1);

    const unknownOnly = computeOverviewMetrics(
      [
        {
          ...INITIAL_TASKS[0],
          leaseHolder: 'Worker',
          leaseTtlKnown: false,
          ttlSec: 0,
        },
      ],
      PROJECTS,
    );
    expect(unknownOnly.activeLeases).toBe(1);
    expect(unknownOnly.earliestTTL).toBe('unknown');
  });

  test('filterAndSortHealthTasks handles filter modes, plain-English search, and TTL sort', () => {
    const leased = filterAndSortHealthTasks(INITIAL_TASKS, 'leased', '', 'ttl', 'asc');
    expect(leased.map((t) => t.id)).toEqual(['T-102', 'T-103', 'T-104']);

    const failed = filterAndSortHealthTasks(INITIAL_TASKS, 'failed', '', 'id', 'desc');
    expect(failed.map((t) => t.id)).toEqual(['T-098', 'T-097']);

    const searched = filterAndSortHealthTasks(INITIAL_TASKS, 'all', 'failed', 'id', 'desc');
    expect(searched.map((t) => t.id)).toEqual(['T-102', 'T-097']);
  });

  test('computeStatusBreakdown sums to total tasks', () => {
    const breakdown = computeStatusBreakdown(INITIAL_TASKS);
    const sum = breakdown.reduce((acc, s) => acc + s.count, 0);
    expect(sum).toBe(INITIAL_TASKS.length);
    expect(breakdown.find((s) => s.key === 'PASS')?.count).toBe(5);
  });

  test('buildReviewChartSeries matches recorded review history exactly across ranges', () => {
    const expectedRows = flattenReviewHistory(INITIAL_TASKS);
    const expectedPass = expectedRows.filter((r) => r.verdict === 'PASS').length;

    (['daily', 'weekly', 'monthly'] as const).forEach((range) => {
      const pts = buildReviewChartSeries(INITIAL_TASKS, range);
      const totals = computeChartTotals(pts);
      expect(totals.totalReports).toBe(expectedRows.length);
      expect(totals.totalPass).toBe(expectedPass);
      expect(totals.passRate).toBe(Math.round((expectedPass / expectedRows.length) * 100));
    });

    const path = buildSmoothSplinePath([
      { x: 0, y: 10 },
      { x: 100, y: 30 },
    ]);
    expect(path).toBe('M 0.0,10.0 C 50.0,10.0 50.0,30.0 100.0,30.0');
  });

  test('tickTaskLeases derives from real leaseUntil and never wraps expired leases', () => {
    const now = Date.parse('2026-12-22T12:00:00Z');
    const sample = [
      {
        ...INITIAL_TASKS[0],
        leaseUntil: '2026-12-22T12:01:30Z',
        leaseTtlKnown: true,
        ttlSec: 120,
        ttlMax: 420,
      },
      {
        ...INITIAL_TASKS[2],
        leaseUntil: '2026-12-22T11:59:00Z',
        leaseTtlKnown: true,
        ttlSec: 1,
        ttlMax: 300,
      },
      {
        ...INITIAL_TASKS[3],
        leaseHolder: 'Worker' as const,
        leaseUntil: null,
        leaseTtlKnown: false,
        ttlSec: 0,
        ttlMax: 0,
      },
    ];
    const ticked = tickTaskLeases(sample, now);
    expect(ticked[0].ttlSec).toBe(90);
    expect(ticked[1].ttlSec).toBe(0);
    expect(ticked[2].leaseTtlKnown).toBe(false);
    expect(ticked[2].ttlSec).toBe(0);
  });

  test('searchPaletteItems returns grouped matches for plain-English query', () => {
    const results = searchPaletteItems('billing', INITIAL_TASKS, PROJECTS, NAV_SECTIONS);
    expect(results.some((r) => r.group === 'Repositories' && r.repoId === 'billing-api')).toBe(true);
    expect(results.some((r) => r.group === 'Tasks' && r.taskId === 'T-103')).toBe(true);
  });
});

describe('fromQueue mapper', () => {
  test('maps queue statuses accurately including fresh vs rework INSTRUCTION_READY', () => {
    expect(mapQueueStatus('PASSED')).toBe('PASS');
    expect(mapQueueStatus('READY_FOR_REVIEW')).toBe('AWAITING_REVIEW');
    expect(mapQueueStatus('IN_REVIEW')).toBe('AWAITING_REVIEW');
    expect(mapQueueStatus('IN_PROGRESS')).toBe('IN_PROGRESS');
    expect(mapQueueStatus('AWAITING_HUMAN_APPROVAL')).toBe('PENDING_APPROVAL');
    expect(mapQueueStatus('NEEDS_HUMAN')).toBe('BLOCKED');
    expect(mapQueueStatus('INSTRUCTION_READY', { run: 1, verdictCount: 0 })).toBe('PENDING');
    expect(mapQueueStatus('INSTRUCTION_READY', { run: 2, verdictCount: 0 })).toBe('REWORK');
    expect(mapQueueStatus('INSTRUCTION_READY', { isRework: true })).toBe('REWORK');
  });

  test('maps notification outbox statuses cleanly', () => {
    expect(mapDeliveryStatus('completed')).toBe('DELIVERED');
    expect(mapDeliveryStatus('acknowledged')).toBe('DELIVERED');
    expect(mapDeliveryStatus('sending')).toBe('QUEUED');
    expect(mapDeliveryStatus('queued')).toBe('QUEUED');
    expect(mapDeliveryStatus('failed')).toBe('DEAD_LETTER');
    expect(mapDeliveryStatus('unknown')).toBe('UNKNOWN');
  });

  test('derives project names from plan title with hash-prefix fallback', () => {
    expect(deriveProjectName('abcdef1234567890', 'Auth Token Refresh Pipeline')).toBe(
      'Auth Token Refresh Pipeline',
    );
    expect(deriveProjectName('abcdef1234567890', null)).toBe('abcdef12');
  });

  test('maps full queue payload with real lease_until and missing lease fallback', () => {
    const now = Date.parse('2026-12-22T12:00:00Z');
    const mapped = mapQueuePayload(
      {
        generatedAt: '2026-12-22T12:00:00Z',
        source: 'sqlite-ro',
        queueDirExists: true,
        projectCount: 1,
        projects: [
          {
            key: '9f8e7d6c5b4a3210',
            projectName: 'Meko',
            planTitle: 'Secure SQLite Dashboard Integration',
            branch: 'main',
            head: 'abc1234',
            bindingState: 'Plan Locked',
            bindingCode: 'plan-9f8e',
            criteriaLocked: 3,
          },
        ],
        tasks: [
          {
            id: 'Q-1',
            projectKey: '9f8e7d6c5b4a3210',
            title: 'Read queue safely',
            status: 'IN_REVIEW',
            leaseHolder: 'reviewer',
            leaseUntil: '2026-12-22T12:02:00Z',
            lastHeartbeatAt: '2026-12-22T11:59:30Z',
            deliveryStatus: 'acknowledged',
            deliveryAttempts: 1,
            deliveryMaxAttempts: 3,
          },
          {
            id: 'Q-2',
            projectKey: '9f8e7d6c5b4a3210',
            title: 'Fresh instruction',
            status: 'INSTRUCTION_READY',
            leaseHolder: 'worker',
            leaseUntil: null,
            deliveryStatus: 'unknown',
            run: 1,
          },
        ],
        events: [
          {
            id: 'e1',
            projectKey: '9f8e7d6c5b4a3210',
            taskId: 'Q-1',
            actor: 'codex-reviewer',
            eventType: 'review_started',
            message: 'Started read-only review',
            ts: '2026-12-22T11:59:00Z',
          },
        ],
      },
      now,
    );

    expect(mapped.projects[0].name).toBe('Meko');
    expect(mapped.tasks[0].status).toBe('AWAITING_REVIEW');
    expect(mapped.tasks[0].leaseHolder).toBe('Reviewer');
    expect(mapped.tasks[0].ttlSec).toBe(120);
    expect(mapped.tasks[0].leaseTtlKnown).toBe(true);
    expect(mapped.tasks[0].lastHeartbeatAt).toBe('2026-12-22T11:59:30Z');
    expect(mapped.tasks[0].delivery).toBe('DELIVERED');

    expect(mapped.tasks[1].status).toBe('PENDING');
    expect(mapped.tasks[1].leaseTtlKnown).toBe(false);
    expect(mapped.tasks[1].delivery).toBe('UNKNOWN');

    expect(mapped.events[0].actor).toBe('Reviewer');
    expect(mapped.events[0].rel).toBe('1m ago');
  });
});
