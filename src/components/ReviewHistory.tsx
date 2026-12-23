import type { TaskRecord } from '../data/dashboardData';
import { flattenReviewHistory } from '../utils/dashboard';
import { StatusText } from './StatusBadge';

interface ReviewHistoryProps {
  tasks: TaskRecord[];
  onInspect: (taskId: string) => void;
}

export function ReviewHistory({ tasks, onInspect }: ReviewHistoryProps) {
  const rows = flattenReviewHistory(tasks);

  return (
    <section
      id="reviews"
      aria-label="Review History"
      className="scroll-mt-20 flex min-w-0 flex-col rounded-2xl border border-[#8b5cf6]/25 bg-surface p-5 sm:p-6 transition-colors hover:border-[#8b5cf6]/45"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-ink">Review History</h2>
        <span className="text-xs text-muted">Recorded verdicts</span>
      </div>

      <div className="max-h-[500px] overflow-x-auto overflow-y-auto">
        <table className="w-full min-w-[560px] border-collapse text-[12.5px]">
          <thead className="sticky top-0 z-10 bg-surface">
            <tr className="border-b border-line text-left text-[11px] font-semibold uppercase tracking-[0.06em] text-muted">
              <th scope="col" className="px-2.5 py-2.5">Task</th>
              <th scope="col" className="px-2.5 py-2.5">Verdict</th>
              <th scope="col" className="px-2.5 py-2.5">Diff &amp; Summary</th>
              <th scope="col" className="px-2.5 py-2.5 whitespace-nowrap">Run</th>
              <th scope="col" className="px-2.5 py-2.5 whitespace-nowrap text-right">Time</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-2.5 py-6">
                  <div className="rounded-xl border border-dashed border-line-strong bg-white/[0.015] px-4 py-6 text-center text-sm text-muted">
                    No review verdicts in the selected project.
                  </div>
                </td>
              </tr>
            ) : (
              rows.map((r) => (
                <tr
                  key={r.key}
                  onClick={() => onInspect(r.task.id)}
                  className="group cursor-pointer border-b border-white/[0.045] transition-colors last:border-b-0 hover:bg-[#8b5cf6]/[0.06]"
                >
                  <td className="px-2.5 py-3 align-top font-mono whitespace-nowrap">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onInspect(r.task.id);
                      }}
                      className="text-left cursor-pointer"
                    >
                      <span className="font-bold text-[#c4b5fd] group-hover:underline">{r.task.id}</span>
                      <span className="mt-0.5 block text-[11px] text-muted">{r.task.project}</span>
                    </button>
                  </td>
                  <td className="px-2.5 py-3 align-top">
                    <StatusText status={r.verdict} />
                  </td>
                  <td className="px-2.5 py-3 align-top">
                    <div className="inline-flex items-center gap-2 font-mono text-[11px] whitespace-nowrap tabular-nums">
                      <span className="text-mint">+{r.add}</span>
                      <span className="text-[#fb7185]">-{r.del}</span>
                      <span className="inline-flex h-1.5 w-12 overflow-hidden rounded-full bg-white/[0.08]">
                        <span className="h-full bg-mint" style={{ width: `${r.addPct}%` }} />
                        <span className="h-full bg-rose" style={{ width: `${100 - r.addPct}%` }} />
                      </span>
                      <span className="text-muted">{r.task.files}f</span>
                    </div>
                    <p className="mt-1 text-[11.5px] leading-snug text-muted">{r.note}</p>
                  </td>
                  <td className="px-2.5 py-3 align-top font-mono text-[11px] text-muted whitespace-nowrap">
                    {r.run}
                  </td>
                  <td className="px-2.5 py-3 align-top text-right font-mono text-[11px] text-muted whitespace-nowrap tabular-nums">
                    {r.time}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
