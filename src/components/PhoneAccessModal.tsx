import { useEffect, useState } from 'react';
import { Smartphone, X } from 'lucide-react';
import QRCode from 'qrcode';

interface PhoneAccessModalProps {
  open: boolean;
  onClose: () => void;
}

interface TailscaleInfo {
  available: boolean;
  url?: string;
}

export function PhoneAccessModal({ open, onClose }: PhoneAccessModalProps) {
  const [info, setInfo] = useState<TailscaleInfo | null>(null);
  const [qrDataUrl, setQrDataUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    setInfo(null);
    setQrDataUrl(null);
    fetch('/api/tailscale')
      .then((r) => r.json())
      .then((data: TailscaleInfo) => {
        if (cancelled) return;
        setInfo(data);
        if (data.available && data.url) {
          void QRCode.toDataURL(data.url, { width: 240, margin: 1 })
            .then((url) => !cancelled && setQrDataUrl(url))
            .catch(() => {});
        }
      })
      .catch(() => !cancelled && setInfo({ available: false }));
    return () => {
      cancelled = true;
    };
  }, [open]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Phone Access"
      className="fixed inset-0 z-50 flex items-start justify-center px-4 pt-[12vh]"
    >
      <div className="w-full max-w-[440px] overflow-hidden rounded-2xl border border-line-teal bg-[#0e1519] shadow-[0_24px_64px_rgba(0,0,0,0.65)]">
        <div className="flex items-start justify-between gap-3 border-b border-line bg-[#0b1114] px-5 py-4">
          <div>
            <h2 className="text-base font-bold text-ink">Monitor from your phone</h2>
            <p className="mt-0.5 text-xs text-muted">
              Scan with a device on your Tailscale network
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close phone access"
            className="grid h-8 w-8 place-items-center rounded-lg border border-line bg-surface text-ink hover:border-line-teal hover:text-mint cursor-pointer"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="p-5 text-[13px] text-ink-soft">
          {info === null ? (
            <p className="py-6 text-center text-muted">Checking Tailscale…</p>
          ) : !info.available ? (
            <div className="space-y-3">
              <div className="flex items-start gap-2.5 rounded-xl border border-amber/40 bg-amber/[0.07] p-3.5 text-xs leading-relaxed">
                <Smartphone className="mt-0.5 h-4 w-4 shrink-0 text-amber" aria-hidden="true" />
                <span>
                  Tailscale was not detected on this machine. Install it on this PC and your
                  phone, sign in to the same account, then reopen this dialog.
                </span>
              </div>
              <a
                href="https://tailscale.com/download"
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 rounded-[10px] border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink hover:border-line-teal hover:text-mint"
              >
                tailscale.com/download
              </a>
            </div>
          ) : (
            <div className="space-y-4 text-center">
              {qrDataUrl && (
                <img
                  src={qrDataUrl}
                  alt="Dashboard QR code"
                  className="mx-auto rounded-xl border border-line bg-white p-2"
                />
              )}
              <p className="text-xs text-muted">
                Scan this with your phone&apos;s camera (same Tailscale account).
              </p>
              <code className="block break-all rounded-lg border border-line bg-white/[0.04] px-3 py-2 font-mono text-[11px] text-mint">
                {info.url}
              </code>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
