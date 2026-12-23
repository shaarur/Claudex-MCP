import { X } from 'lucide-react';

interface HelpModalProps {
  open: boolean;
  onClose: () => void;
}

export function HelpModal({ open, onClose }: HelpModalProps) {
  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Keyboard Shortcuts and Read-Only Info"
      className="fixed inset-0 z-50 flex items-start justify-center px-4 pt-[12vh]"
    >
      <div className="w-full max-w-[540px] overflow-hidden rounded-2xl border border-line-teal bg-[#0e1519] shadow-[0_24px_64px_rgba(0,0,0,0.65)]">
        <div className="flex items-start justify-between gap-3 border-b border-line bg-[#0b1114] px-5 py-4">
          <div>
            <h2 className="text-base font-bold text-ink">
              Shortcuts &amp; Read-Only Mode
            </h2>
            <p className="mt-0.5 text-xs text-muted">
              Quick keyboard controls for navigating projects and tasks
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close help"
            className="grid h-8 w-8 place-items-center rounded-lg border border-line bg-surface text-ink hover:border-line-teal hover:text-mint cursor-pointer"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="p-5">
          <div className="divide-y divide-white/[0.05] text-[13px] text-ink-soft">
            <div className="flex items-center justify-between py-2.5">
              <span>Open Quick Jump Command Palette</span>
              <span className="flex items-center gap-1 font-mono text-[10.5px] text-muted">
                <kbd className="rounded border border-line-strong bg-white/[0.04] px-1.5 py-0.5">Ctrl</kbd>
                +
                <kbd className="rounded border border-line-strong bg-white/[0.04] px-1.5 py-0.5">K</kbd>
                <span className="mx-0.5 font-sans">or</span>
                <kbd className="rounded border border-line-strong bg-white/[0.04] px-1.5 py-0.5">/</kbd>
              </span>
            </div>
            <div className="flex items-center justify-between py-2.5">
              <span>Close Inspector Drawer / Modals</span>
              <kbd className="rounded border border-line-strong bg-white/[0.04] px-1.5 py-0.5 font-mono text-[10.5px] text-muted">
                Esc
              </kbd>
            </div>
            <div className="flex items-center justify-between py-2.5">
              <span>Open this Shortcuts Guide</span>
              <kbd className="rounded border border-line-strong bg-white/[0.04] px-1.5 py-0.5 font-mono text-[10.5px] text-muted">
                ?
              </kbd>
            </div>
            <div className="flex items-center justify-between py-2.5">
              <span>Pause / Resume 15s Auto-Refresh</span>
              <span className="font-mono text-xs text-mint">Topbar button</span>
            </div>
          </div>

          <div className="mt-4 rounded-xl border border-line-teal bg-mint/[0.07] p-3.5 text-xs leading-relaxed text-ink-soft">
            <strong className="text-mint">Read-only dashboard:</strong> This view displays task
            progress, lock timers, and review verdicts without changing any project files. Use the
            CLI commands shown inside approvals or task details whenever you want to take action.
          </div>
        </div>
      </div>
    </div>
  );
}
