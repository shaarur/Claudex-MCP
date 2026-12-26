import type { ProjectRecord, TaskRecord, TaskStatus } from '../data/dashboardData';
import { isLeaseActive } from '../utils/dashboard';
import { parseLeaseUntilMs } from '../data/fromQueue';
import { StatusText } from './StatusBadge';

interface ProjectsGridProps {
  projects: ProjectRecord[];
  allTasks: TaskRecord[];
  activeScope: string;
  onToggleScope: (repoId: string) => void;
  onInspect: (taskId: string) => void;
}

const PRIORITY: TaskStatus[] = [
  'PENDING_APPROVAL', 'BLOCKED', 'REWORK', 'AWAITING_REVIEW',
  'IN_PROGRESS', 'PENDING', 'PASS',
];

function projectPriority(tasks: TaskRecord[]) {
  if (tasks.some((task) => task.status === 'IN_PROGRESS' && isLeaseActive(task))) return 0;
  if (tasks.some((task) => task.status === 'PENDING_APPROVAL' || task.status === 'BLOCKED')) return 1;
  if (tasks.some((task) => task.status === 'AWAITING_REVIEW')) return 2;
  if (tasks.some((task) => task.status === 'IN_PROGRESS')) return 3;
  if (tasks.some((task) => task.status === 'REWORK' || task.status === 'PENDING')) return 4;
  return tasks.length ? 5 : 6;
}

export function ProjectsGrid({
  projects, allTasks, activeScope, onToggleScope, onInspect,
}: ProjectsGridProps) {
  const visible = activeScope === 'ALL'
    ? projects
    : projects.filter((project) => project.id === activeScope);
  const sorted = [...visible].sort((a, b) =>
    projectPriority(allTasks.filter((task) => task.project === a.id)) -
    projectPriority(allTasks.filter((task) => task.project === b.id)),
  );

  return (
    <section
      id="projects"
      aria-label="Projects"
      className="scroll-mt-20 rounded-2xl border border-[#94a3b8]/25 bg-surface p-5 sm:p-6"
    >
      <div className="mb-4 flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-ink">Project Status</h2>
        <span className="text-xs text-muted">{visible.length} projects</span>
      </div>
      {sorted.length === 0 ? (
        <div className="rounded-xl border border-dashed border-line-strong px-4 py-10 text-center text-sm text-muted">
          No project queues found yet.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {sorted.map((project) => {
            const tasks = allTasks.filter((task) => task.project === project.id);
            const passed = tasks.filter((task) => task.status === 'PASS').length;
            const current = [...tasks].sort((a, b) => {
              const activeA = a.status === 'IN_PROGRESS' && isLeaseActive(a) ? 0 : 1;
              const activeB = b.status === 'IN_PROGRESS' && isLeaseActive(b) ? 0 : 1;
              return activeA - activeB || PRIORITY.indexOf(a.status) - PRIORITY.indexOf(b.status);
            })[0];
            const complete = tasks.length > 0 && passed === tasks.length;
            const signalMs = parseLeaseUntilMs(current?.lastHeartbeatAt);
            const quietWorker = current?.status === 'IN_PROGRESS' && isLeaseActive(current)
              && signalMs !== null && Date.now() - signalMs > 15 * 60_000;
            const state = complete ? 'Complete'
              : quietWorker ? 'No recent worker signal'
              : current?.status === 'IN_PROGRESS' && isLeaseActive(current) ? 'Coding task active'
              : current?.status === 'IN_PROGRESS' ? 'Worker lease expired'
              : current?.status === 'AWAITING_REVIEW' ? 'Awaiting review'
              : current?.status === 'PENDING_APPROVAL' ? 'Needs approval'
              : current?.status === 'BLOCKED' ? 'Blocked'
              : current?.status === 'REWORK' ? 'Rework'
              : current ? 'Task ready' : 'No tasks yet';

            return (
              <article
                key={project.id}
                className="rounded-2xl border border-line bg-gradient-to-b from-[#131d21] to-[#0f1619] p-4 sm:p-5"
              >
                <div className="flex items-start justify-between gap-2">
                  <h3 className="min-w-0 line-clamp-2 font-mono text-[15px] font-bold text-ink" title={project.name}>
                    {project.name}
                  </h3>
                  <span className={`shrink-0 text-xs font-semibold ${
                    complete ? 'text-mint' : state === 'Coding task active' ? 'text-cyan' :
                    state === 'Blocked' || state === 'Needs approval' || quietWorker || state === 'Worker lease expired' ? 'text-amber' : 'text-ink-soft'
                  }`}>{state}</span>
                </div>
                <p className="mt-2 text-xs text-muted">{passed} of {tasks.length} tasks complete</p>
                {quietWorker && <p className="mt-1 text-xs text-amber">The lease is valid, but Claudex has not heard from the worker recently. Check its app before recovery.</p>}
                {state === 'Worker lease expired' && <p className="mt-1 text-xs text-amber">Confirm the previous worker stopped before resuming this task.</p>}
                {(project.workerAgent || project.reviewerAgent) && <p className="mt-1 text-xs text-ink-soft">
                  {project.workerAgent || 'Worker'} → {project.reviewerAgent || 'Reviewer'}
                </p>}
                {current && !complete ? (
                  <button
                    type="button"
                    onClick={() => onInspect(current.id)}
                    className="mt-4 flex w-full items-center justify-between gap-3 rounded-lg border border-line bg-white/[0.025] px-3 py-2.5 text-left hover:border-line-teal"
                  >
                    <span className="min-w-0 truncate text-xs text-ink-soft" title={current.title}>{current.title}</span>
                    <StatusText status={current.status} compact />
                  </button>
                ) : (
                  <p className="mt-4 text-xs text-muted">{complete ? 'All tasks passed.' : 'Waiting for a task.'}</p>
                )}
                <button
                  type="button"
                  onClick={() => onToggleScope(project.id)}
                  className="mt-4 min-h-9 text-xs font-semibold text-mint hover:underline"
                >
                  {activeScope === project.id ? 'Show all projects' : 'View project tasks'}
                </button>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
