import { DELIVERY_META, STATUS_META, type DeliveryState, type TaskStatus } from '../data/dashboardData';

interface StatusTextProps {
  status: TaskStatus;
  compact?: boolean;
}

export function StatusText({ status, compact = false }: StatusTextProps) {
  const meta = STATUS_META[status];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 font-mono text-[10px] font-semibold tracking-wide whitespace-nowrap shrink-0 ${meta.surfaceClass}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full shrink-0 ${meta.dotClass}`} aria-hidden="true" />
      {meta.label}
    </span>
  );
}

interface DeliveryTextProps {
  state: DeliveryState;
}

export function DeliveryText({ state }: DeliveryTextProps) {
  const meta = DELIVERY_META[state];
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 font-mono text-[10px] font-semibold tracking-wide whitespace-nowrap shrink-0 ${meta.surfaceClass}`}
    >
      {meta.label}
    </span>
  );
}
