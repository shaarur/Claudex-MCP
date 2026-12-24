import {
  STATUS_META,
  STATUS_ORDER,
  type ProjectRecord,
  type TaskRecord,
} from '../data/dashboardData';
import { StatusText } from './StatusBadge';

interface ProjectsGridProps {
  projects: ProjectRecord[];
  allTasks: TaskRecord[];
  activeScope: string;
  onToggleScope: (repoId: string) => void;
  onInspect: (taskId: string) => void;
}

export function ProjectsGrid({
  projects,
  allTasks,
  activeScope,
  onToggleScope,
  onInspect,
}: ProjectsGridProps) {
  return (
    <section
      id="projects"
      aria-label="Projects"
      className="scroll-mt-20 rounded-2xl border border-[#94a3b8]/25 bg-surface p-5 sm:p-6 transition-colors hover:border-[#94a3b8]/45"
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-ink">Projects</h2>
        <span className="text-xs text-muted">
          Plan status, task breakdown &amp; quick filter
        </span>
      </div>

      {projects.length === 0 ? (
        <div className="rounded-xl border border-dashed border-line-strong bg-white/[0.015] px-4 py-10 text-center text-sm text-muted">
          No project queues found yet.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {projects.map((project) => {
          const pTasks = allTasks.filter((t) => t.project === project.id);
          const total = Math.max(1, pTasks.length);
          const counts = STATUS_ORDER.map((status) => ({
            status,
            count: pTasks.filter((t) => t.status === status).length,
          })).filter((item) => item.count > 0);
          const isScoped = activeScope === project.id;
          const isLocked = project.binding === 'Plan Locked';

          return (
            <article
              key={project.id}
              className={`flex flex-col gap-3 rounded-2xl border bg-gradient-to-b from-[#131d21] to-[#0f1619] p-4 sm:p-5 transition-all duration-150 ${
                isScoped
                  ? 'border-mint shadow-[0_0_0_1px_rgba(22,226,179,0.22)]'
                  : 'border-line hover:border-line-teal'
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <h3 className="font-mono text-[15px] font-bold text-ink">{project.name}</h3>
                  <p className="mt-0.5 text-xs text-muted">
                    {project.description}
                  </p>
                </div>
                <span
                  className={`rounded-md border px-2 py-0.5 font-mono text-[10px] font-semibold tracking-wide whitespace-nowrap shrink-0 ${
                    isLocked
                      ? 'border-[#3b82f6]/35 bg-[#3b82f6]/12 text-[#93c5fd]'
                      : 'border-amber/35 bg-amber/12 text-[#fde047]'
                  }`}
                >
                  {project.binding}
                  {isLocked ? ` · ${project.bindingCode}` : ''}
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1 font-mono text-[11px] text-muted">
                {project.branch !== 'unknown' && (
                  <span>
                    branch: <strong className="text-ink-soft">{project.branch}</strong>
                  </span>
                )}
                {project.head !== '—' && (
                  <span>
                    HEAD: <strong className="text-ink-soft">{project.head}</strong>
                  </span>
                )}
                <span>
                  criteria: <strong className="text-ink-soft">{project.criteriaLocked}</strong>
                </span>
              </div>

              {/* Segmented distribution bar */}
              <div
                aria-label={`${project.name} task status distribution`}
                className="flex h-[7px] w-full gap-[2px] overflow-hidden rounded-full bg-white/[0.06]"
              >
                {counts.map(({ status, count }) => (
                  <span
                    key={status}
                    title={`${STATUS_META[status].label}: ${count}`}
                    style={{
                      width: `${(count / total) * 100}%`,
                      backgroundColor: STATUS_META[status].color,
                    }}
                    className="h-full rounded-full transition-all duration-200"
                  />
                ))}
              </div>

              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11.5px] text-muted">
                {counts.map(({ status, count }) => (
                  <span key={status} className="inline-flex items-center gap-1.5 font-mono tabular-nums">
                    <span
                      className="h-1.5 w-1.5 rounded-full"
                      style={{ backgroundColor: STATUS_META[status].color }}
                      aria-hidden="true"
                    />
                    <span className="text-ink-soft">{count}</span>
                    <span>{STATUS_META[status].label}</span>
                  </span>
                ))}
              </div>

              <div className="flex max-h-[168px] flex-col gap-1.5 overflow-y-auto border-t border-line pt-2.5 pr-1">
                {pTasks.length === 0 ? (
                  <div className="rounded-lg border border-dashed border-line bg-white/[0.015] px-3 py-3 text-center text-xs text-muted">
                    No tasks recorded for this project.
                  </div>
                ) : (
                  pTasks.map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => onInspect(t.id)}
                      className="flex w-full items-center justify-between gap-2 rounded-lg border border-transparent bg-white/[0.025] px-2.5 py-1.5 text-left text-xs text-ink-soft transition-colors hover:border-[#94a3b8]/35 hover:bg-white/[0.055] hover:text-ink cursor-pointer"
                    >
                      <span className="min-w-0 truncate">
                        <span className="mr-1.5 font-mono text-[11px] font-bold text-[#cbd5e1]">{t.id}</span>{' '}
                        {t.title}
                      </span>
                      <StatusText status={t.status} compact />
                    </button>
                  ))
                )}
              </div>

              <div className="mt-auto flex items-center justify-between gap-2 border-t border-line pt-3">
                <span className="font-mono text-[11px] text-muted tabular-nums">
                  {pTasks.length} total tasks
                </span>
                <button
                  type="button"
                  onClick={() => onToggleScope(project.id)}
                  className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer whitespace-nowrap ${
                    isScoped
                      ? 'border-line-teal bg-mint/15 text-mint hover:bg-mint/25'
                      : 'border-line-strong bg-surface-elevated text-ink hover:border-mint/50 hover:text-mint'
                  }`}
                >
                  {isScoped ? 'Clear Project Filter' : 'Filter to Project'}
                </button>
              </div>
            </article>
          );
        })}
        </div>
      )}
    </section>
  );
}
