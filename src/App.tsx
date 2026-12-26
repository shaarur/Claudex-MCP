import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  NAV_SECTIONS,
  type ActivityEvent,
  type ActorName,
  type ChartRange,
  type HealthFilter,
  type ProjectRecord,
  type SortDir,
  type SortKey,
  type TaskRecord,
  type TaskStatus,
} from './data/dashboardData';
import { mapQueuePayload, type QueueApiPayload } from './data/fromQueue';
import {
  computeOverviewMetrics,
  scopeEvents,
  scopeProjects,
  scopeTasks,
  tickTaskLeases,
} from './utils/dashboard';
import { Topbar } from './components/Topbar';
import { Sidebar } from './components/Sidebar';
import { OverviewSection } from './components/OverviewSection';
import { AnalyticsSection } from './components/AnalyticsSection';
import { ApprovalsSection } from './components/ApprovalsSection';
import { HealthTable } from './components/HealthTable';
import { ActivityTimeline } from './components/ActivityTimeline';
import { ReviewHistory } from './components/ReviewHistory';
import { ProjectsGrid } from './components/ProjectsGrid';
import { InspectorDrawer } from './components/InspectorDrawer';
import { CommandPalette } from './components/CommandPalette';
import { HelpModal } from './components/HelpModal';
import { PhoneAccessModal } from './components/PhoneAccessModal';
import { ToastStack, type ToastMessage } from './components/ToastStack';

const REFRESH_INTERVAL = 15;

export default function App() {
  const [projects, setProjects] = useState<ProjectRecord[]>([]);
  const [tasks, setTasks] = useState<TaskRecord[]>([]);
  const [events, setEvents] = useState<ActivityEvent[]>([]);
  const [queueStatus, setQueueStatus] = useState<'loading' | 'live' | 'empty' | 'error'>('loading');
  const [queueNotice, setQueueNotice] = useState<string | null>(null);

  const [scope, setScope] = useState<string>('ALL');
  const [range, setRange] = useState<ChartRange>('daily');
  const [showPassSeries, setShowPassSeries] = useState(true);
  const [healthFilter, setHealthFilter] = useState<HealthFilter>('all');
  const [healthSearch, setHealthSearch] = useState('');
  const [sortKey, setSortKey] = useState<SortKey>('id');
  const [sortDir, setSortDir] = useState<SortDir>('desc');
  const [actorFilter, setActorFilter] = useState<ActorName>('All');

  const [paused, setPaused] = useState(false);
  const [isInteracting, setIsInteracting] = useState(false);
  const [refreshRemaining, setRefreshRemaining] = useState(REFRESH_INTERVAL);
  const [spinning, setSpinning] = useState(false);
  const [updatedTs, setUpdatedTs] = useState<string>('—');

  const [activeSection, setActiveSection] = useState<string>('overview');
  const [showDetails, setShowDetails] = useState(false);
  const [viewMode, setViewMode] = useState<'simple' | 'advanced'>(() =>
    window.localStorage.getItem('claudex-view-mode') === 'advanced' ? 'advanced' : 'simple');
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [phoneOpen, setPhoneOpen] = useState(false);
  const appVersion = __APP_VERSION__;
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  useEffect(() => { window.localStorage.setItem('claudex-view-mode', viewMode); }, [viewMode]);
  const toastCounter = useRef(0);
  const fetchInFlight = useRef(false);
  const interactionTimer = useRef<number | null>(null);

  const pushToast = useCallback((text: string) => {
    const id = ++toastCounter.current;
    setToasts((prev) => [...prev, { id, text }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((item) => item.id !== id));
    }, 2500);
  }, []);

  const copyToClipboard = useCallback(
    (text: string, message: string) => {
      if (navigator.clipboard?.writeText) {
        navigator.clipboard.writeText(text).then(
          () => pushToast(message),
          () => {
            const ta = document.createElement('textarea');
            ta.value = text;
            ta.style.position = 'fixed';
            ta.style.opacity = '0';
            document.body.appendChild(ta);
            ta.select();
            try {
              document.execCommand('copy');
              pushToast(message);
            } catch {
              pushToast('Copy failed — select manually');
            }
            ta.remove();
          },
        );
      } else {
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        try {
          document.execCommand('copy');
          pushToast(message);
        } catch {
          pushToast('Copy failed — select manually');
        }
        ta.remove();
      }
    },
    [pushToast],
  );

  const markInteracting = useCallback(() => {
    setIsInteracting(true);
    if (interactionTimer.current !== null) {
      window.clearTimeout(interactionTimer.current);
    }
    interactionTimer.current = window.setTimeout(() => {
      setIsInteracting(false);
      interactionTimer.current = null;
    }, 1500);
  }, []);

  useEffect(() => {
    return () => {
      if (interactionTimer.current !== null) {
        window.clearTimeout(interactionTimer.current);
      }
    };
  }, []);

  const fetchQueueSnapshot = useCallback(
    async (manual: boolean, retryWithToken = false) => {
      if (fetchInFlight.current) return;
      fetchInFlight.current = true;
      setSpinning(true);
      try {
        const token = localStorage.getItem('claudexToken');
        const res = await fetch('/api/queue', {
          method: 'GET',
          headers: {
            Accept: 'application/json',
            ...(token ? { 'X-Dashboard-Token': token } : {}),
          },
          cache: 'no-store',
        });
        if (res.status === 403 && !retryWithToken) {
          const body = (await res.json()) as { error?: string };
          if (body.error === 'Dashboard token required') {
            const entered = window.prompt(
              'Dashboard token required (shown by `python service.py start` on the PC):',
            );
            if (entered) {
              localStorage.setItem('claudexToken', entered.trim());
              fetchInFlight.current = false;
              setSpinning(false);
              return fetchQueueSnapshot(manual, true);
            }
          }
        }
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        const payload = (await res.json()) as QueueApiPayload;
        const mapped = mapQueuePayload(payload, Date.now());
        setProjects(mapped.projects);
        setTasks(mapped.tasks);
        setEvents(mapped.events);
        setUpdatedTs(new Date().toTimeString().slice(0, 8));

        if (!mapped.queueDirExists) {
          setQueueStatus('empty');
          setQueueNotice(mapped.message || 'Queue directory not found yet.');
        } else if (mapped.projects.length === 0 && mapped.tasks.length === 0) {
          setQueueStatus('empty');
          setQueueNotice(mapped.message || 'No project queues found yet.');
        } else {
          setQueueStatus('live');
          setQueueNotice(
            mapped.errors.length > 0 ? mapped.errors.join(' · ') : null,
          );
        }

        // Preserve selectedTaskId if it still exists; otherwise leave it open only if present
        if (manual) {
          pushToast('Queue snapshot refreshed');
        }
      } catch {
        setQueueStatus('error');
        setQueueNotice(
          'Live queue endpoint (/api/queue) is unreachable. Start dashboard.py to load queue data.',
        );
        if (manual) {
          pushToast('Unable to reach /api/queue');
        }
      } finally {
        fetchInFlight.current = false;
        window.setTimeout(() => setSpinning(false), 540);
      }
    },
    [pushToast],
  );

  const sendOwnerDecision = useCallback(async (task: TaskRecord, approve: boolean, note: string) => {
    const dashboardToken = localStorage.getItem('claudexToken');
    const auth: Record<string, string> = dashboardToken ? { 'X-Dashboard-Token': dashboardToken } : {};
    const sessionResponse = await fetch('/api/owner-session', { headers: auth, cache: 'no-store' });
    if (!sessionResponse.ok) throw new Error('Could not open the owner decision session.');
    const session = await sessionResponse.json() as { csrf?: string };
    if (!session.csrf || !task.approval?.requestId) throw new Error('This question needs a refresh.');
    const response = await fetch('/api/owner-decision', {
      method: 'POST',
      headers: { ...auth, 'Content-Type': 'application/json', 'X-Claudex-CSRF': session.csrf },
      body: JSON.stringify({ project: task.project, task: task.id, requestId: task.approval.requestId,
        choice: approve ? 'approve' : 'reject', note }),
    });
    if (!response.ok) {
      const result = await response.json() as { error?: string };
      throw new Error(result.error || 'Could not save the decision.');
    }
    const saved = await response.json() as { planRecorded?: boolean };
    pushToast(saved.planRecorded === false ? 'Decision saved to task; project plan needs syncing'
      : approve ? 'Owner approved this request' : 'Owner rejected this request');
    await fetchQueueSnapshot(false);
  }, [fetchQueueSnapshot, pushToast]);

  // Initial load from /api/queue
  useEffect(() => {
    void fetchQueueSnapshot(false);
  }, [fetchQueueSnapshot]);

  // Keep scope valid if a project disappears
  useEffect(() => {
    if (scope !== 'ALL' && projects.length > 0 && !projects.some((p) => p.id === scope)) {
      setScope('ALL');
    }
  }, [projects, scope]);

  const hasOverlay = selectedTaskId !== null || paletteOpen || helpOpen || phoneOpen;
  const autoRefreshPaused = paused || hasOverlay || isInteracting || healthSearch.trim().length > 0;

  // 1-second timer computing real lease TTLs from lease_until and auto-refresh countdown
  const pausedRef = useRef(autoRefreshPaused);
  pausedRef.current = autoRefreshPaused;

  useEffect(() => {
    const id = window.setInterval(() => {
      setTasks((prev) => tickTaskLeases(prev, Date.now()));
      if (pausedRef.current) return;
      setRefreshRemaining((prev) => {
        if (prev <= 1) {
          void fetchQueueSnapshot(false);
          return REFRESH_INTERVAL;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(id);
  }, [fetchQueueSnapshot]);

  // Global keyboard shortcuts
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const isInput =
        target?.tagName === 'INPUT' ||
        target?.tagName === 'TEXTAREA' ||
        target?.tagName === 'SELECT';

      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setSelectedTaskId(null);
        setHelpOpen(false);
        setPaletteOpen(true);
      } else if (e.key === 'Escape') {
        setSelectedTaskId(null);
        setPaletteOpen(false);
        setHelpOpen(false);
        setPhoneOpen(false);
      } else if (e.key === '/' && !isInput) {
        e.preventDefault();
        setSelectedTaskId(null);
        setHelpOpen(false);
        setPaletteOpen(true);
      } else if (e.key === '?' && !isInput) {
        setSelectedTaskId(null);
        setPaletteOpen(false);
        setHelpOpen(true);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  // Scroll-spy for active sidebar nav item
  useEffect(() => {
    if (!('IntersectionObserver' in window)) return;
    const sectionEls = NAV_SECTIONS.map((s) => document.getElementById(s.id)).filter(
      (el): el is HTMLElement => el !== null,
    );
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            setActiveSection(entry.target.id);
          }
        });
      },
      { rootMargin: '-22% 0px -62% 0px' },
    );
    sectionEls.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);

  const projectLabels = useMemo(() => {
    const map: Record<string, string> = {};
    projects.forEach((p) => {
      map[p.id] = p.name;
    });
    return map;
  }, [projects]);

  const scopedTaskList = useMemo(() => scopeTasks(tasks, scope), [tasks, scope]);
  const scopedProjectList = useMemo(() => scopeProjects(projects, scope), [projects, scope]);
  const scopedEventList = useMemo(
    () => scopeEvents(events, scope, actorFilter),
    [events, scope, actorFilter],
  );
  const metrics = useMemo(
    () => computeOverviewMetrics(scopedTaskList, scopedProjectList),
    [scopedTaskList, scopedProjectList],
  );
  const pendingApprovals = useMemo(
    () => scopedTaskList.filter((t) => t.status === 'PENDING_APPROVAL'),
    [scopedTaskList],
  );
  const selectedTask = useMemo(
    () => tasks.find((t) => t.id === selectedTaskId) ?? null,
    [tasks, selectedTaskId],
  );

  const jumpToSection = useCallback((sectionId: string) => {
    setActiveSection(sectionId);
    if (!['overview', 'projects'].includes(sectionId)) setShowDetails(true);
    window.setTimeout(() => document.getElementById(sectionId)?.scrollIntoView({ behavior: 'smooth' }), 0);
  }, []);

  const handleFilterJump = useCallback(
    (filter: HealthFilter | TaskStatus) => {
      setHealthFilter(filter);
      jumpToSection('health');
    },
    [jumpToSection],
  );

  const handleSortChange = useCallback(
    (key: SortKey) => {
      markInteracting();
      if (sortKey === key) {
        setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
      } else {
        setSortKey(key);
        setSortDir('asc');
      }
    },
    [markInteracting, sortKey],
  );

  const handleToggleRepoScope = useCallback(
    (repoId: string) => {
      setScope((prev) => {
        const next = prev === repoId ? 'ALL' : repoId;
        const label = projectLabels[repoId] ?? repoId;
        pushToast(next === 'ALL' ? 'Showing all repositories' : `Scoped dashboard to ${label}`);
        return next;
      });
    },
    [projectLabels, pushToast],
  );

  const closeAllOverlays = () => {
    setSelectedTaskId(null);
    setPaletteOpen(false);
    setHelpOpen(false);
  };

  return (
    <div
      className="min-h-screen text-ink"
      onPointerDownCapture={markInteracting}
    >
      <Topbar
        projects={projects}
        scope={scope}
        version={appVersion}
        onScopeChange={(nextScope) => {
          setScope(nextScope);
          const label = nextScope === 'ALL' ? null : (projectLabels[nextScope] ?? nextScope);
          pushToast(
            label ? `Scoped dashboard to ${label}` : 'Showing all repositories',
          );
        }}
        refreshRemaining={refreshRemaining}
        refreshInterval={REFRESH_INTERVAL}
        paused={autoRefreshPaused}
        onTogglePause={() => {
          setPaused((prev) => {
            const next = !prev;
            if (!next) setRefreshRemaining(REFRESH_INTERVAL);
            return next;
          });
        }}
        onRefreshNow={() => {
          setRefreshRemaining(REFRESH_INTERVAL);
          void fetchQueueSnapshot(true);
        }}
        spinning={spinning}
        pendingOwnerCount={metrics.pendingOwner}
        onOpenPalette={() => {
          setSelectedTaskId(null);
          setHelpOpen(false);
          setPaletteOpen(true);
        }}
        onJumpToApprovals={() => jumpToSection('approvals')}
        onOpenPhone={() => {
          setSelectedTaskId(null);
          setPaletteOpen(false);
          setHelpOpen(false);
          setPhoneOpen(true);
        }}
      />

      <div className="grid grid-cols-1 md:grid-cols-[64px_minmax(0,1fr)] min-h-[calc(100vh-4rem)]">
        <Sidebar
          activeSection={activeSection}
          onSelectSection={jumpToSection}
          onOpenHelp={() => {
            setSelectedTaskId(null);
            setPaletteOpen(false);
            setHelpOpen(true);
          }}
        />

        <main className="mx-auto flex w-full max-w-[1500px] min-w-0 flex-col gap-5 px-4 pb-24 pt-6 sm:px-6 md:pb-14 lg:px-7">
          <div id="overview" className="scroll-mt-20 flex flex-wrap items-end justify-between gap-4 pb-1">
            <div>
              <h1 className="text-[28px] font-bold leading-tight sm:text-[32px]">
                <span className="mr-0.5 text-mint">Claudex</span> Dashboard
              </h1>
              <p className="mt-1 text-xs text-muted">Live project progress</p>
            </div>
            <div className="font-mono text-[11.5px] text-muted tabular-nums">
              Updated: <strong className="text-ink-soft">{updatedTs}</strong>
              {autoRefreshPaused && <span> · Refresh paused</span>}
            </div>
          </div>

          <div className="flex items-center justify-between gap-3 rounded-xl border border-line bg-surface px-4 py-3">
            <span className="text-xs text-ink-soft">Dashboard view</span>
            <div role="group" aria-label="Dashboard detail level" className="inline-flex rounded-lg border border-line-strong bg-bg p-1">
              {(['simple', 'advanced'] as const).map((mode) => (
                <button key={mode} type="button" aria-pressed={viewMode === mode}
                  onClick={() => setViewMode(mode)}
                  className={`rounded-md px-3 py-1.5 text-xs font-semibold capitalize focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mint ${viewMode === mode ? 'bg-mint/15 text-mint' : 'text-muted hover:text-ink'}`}>
                  {mode}
                </button>
              ))}
            </div>
          </div>

          {queueNotice && (
            <div
              role="status"
              className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-2.5 text-xs ${
                queueStatus === 'error'
                  ? 'border-amber/35 bg-amber/10 text-[#fde047]'
                  : 'border-line-strong bg-white/[0.03] text-ink-soft'
              }`}
            >
              <span>{queueNotice}</span>
              <button
                type="button"
                onClick={() => {
                  setRefreshRemaining(REFRESH_INTERVAL);
                  void fetchQueueSnapshot(true);
                }}
                className="rounded-lg border border-line-strong bg-surface-elevated px-2.5 py-1 font-semibold text-ink hover:border-mint/50 hover:text-mint cursor-pointer"
              >
                Retry
              </button>
            </div>
          )}

          {pendingApprovals.length > 0 && <section aria-label="Owner decisions needed"
            className="rounded-xl border border-amber/40 bg-amber/10 px-4 py-3 text-sm text-ink">
            <strong>{pendingApprovals.length} decision{pendingApprovals.length === 1 ? '' : 's'} needed from you</strong>
            <div className="mt-2 flex flex-wrap gap-2">{pendingApprovals.map((task) =>
              <button key={task.id} type="button" onClick={() => jumpToSection('approvals')}
                className="rounded-lg border border-amber/35 px-3 py-1.5 text-left text-xs text-amber hover:bg-amber/10">
                {task.title}
              </button>)}</div>
          </section>}

          <OverviewSection
            metrics={metrics}
            advanced={viewMode === 'advanced'}
            onJumpSection={jumpToSection}
            onFilterJump={handleFilterJump}
          />

          <ProjectsGrid
            projects={projects}
            allTasks={tasks}
            activeScope={scope}
            onToggleScope={(repoId) => {
              handleToggleRepoScope(repoId);
              jumpToSection('health');
            }}
            onInspect={setSelectedTaskId}
          />

          {pendingApprovals.length > 0 && (
            <ApprovalsSection approvals={pendingApprovals} onInspect={setSelectedTaskId} onDecision={sendOwnerDecision} />
          )}

          {viewMode === 'advanced' && <section id="details" className="scroll-mt-20">
            <button
              type="button"
              aria-expanded={showDetails}
              onClick={() => setShowDetails((open) => !open)}
              className="flex w-full items-center justify-between rounded-2xl border border-line-strong bg-surface px-5 py-4 text-left text-sm font-semibold text-ink hover:border-line-teal"
            >
              <span>More details</span>
              <span className="text-xs font-normal text-muted">{showDetails ? 'Hide' : 'Show'} tasks, reviews and activity</span>
            </button>
            {showDetails && (
              <div className="mt-5 flex flex-col gap-5">
                <AnalyticsSection
                  tasks={scopedTaskList}
                  range={range}
                  onRangeChange={setRange}
                  showPassSeries={showPassSeries}
                  onTogglePassSeries={() => setShowPassSeries((prev) => !prev)}
                  onFilterByStatus={handleFilterJump}
                />
                <HealthTable
                  tasks={scopedTaskList}
                  filter={healthFilter}
                  onFilterChange={setHealthFilter}
                  search={healthSearch}
                  onSearchChange={setHealthSearch}
                  sortKey={sortKey}
                  sortDir={sortDir}
                  onSortChange={handleSortChange}
                  onInspect={setSelectedTaskId}
                  projectLabels={projectLabels}
                />
                <div className="grid grid-cols-1 gap-5 min-w-0 xl:grid-cols-2">
                  <ActivityTimeline
                    events={scopedEventList}
                    actorFilter={actorFilter}
                    onActorFilterChange={setActorFilter}
                    onInspect={setSelectedTaskId}
                  />
                  <ReviewHistory tasks={scopedTaskList} onInspect={setSelectedTaskId} />
                </div>
              </div>
            )}
          </section>}

          <footer className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-4 text-[11.5px] text-muted">
            <span>Claudex Operations Console · Live project status and owner decisions.</span>
          </footer>
        </main>
      </div>

      {/* Shared backdrop for overlays */}
      <div
        onClick={closeAllOverlays}
        aria-hidden="true"
        className={`fixed inset-0 z-40 bg-[#030709]/75 transition-opacity duration-200 ${
          hasOverlay ? 'opacity-100 pointer-events-auto' : 'opacity-0 pointer-events-none'
        }`}
      />

      <InspectorDrawer
        task={selectedTask}
        advanced={viewMode === 'advanced'}
        onClose={() => setSelectedTaskId(null)}
        onCopy={copyToClipboard}
      />

      <CommandPalette
        open={paletteOpen}
        tasks={tasks}
        projects={projects}
        onClose={() => setPaletteOpen(false)}
        onSelectTask={setSelectedTaskId}
        onSelectRepo={(repoId) => {
          setScope(repoId);
          const label = projectLabels[repoId] ?? repoId;
          pushToast(`Scoped dashboard to ${label}`);
        }}
        onSelectSection={jumpToSection}
      />

      <HelpModal open={helpOpen} onClose={() => setHelpOpen(false)} />
      <PhoneAccessModal open={phoneOpen} onClose={() => setPhoneOpen(false)} />

      <ToastStack toasts={toasts} />
    </div>
  );
}
