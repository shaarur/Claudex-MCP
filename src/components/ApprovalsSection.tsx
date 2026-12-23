import { useState } from 'react';
import { Check, Copy, Lock } from 'lucide-react';
import type { TaskRecord } from '../data/dashboardData';

interface ApprovalsSectionProps {
  approvals: TaskRecord[];
  onInspect: (taskId: string) => void;
  onCopy: (text: string, message: string) => void;
}

export function ApprovalsSection({ approvals, onInspect, onCopy }: ApprovalsSectionProps) {
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const handleCopy = (task: TaskRecord) => {
    const cmd = `claudex approve ${task.id} --project ${task.project}`;
    onCopy(cmd, 'Copied! Paste in Owner CLI to approve');
    setCopiedId(task.id);
    window.setTimeout(() => {
      setCopiedId((prev) => (prev === task.id ? null : prev));
    }, 1800);
  };

  return (
    <section
      id="approvals"
      aria-label="Pending Owner Approvals"
      className="scroll-mt-20 rounded-2xl border border-[#f97316]/35 bg-gradient-to-br from-[#2a1a12]/80 via-surface to-surface p-5 sm:p-6"
    >
      <div className="mb-3.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <h2 className="text-sm font-semibold text-ink">Pending Approvals</h2>
          <span aria-hidden="true" className="text-muted/60">·</span>
          <span className="text-xs text-muted">Owner Gate</span>
        </div>
        <span
          className={`font-mono text-xs font-semibold tabular-nums ${
            approvals.length > 0 ? 'text-[#fb923c]' : 'text-mint'
          }`}
        >
          {approvals.length} awaiting
        </span>
      </div>

      {approvals.length === 0 ? (
        <div className="rounded-xl border border-dashed border-line-strong bg-white/[0.015] px-4 py-6 text-center text-sm text-muted">
          No tasks awaiting owner approval in the current scope.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3.5 lg:grid-cols-2">
          {approvals.map((task) => {
            const riskTone =
              task.approval?.tone === 'rose'
                ? 'border-rose/35 bg-rose/10 text-[#fb7185]'
                : 'border-amber/35 bg-amber/10 text-[#facc15]';
            const isCopied = copiedId === task.id;

            return (
              <article
                key={task.id}
                className="flex flex-col justify-between gap-3 rounded-xl border border-[#f97316]/25 bg-[#0e0c0d]/90 p-4 transition-colors hover:border-[#f97316]/50"
              >
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 font-mono text-xs">
                      <span className="font-bold text-[#fdba74]">{task.id}</span>
                      <span aria-hidden="true" className="text-muted/50">·</span>
                      <span className="text-muted">{task.project}</span>
                    </div>
                    {task.approval && (
                      <span className={`rounded-md border px-2 py-0.5 font-mono text-[10px] font-bold tracking-wide ${riskTone}`}>
                        {task.approval.risk}
                      </span>
                    )}
                  </div>

                  <h3 className="mt-2 text-sm font-semibold leading-snug text-ink">{task.title}</h3>

                  {task.approval && (
                    <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[11px] text-muted">
                      <span>by {task.approval.requestedBy}</span>
                      <span aria-hidden="true">·</span>
                      <span>waiting {task.approval.waiting}</span>
                      <span aria-hidden="true">·</span>
                      <span className="truncate">{task.planLabel}</span>
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3">
                  <button
                    type="button"
                    onClick={() => onInspect(task.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#f97316]/35 bg-[#f97316]/12 px-3 py-1.5 text-xs font-semibold text-[#fdba74] transition-colors hover:bg-[#f97316]/20 cursor-pointer"
                  >
                    Inspect Details
                  </button>
                  <button
                    type="button"
                    onClick={() => handleCopy(task)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-line-strong bg-surface-elevated px-3 py-1.5 text-xs font-semibold text-ink transition-colors hover:border-mint/50 hover:text-mint cursor-pointer"
                  >
                    {isCopied ? (
                      <>
                        <Check className="h-3.5 w-3.5 text-mint" aria-hidden="true" />
                        <span>Copied Command</span>
                      </>
                    ) : (
                      <>
                        <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Copy CLI Approve Command</span>
                      </>
                    )}
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      <div className="mt-3.5 inline-flex items-center gap-2 text-xs text-muted">
        <Lock className="h-3.5 w-3.5 text-[#fb923c]" aria-hidden="true" />
        <span>Read-only view — approve changes using the CLI command above</span>
      </div>
    </section>
  );
}
