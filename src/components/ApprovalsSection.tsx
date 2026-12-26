import { useState } from 'react';
import { Lock } from 'lucide-react';
import type { TaskRecord } from '../data/dashboardData';

interface ApprovalsSectionProps {
  approvals: TaskRecord[];
  onInspect: (taskId: string) => void;
  onDecision: (task: TaskRecord, approve: boolean, note: string) => Promise<void>;
}

export function ApprovalsSection({ approvals, onInspect, onDecision }: ApprovalsSectionProps) {
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [savingId, setSavingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const decide = async (task: TaskRecord, approve: boolean) => {
    const key = `${task.project}:${task.id}`;
    const note = notes[key]?.trim();
    if (!note || !task.approval?.requestId) return;
    setSavingId(key);
    setError(null);
    try {
      await onDecision(task, approve, note);
      setNotes((prev) => ({ ...prev, [key]: '' }));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not save the decision.');
    } finally {
      setSavingId(null);
    }
  };

  return (
    <section id="approvals" aria-label="Owner decisions"
      className="scroll-mt-20 rounded-2xl border border-[#f97316]/35 bg-gradient-to-br from-[#2a1a12]/80 via-surface to-surface p-5 sm:p-6">
      <div className="mb-3.5 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-ink">Your decisions</h2>
        <span className={`font-mono text-xs font-semibold tabular-nums ${approvals.length ? 'text-[#fb923c]' : 'text-mint'}`}>
          {approvals.length} awaiting
        </span>
      </div>
      {error && <p role="alert" className="mb-3 rounded-lg border border-rose/35 bg-rose/10 px-3 py-2 text-sm text-[#fda4af]">{error}</p>}
      {approvals.length === 0 ? (
        <div className="rounded-xl border border-dashed border-line-strong bg-white/[0.015] px-4 py-6 text-center text-sm text-muted">
          No decisions needed right now.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3.5 lg:grid-cols-2">
          {approvals.map((task) => {
            const key = `${task.project}:${task.id}`;
            const note = notes[key] ?? '';
            const canDecide = Boolean(task.approval?.requestId) && Boolean(note.trim()) && savingId === null;
            return <article key={key} className="rounded-xl border border-[#f97316]/25 bg-[#0e0c0d]/90 p-4">
              <div className="font-mono text-xs text-[#fdba74]">{task.id}</div>
              <h3 className="mt-2 text-sm font-semibold text-ink">{task.title}</h3>
              <p className="mt-2 text-sm text-ink-soft">{task.approval?.reason || 'A decision is needed before work continues.'}</p>
              <p className="mt-2 text-xs text-muted">Asked by {task.approval?.requestedBy || 'agent'}</p>
              <label className="mt-4 block text-xs font-semibold text-ink-soft" htmlFor={`owner-note-${key}`}>
                Your instruction or reason
              </label>
              <textarea id={`owner-note-${key}`} value={note} maxLength={2000} rows={3}
                onChange={(event) => setNotes((prev) => ({ ...prev, [key]: event.target.value }))}
                placeholder="Explain your decision so both agents understand it"
                className="mt-1.5 w-full rounded-lg border border-line-strong bg-bg px-3 py-2 text-sm text-ink outline-none focus:border-mint" />
              {!task.approval?.requestId && <p className="mt-2 text-xs text-amber">This older question must be answered in the agent chat.</p>}
              <div className="mt-3 flex flex-wrap gap-2">
                <button type="button" onClick={() => void decide(task, true)} disabled={!canDecide}
                  className="rounded-lg border border-mint/40 bg-mint/10 px-3 py-1.5 text-xs font-semibold text-mint disabled:opacity-40">Approve</button>
                <button type="button" onClick={() => void decide(task, false)} disabled={!canDecide}
                  className="rounded-lg border border-rose/40 bg-rose/10 px-3 py-1.5 text-xs font-semibold text-[#fda4af] disabled:opacity-40">Reject</button>
                <button type="button" onClick={() => onInspect(task.id)}
                  className="rounded-lg border border-line-strong px-3 py-1.5 text-xs font-semibold text-ink-soft hover:text-ink">View task</button>
              </div>
            </article>;
          })}
        </div>
      )}
      <div className="mt-3.5 inline-flex items-center gap-2 text-xs text-muted">
        <Lock className="h-3.5 w-3.5 text-[#fb923c]" aria-hidden="true" />
        <span>Your answer is saved to the task record before agents continue.</span>
      </div>
    </section>
  );
}
