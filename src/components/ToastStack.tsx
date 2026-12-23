export interface ToastMessage {
  id: number;
  text: string;
}

export function ToastStack({ toasts }: { toasts: ToastMessage[] }) {
  return (
    <div
      aria-live="polite"
      className="pointer-events-none fixed bottom-20 left-3 right-3 z-50 flex flex-col gap-2 sm:bottom-5 sm:left-auto sm:right-5"
    >
      {toasts.map((t) => (
        <div
          key={t.id}
          className="animate-toast-in inline-flex items-center gap-2 rounded-xl border border-line-teal bg-[#101a1e]/95 px-3.5 py-2.5 text-[12.5px] font-medium text-ink shadow-[0_14px_36px_rgba(0,0,0,0.5)] backdrop-blur-md"
        >
          <span className="h-1.5 w-1.5 rounded-full bg-mint shrink-0" aria-hidden="true" />
          <span>{t.text}</span>
        </div>
      ))}
    </div>
  );
}
