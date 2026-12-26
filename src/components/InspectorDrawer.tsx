import { useEffect, useRef, useState } from 'react';
import { ArrowRight, Check, Circle, Copy, X, XCircle } from 'lucide-react';
import { DELIVERY_META, type DiffLine, type TaskRecord } from '../data/dashboardData';
import { parseLeaseUntilMs } from '../data/fromQueue';
import { formatLeaseTTL } from '../utils/dashboard';
import { StatusText } from './StatusBadge';

interface FullDiff {
  base: string;
  head: string;
  diff: string;
  truncated?: boolean;
  error?: string;
}

function parseDiffLines(diff: string): DiffLine[] {
  return diff.split('\n').map((text) => ({
    type: text.startsWith('@@') || text.startsWith('diff ') || text.startsWith('index ') ? 'hdr'
      : text.startsWith('+') ? 'add' : text.startsWith('-') ? 'del' : 'ctx',
    text,
  }));
}

interface InspectorDrawerProps {
  task: TaskRecord | null;
  advanced: boolean;
  onClose: () => void;
  onCopy: (text: string, message: string) => void;
}

const DIFF_LINE_CLASSES: Record<DiffLine['type'], string> = {
  hdr: 'text-cyan bg-cyan/[0.07]',
  add: 'text-[#6ee7b7] bg-mint/[0.09]',
  del: 'text-[#fda4af] bg-rose/[0.11]',
  ctx: 'text-[#90a4aa]',
};

export function InspectorDrawer({ task, advanced, onClose, onCopy }: InspectorDrawerProps) {
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const [fullDiff, setFullDiff] = useState<FullDiff | null>(null);
  const [diffLoading, setDiffLoading] = useState(false);

  useEffect(() => {
    if (task) {
      closeBtnRef.current?.focus();
    }
  }, [task]);

  // Fetch the reviewed diff when a drawer opens on a task with a committed report.
  useEffect(() => {
    setFullDiff(null);
    if (!task || !task.hasReport) {
      return;
    }
    let cancelled = false;
    setDiffLoading(true);
    fetch(`/api/diff?project=${encodeURIComponent(task.project)}&task=${encodeURIComponent(task.id)}`)
      .then((res) => res.json())
      .then((data: FullDiff) => {
        if (!cancelled) setFullDiff(data);
      })
      .catch(() => {
        if (!cancelled) setFullDiff(null);
      })
      .finally(() => {
        if (!cancelled) setDiffLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [task]);

  const fullDiffLines = fullDiff && !fullDiff.error ? parseDiffLines(fullDiff.diff) : [];
  const diffText = task ? task.diffSnippet.map((l) => l.text).join('\n') : '';
  const lastSignalMs = parseLeaseUntilMs(task?.lastHeartbeatAt);

  return (
    <aside
      role="dialog"
      aria-modal={task ? 'true' : undefined}
      aria-hidden={!task}
      aria-labelledby="inspector-drawer-title"
      className={`fixed bottom-0 right-0 top-0 z-50 flex w-full max-w-[560px] flex-col border-l border-line-teal bg-[#0e1519] shadow-[0_24px_64px_rgba(0,0,0,0.65)] transition-transform duration-200 ease-out ${
        task ? 'translate-x-0' : 'translate-x-full pointer-events-none'
      }`}
    >
      {task && (
        <>
          <div className="flex items-start justify-between gap-3 border-b border-line bg-[#0b1114] px-5 py-4">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-[13px] font-bold text-cyan" title={task.id}>{advanced || task.id.length <= 28 ? task.id : task.id.slice(0, 8)}</span>
                <StatusText status={task.status} />
                <span className="font-mono text-[11px] text-muted">{task.project}</span>
              </div>
              <h2
                id="inspector-drawer-title"
                className="mt-2 text-lg font-bold leading-snug text-ink"
              >
                {task.title}
              </h2>
            </div>
            <button
              ref={closeBtnRef}
              type="button"
              onClick={onClose}
              aria-label="Close inspector"
              className="grid h-9 w-9 shrink-0 place-items-center rounded-[10px] border border-line bg-surface text-ink transition-colors hover:border-line-teal hover:text-mint cursor-pointer"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>

          <div className="flex flex-1 flex-col gap-5 overflow-y-auto px-5 py-5">
            <div className="rounded-xl border border-line bg-white/[0.025] p-4">
              <h3 className="text-sm font-semibold text-ink">Owner report</h3>
              <p className="mt-3 text-xs text-muted">Your instruction</p>
              <p className="mt-1 text-sm text-ink">{task.title}</p>
              <p className="mt-3 text-xs text-muted">Progress</p>
              <p className="mt-1 text-sm text-ink-soft"><StatusText status={task.status} compact /> · {task.summary || 'Work has not been reported yet.'}</p>
              <p className="mt-3 text-xs text-muted">Review decision</p>
              <p className="mt-1 text-sm text-ink-soft">{Object.values(task.reviewEvidence || {}).join(' · ') || task.verdicts.at(-1)?.note || (task.status === 'PASS' ? 'Passed review.' : 'Review has not finished yet.')}</p>
              <p className="mt-3 text-xs text-muted">Next step</p>
              <p className="mt-1 text-sm text-ink-soft">{task.status === 'PASS' ? 'Complete. Worker will wait for a new task.' : task.status === 'PENDING_APPROVAL' || task.status === 'BLOCKED' ? 'Your decision is needed.' : task.status === 'AWAITING_REVIEW' ? 'Reviewer is checking the result.' : 'Agents will continue this task.'}</p>
            </div>
            {(task.screenshotPaths ?? []).length > 0 ? <div>
              <h3 className="mb-2 text-sm font-semibold text-ink">Visual evidence</h3>
              <div className="grid gap-2 sm:grid-cols-2">{task.screenshotPaths?.map((path) => <a key={path}
                href={`/api/image?project=${encodeURIComponent(task.project)}&task=${encodeURIComponent(task.id)}&path=${encodeURIComponent(path)}`}
                target="_blank" rel="noreferrer" className="overflow-hidden rounded-xl border border-line hover:border-line-teal">
                <img src={`/api/image?project=${encodeURIComponent(task.project)}&task=${encodeURIComponent(task.id)}&path=${encodeURIComponent(path)}`}
                  alt={`Evidence: ${path}`} loading="lazy" className="max-h-52 w-full object-contain bg-bg" />
                <span className="block truncate p-2 text-xs text-ink-soft">{path}</span>
              </a>)}</div>
            </div> : <p className="text-xs text-muted">No visual evidence attached.</p>}
            {(task.evidencePaths ?? []).length > 0 && <div>
              <h3 className="mb-2 text-sm font-semibold text-ink">Other evidence files</h3>
              <ul className="space-y-2">{task.evidencePaths?.map((path) => <li key={path}
                className="flex items-center justify-between gap-3 rounded-lg border border-line px-3 py-2 text-xs text-ink-soft">
                <span className="min-w-0 truncate" title={path}>{path}</span>
                <button type="button" onClick={() => onCopy(path, `Copied evidence path ${path}`)}
                  className="shrink-0 font-semibold text-mint hover:underline">Copy path</button>
              </li>)}</ul>
            </div>}

            {advanced && <>

            {lastSignalMs !== null && <p className="text-xs text-muted">
              Last agent signal: {new Date(lastSignalMs).toLocaleString()}
              . A valid lease alone does not prove the app is still running.
            </p>}

            {/* Role Handoff Strip */}
            <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3 rounded-xl border border-line bg-white/[0.025] px-3.5 py-2.5">
              <div>
                <strong className="block text-xs text-cyan">Worker</strong>
                <span className="font-mono text-[10.5px] text-muted">writes &amp; saves changes</span>
              </div>
              <ArrowRight className="h-4 w-4 text-muted" aria-hidden="true" />
              <div className="text-right">
                <strong className="block text-xs text-[#c4b5fd]">Reviewer</strong>
                <span className="font-mono text-[10.5px] text-muted">read-only review</span>
              </div>
            </div>

            {/* Plan & Checklist */}
            <div>
              <h3 className="mb-2 text-[11px] font-bold uppercase tracking-[0.08em] text-muted">
                Plan &amp; Checklist
              </h3>
              <div className="mb-2.5 font-mono text-[11.5px] text-[#93c5fd]">{task.planLabel}</div>
              {task.criteria.length === 0 ? (
                <div className="rounded-xl border border-dashed border-line-strong bg-white/[0.015] px-3 py-3 text-center text-xs text-muted">
                  No checklist items recorded.
                </div>
              ) : (
                <ul className="flex flex-col gap-1.5">
                  {task.criteria.map((c, idx) => (
                    <li
                      key={`${idx}-${c.text}`}
                      className="flex items-start gap-2.5 rounded-lg bg-white/[0.025] px-3 py-2 text-[12.5px] text-ink-soft"
                    >
                      {c.state === 'pass' ? (
                        <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-mint" aria-hidden="true" />
                      ) : c.state === 'fail' ? (
                        <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose" aria-hidden="true" />
                      ) : (
                        <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber" aria-hidden="true" />
                      )}
                      <span>{c.text}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* Git Diff Preview */}
            <div>
              <div className="mb-2 flex items-center justify-between gap-2">
                <h3 className="text-[11px] font-bold uppercase tracking-[0.08em] text-muted">
                  Code Changes (+{task.add} / -{task.del} · {task.files} files)
                </h3>
                {fullDiffLines.length > 0 && (
                  <button
                    type="button"
                    onClick={() => onCopy(fullDiff!.diff, `Copied reviewed diff for ${task.id}`)}
                    className="inline-flex items-center gap-1 font-mono text-[11px] text-muted transition-colors hover:text-cyan cursor-pointer"
                  >
                    <Copy className="h-3 w-3" aria-hidden="true" />
                    Copy diff
                  </button>
                )}
              </div>
              {fullDiffLines.length > 0 ? (
                <div className="overflow-x-auto rounded-xl border border-line bg-bg py-2.5 font-mono text-[11.5px] leading-relaxed">
                  {fullDiffLines.map((line, i) => (
                    <div
                      key={i}
                      className={`whitespace-pre px-3 ${DIFF_LINE_CLASSES[line.type]}`}
                    >
                      {line.text}
                    </div>
                  ))}
                  {fullDiff?.truncated && (
                    <div className="px-3 py-1.5 text-[11px] text-amber">
                      Diff truncated at 60,000 characters; run git diff locally for the rest.
                    </div>
                  )}
                </div>
              ) : task.diffSnippet.length > 0 ? (
                <div className="overflow-x-auto rounded-xl border border-line bg-bg py-2.5 font-mono text-[11.5px] leading-relaxed">
                  {task.diffSnippet.map((line, i) => (
                    <div
                      key={i}
                      className={`whitespace-pre px-3 ${DIFF_LINE_CLASSES[line.type]}`}
                    >
                      {line.text}
                    </div>
                  ))}
                </div>
              ) : (
                <div className="rounded-xl border border-dashed border-line-strong bg-white/[0.015] px-3 py-3 text-center text-xs text-muted">
                  {diffLoading ? 'Loading reviewed diff…' : 'No diff snippet recorded.'}
                </div>
              )}
            </div>

            {/* Review Verdict History */}
            <div>
              <h3 className="mb-2 text-[11px] font-bold uppercase tracking-[0.08em] text-muted">
                Review History
              </h3>
              {task.verdicts.length === 0 ? (
                <div className="rounded-xl border border-dashed border-line-strong bg-white/[0.015] px-3 py-3 text-center text-xs text-muted">
                  No reviews recorded yet.
                </div>
              ) : (
                <div className="flex flex-col gap-2">
                  {task.verdicts.map((v, idx) => (
                    <div
                      key={`${v.run}-${idx}`}
                      className="flex items-start justify-between gap-3 rounded-lg bg-white/[0.03] px-3 py-2.5"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <StatusText status={v.verdict} />
                          <span className="font-mono text-[11px] text-muted">{v.run}</span>
                        </div>
                        <p className="mt-1 text-xs text-ink-soft">{v.note}</p>
                      </div>
                      <span className="whitespace-nowrap font-mono text-[11px] text-muted">
                        {v.time}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Task Audit Trail (newly surfaced from dataset) */}
            {task.audit.length > 0 && (
              <div>
                <h3 className="mb-2 text-[11px] font-bold uppercase tracking-[0.08em] text-muted">
                  Activity Log
                </h3>
                <ul className="flex flex-col gap-1.5 rounded-xl border border-line bg-white/[0.02] px-3 py-2.5">
                  {task.audit.map((entry, idx) => (
                    <li key={`${entry.ts}-${idx}`} className="flex flex-col gap-0.5 text-xs">
                      <span className="font-mono text-[10.5px] text-muted">{entry.ts}</span>
                      <span className="text-ink-soft">{entry.msg}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Alert Delivery Details */}
            <div>
              <h3 className="mb-2 text-[11px] font-bold uppercase tracking-[0.08em] text-muted">
                Alert Delivery
              </h3>
              <div className="rounded-xl border border-line bg-white/[0.025] px-3.5 py-2.5 font-mono text-[11.5px] text-ink-soft">
                <div>
                  Status: <strong className="text-ink">{DELIVERY_META[task.delivery].label}</strong> · Attempts:{' '}
                  <strong className="text-ink">{task.attempts}</strong>
                </div>
                <div className="mt-1">
                  Lease: <strong className="text-ink">{task.leaseHolder ?? 'unassigned'}</strong>
                  {task.leaseHolder ? (
                    <>
                      {' '}· Time left: <strong className="text-ink">{formatLeaseTTL(task)}</strong>
                    </>
                  ) : null}
                </div>
                <div className="mt-1 text-muted">{task.deliveryNote}</div>
              </div>
            </div>
            </>}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line bg-[#0b1114] px-5 py-3.5">
            <button
              type="button"
              onClick={() =>
                onCopy(
                  `claudex inspect ${task.id} --project ${task.project}`,
                  `Copied inspect command for ${task.id}`,
                )
              }
              className="inline-flex items-center gap-1.5 rounded-lg border border-cyan/35 bg-cyan/12 px-3 py-1.5 text-xs font-semibold text-cyan transition-colors hover:bg-cyan/20 cursor-pointer"
            >
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              Copy Inspect Command
            </button>
            <span className="font-mono text-[11px] text-muted">Read-only view · Esc to close</span>
          </div>
        </>
      )}
    </aside>
  );
}
