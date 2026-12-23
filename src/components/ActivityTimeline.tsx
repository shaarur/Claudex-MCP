import type { ActivityEvent, ActorName } from '../data/dashboardData';

interface ActivityTimelineProps {
  events: ActivityEvent[];
  actorFilter: ActorName;
  onActorFilterChange: (next: ActorName) => void;
  onInspect: (taskId: string) => void;
}

const ACTORS: ActorName[] = ['All', 'Worker', 'Reviewer', 'Owner', 'System'];

const DOT_STYLES: Record<ActivityEvent['dot'], string> = {
  mint: 'bg-mint shadow-[0_0_8px_rgba(22,226,179,0.5)]',
  cyan: 'bg-cyan shadow-[0_0_8px_rgba(34,211,238,0.5)]',
  indigo: 'bg-[#8b5cf6] shadow-[0_0_8px_rgba(139,92,246,0.55)]',
  amber: 'bg-amber shadow-[0_0_8px_rgba(234,179,8,0.5)]',
  rose: 'bg-rose shadow-[0_0_8px_rgba(244,63,94,0.5)]',
};

const ACTOR_TEXT: Record<Exclude<ActorName, 'All'>, string> = {
  Reviewer: 'text-[#c4b5fd]',
  Owner: 'text-[#fde047]',
  Worker: 'text-cyan',
  System: 'text-muted',
};

export function ActivityTimeline({
  events,
  actorFilter,
  onActorFilterChange,
  onInspect,
}: ActivityTimelineProps) {
  return (
    <section
      id="activity"
      aria-label="Agent Activity Timeline"
      className="scroll-mt-20 flex flex-col rounded-2xl border border-[#3b82f6]/25 bg-surface p-5 sm:p-6 transition-colors hover:border-[#3b82f6]/45"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-ink">Activity Feed</h2>
        <span className="text-xs text-muted tabular-nums">
          {events.length} recent {events.length === 1 ? 'event' : 'events'}
        </span>
      </div>

      <div role="group" aria-label="Filter activity by actor" className="mb-3 flex flex-wrap gap-1.5">
        {ACTORS.map((actor) => {
          const active = actorFilter === actor;
          return (
            <button
              key={actor}
              type="button"
              aria-pressed={active}
              onClick={() => onActorFilterChange(actor)}
              className={`rounded-lg border px-2.5 py-1 text-[11.5px] font-semibold transition-colors cursor-pointer whitespace-nowrap ${
                active
                  ? 'border-[#3b82f6] bg-[#3b82f6] text-white'
                  : 'border-line bg-white/[0.025] text-muted hover:border-[#3b82f6]/40 hover:text-ink'
              }`}
            >
              {actor}
            </button>
          );
        })}
      </div>

      <div className="max-h-[460px] overflow-y-auto pr-1.5">
        {events.length === 0 ? (
          <div className="rounded-xl border border-dashed border-line-strong bg-white/[0.015] px-4 py-6 text-center text-sm text-muted">
            {actorFilter === 'All'
              ? 'No activity events recorded yet.'
              : 'No recent events for this filter.'}
          </div>
        ) : (
          <ul className="divide-y divide-white/[0.045]">
            {events.map((ev, idx) => (
              <li
                key={`${ev.taskId}-${ev.utc}-${idx}`}
                className="grid grid-cols-[12px_minmax(0,1fr)_auto] items-start gap-3 py-2.5 text-[12.5px]"
              >
                <span className={`mt-1.5 h-2 w-2 rounded-full ${DOT_STYLES[ev.dot]}`} aria-hidden="true" />
                <div className="min-w-0">
                  <div className="mb-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 font-mono text-[11px]">
                    <button
                      type="button"
                      onClick={() => onInspect(ev.taskId)}
                      disabled={ev.taskId === '—'}
                      className="font-bold text-[#93c5fd] hover:underline disabled:opacity-60 disabled:cursor-default cursor-pointer"
                    >
                      {ev.taskId}
                    </button>
                    <span aria-hidden="true" className="text-muted/40">·</span>
                    <span className="text-muted">{ev.project}</span>
                    <span aria-hidden="true" className="text-muted/40">·</span>
                    <span className={`font-semibold ${ACTOR_TEXT[ev.actor]}`}>{ev.actor}</span>
                  </div>
                  <p className="leading-snug text-ink-soft">{ev.msg}</p>
                </div>
                <time
                  dateTime={ev.utc}
                  title={ev.utc}
                  className="whitespace-nowrap font-mono text-[11px] text-muted tabular-nums cursor-help"
                >
                  {ev.rel}
                </time>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
