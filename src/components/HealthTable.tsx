import { ArrowDown, ArrowUp, ArrowUpDown, Search, X } from 'lucide-react';
import {
  HEALTH_FILTER_CHIPS,
  type HealthFilter,
  type SortDir,
  type SortKey,
  type TaskRecord,
} from '../data/dashboardData';
import { filterAndSortHealthTasks, formatLeaseTTL } from '../utils/dashboard';
import { DeliveryText, StatusText } from './StatusBadge';

interface HealthTableProps {
  tasks: TaskRecord[];
  filter: HealthFilter;
  onFilterChange: (next: HealthFilter) => void;
  search: string;
  onSearchChange: (next: string) => void;
  sortKey: SortKey;
  sortDir: SortDir;
  onSortChange: (key: SortKey) => void;
  onInspect: (taskId: string) => void;
  projectLabels?: Record<string, string>;
}

const COLUMNS: { key: SortKey; label: string }[] = [
  { key: 'id', label: 'Task / Project' },
  { key: 'status', label: 'Status' },
  { key: 'ttl', label: 'Assigned & Timer' },
  { key: 'delivery', label: 'Alert Status' },
  { key: 'attempts', label: 'Attempts / Note' },
];

export function HealthTable({
  tasks,
  filter,
  onFilterChange,
  search,
  onSearchChange,
  sortKey,
  sortDir,
  onSortChange,
  onInspect,
  projectLabels,
}: HealthTableProps) {
  const rows = filterAndSortHealthTasks(tasks, filter, search, sortKey, sortDir);
  // hide delivery columns when nothing has real delivery data — "Unknown" noise
  const showDelivery = tasks.some((t) => t.delivery !== 'UNKNOWN' || t.attempts !== '—');
  const columns = showDelivery ? COLUMNS : COLUMNS.filter((c) => c.key !== 'delivery' && c.key !== 'attempts');

  return (
    <section
      id="health"
      aria-label="Health MCP and Delivery"
      className="scroll-mt-20 min-w-0 rounded-2xl border border-cyan/25 bg-surface p-5 sm:p-6 transition-colors hover:border-cyan/45"
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <h2 className="text-sm font-semibold text-ink">Task Queue &amp; Status</h2>
          <span className="font-mono text-[11px] text-muted tabular-nums">
            {rows.length} / {tasks.length} tasks
          </span>
        </div>
        <span className="text-xs text-muted">Click any row to view details and changes</span>
      </div>

      {/* Toolbar */}
      <div className="mb-4 flex flex-col gap-3">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="relative w-full lg:max-w-[340px]">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted"
              aria-hidden="true"
            />
            <input
              type="search"
              value={search}
              onChange={(e) => onSearchChange(e.target.value)}
              aria-label="Search queue tasks"
              placeholder="Search task ID, title, project, or status…"
              className="h-9 w-full rounded-[10px] border border-line bg-black/25 pl-9 pr-8 text-[12.5px] text-ink placeholder:text-muted transition-colors focus:border-cyan focus:outline-none"
            />
            {search && (
              <button
                type="button"
                onClick={() => onSearchChange('')}
                aria-label="Clear search query"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted hover:text-ink cursor-pointer"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            )}
          </div>

          <div role="group" aria-label="Quick queue filters" className="flex flex-wrap items-center gap-1.5">
            <span className="mr-1 font-mono text-[10px] uppercase tracking-[0.08em] text-muted">
              Quick
            </span>
            {HEALTH_FILTER_CHIPS.slice(0, 4).map((chip) => {
              const active = filter === chip.id;
              const count = filterAndSortHealthTasks(tasks, chip.id, '', sortKey, sortDir).length;
              return (
                <button
                  key={chip.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => onFilterChange(chip.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11.5px] font-semibold transition-colors cursor-pointer whitespace-nowrap ${
                    active
                      ? 'border-cyan bg-cyan text-[#041820]'
                      : 'border-line bg-white/[0.025] text-muted hover:border-cyan/40 hover:text-ink'
                  }`}
                >
                  <span>{chip.label}</span>
                  <span className={`font-mono text-[10px] tabular-nums ${active ? 'text-[#041820]/75' : 'text-muted/80'}`}>
                    {count}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        <div role="group" aria-label="Status filters" className="flex flex-wrap items-center gap-1.5 border-t border-line/60 pt-2.5">
          <span className="mr-1 font-mono text-[10px] uppercase tracking-[0.08em] text-muted">
            Status
          </span>
          {HEALTH_FILTER_CHIPS.slice(4).map((chip) => {
            const active = filter === chip.id;
            const count = filterAndSortHealthTasks(tasks, chip.id, '', sortKey, sortDir).length;
            return (
              <button
                key={chip.id}
                type="button"
                aria-pressed={active}
                onClick={() => onFilterChange(chip.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11.5px] font-semibold transition-colors cursor-pointer whitespace-nowrap ${
                  active
                    ? 'border-cyan bg-cyan text-[#041820]'
                    : 'border-line bg-white/[0.025] text-muted hover:border-cyan/40 hover:text-ink'
                }`}
              >
                <span>{chip.label}</span>
                <span className={`font-mono text-[10px] tabular-nums ${active ? 'text-[#041820]/75' : 'text-muted/80'}`}>
                  {count}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] border-collapse text-[12.5px]">
          <thead>
            <tr className="border-b border-line">
              {columns.map((col) => {
                const sorted = sortKey === col.key;
                const ariaSort = sorted
                  ? sortDir === 'asc'
                    ? 'ascending'
                    : 'descending'
                  : 'none';
                return (
                  <th
                    key={col.key}
                    scope="col"
                    aria-sort={ariaSort}
                    className="whitespace-nowrap px-3 py-2.5 text-left text-[11px] font-semibold uppercase tracking-[0.06em] text-muted"
                  >
                    <button
                      type="button"
                      onClick={() => onSortChange(col.key)}
                      className={`inline-flex items-center gap-1 uppercase tracking-[0.06em] transition-colors cursor-pointer ${
                        sorted ? 'text-cyan' : 'text-muted hover:text-ink'
                      }`}
                    >
                      <span>{col.label}</span>
                      {sorted ? (
                        sortDir === 'asc' ? (
                          <ArrowUp className="h-3 w-3" aria-hidden="true" />
                        ) : (
                          <ArrowDown className="h-3 w-3" aria-hidden="true" />
                        )
                      ) : (
                        <ArrowUpDown className="h-3 w-3 opacity-50" aria-hidden="true" />
                      )}
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>

          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="px-3 py-6">
                  <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-line-strong bg-white/[0.015] px-4 py-8 text-center">
                    <p className="text-sm text-muted">
                      {tasks.length === 0
                        ? 'No tasks found in the queue yet.'
                        : 'No queue rows match your current filter or search query.'}
                    </p>
                    {tasks.length > 0 && (
                      <button
                        type="button"
                        onClick={() => {
                          onFilterChange('all');
                          onSearchChange('');
                        }}
                        className="rounded-lg border border-line-teal bg-mint/10 px-3 py-1.5 text-xs font-semibold text-mint hover:bg-mint/20 cursor-pointer"
                      >
                        Reset Filters
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ) : (
              rows.map((t) => {
                const pct =
                  t.leaseHolder && t.ttlMax > 0
                    ? Math.max(0, Math.min(100, (t.ttlSec / t.ttlMax) * 100))
                    : 0;
                const barColor =
                  t.ttlSec < 60
                    ? 'bg-rose'
                    : t.ttlSec < 180
                      ? 'bg-amber'
                      : 'bg-mint';

                return (
                  <tr
                    key={t.id}
                    onClick={() => onInspect(t.id)}
                    className="group cursor-pointer border-b border-white/[0.045] transition-colors last:border-b-0 hover:bg-cyan/[0.04]"
                  >
                    <td className="px-3 py-3 align-top">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onInspect(t.id);
                        }}
                        className="text-left cursor-pointer"
                      >
                        <span className="flex items-center gap-2 font-mono text-xs">
                          <span className="font-bold text-cyan group-hover:underline">{t.id}</span>
                          <span aria-hidden="true" className="text-muted/50">·</span>
                          <span className="text-muted">{projectLabels?.[t.project] ?? t.project}</span>
                        </span>
                        <span className="mt-1 block max-w-[380px] text-[12.5px] leading-snug text-ink-soft">
                          {t.title}
                        </span>
                      </button>
                    </td>

                    <td className="px-3 py-3 align-top">
                      <StatusText status={t.status} />
                    </td>

                    <td className="px-3 py-3 align-top">
                      {t.leaseHolder ? (
                        <div className="min-w-[155px]">
                          <div className="font-mono text-[11.5px] text-ink">{t.leaseHolder}</div>
                          {t.leaseTtlKnown !== false && t.ttlMax > 0 && (
                            <div className="mt-1.5 h-[5px] w-full overflow-hidden rounded-full bg-white/[0.07]">
                              <div
                                className={`h-full rounded-full transition-all duration-700 ${barColor}`}
                                style={{ width: `${pct.toFixed(1)}%` }}
                              />
                            </div>
                          )}
                          <div className="mt-1 flex justify-between font-mono text-[11px] text-ink-soft tabular-nums">
                            <span className="text-muted">Time left</span>
                            <span
                              className={
                                t.leaseTtlKnown === false
                                  ? 'text-muted'
                                  : t.ttlSec < 60
                                    ? 'text-[#fb7185] font-semibold'
                                    : ''
                              }
                            >
                              {formatLeaseTTL(t)}
                            </span>
                          </div>
                        </div>
                      ) : (
                        <span className="font-mono text-[11.5px] text-muted">— unassigned —</span>
                      )}
                    </td>

                    {showDelivery && (
                      <>
                        <td className="px-3 py-3 align-top">
                          <DeliveryText state={t.delivery} />
                        </td>

                        <td className="px-3 py-3 align-top font-mono text-[12px] text-ink-soft tabular-nums">
                          <div>{t.attempts}</div>
                          <span className="mt-0.5 block font-sans text-[11.5px] text-muted">
                            {t.deliveryNote}
                          </span>
                        </td>
                      </>
                    )}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
