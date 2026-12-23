import type { HealthFilter } from '../data/dashboardData';
import type { OverviewMetrics } from '../utils/dashboard';

interface OverviewSectionProps {
  metrics: OverviewMetrics;
  onJumpSection: (sectionId: string) => void;
  onFilterJump: (filter: HealthFilter) => void;
}

function Sparkline({ value, maxRef, color }: { value: number; maxRef: number; color: string }) {
  const w = 82;
  const h = 24;
  const ratio = maxRef > 0 ? Math.min(1, Math.max(0, value / maxRef)) : 0;
  const y = value <= 0 ? h - 4 : h - 4 - ratio * (h - 10);

  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} aria-hidden="true" className="shrink-0">
      <line
        x1="0"
        y1={y.toFixed(1)}
        x2={w}
        y2={y.toFixed(1)}
        stroke={color}
        strokeOpacity={value <= 0 ? 0.35 : 0.9}
        strokeWidth="2"
        strokeLinecap="round"
        strokeDasharray={value <= 0 ? '4 4' : undefined}
      />
    </svg>
  );
}

export function OverviewSection({ metrics, onJumpSection, onFilterJump }: OverviewSectionProps) {
  const taskScale = Math.max(1, metrics.totalTasks);

  return (
    <section aria-label="Overview Metrics" className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1.38fr)_minmax(0,1fr)]">
      {/* Left: Queue Overview 2x2 KPI grid */}
      <div className="flex flex-col">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink">Queue Overview</h2>
          <span className="font-mono text-[11px] text-muted">
            {metrics.projectCount} {metrics.projectCount === 1 ? 'workspace' : 'workspaces'}
          </span>
        </div>

        <div className="grid flex-1 grid-cols-1 gap-3.5 sm:grid-cols-2">
          <button
            type="button"
            onClick={() => onJumpSection('projects')}
            className="group flex min-h-[120px] flex-col justify-between rounded-2xl border border-[#94a3b8]/25 bg-gradient-to-br from-[#1b222a] to-[#11161b] p-5 text-left transition-all duration-150 hover:-translate-y-0.5 hover:border-[#94a3b8]/55 cursor-pointer"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-[13px] font-semibold text-ink">Active Projects</span>
              <span className="font-mono text-[11px] text-[#cbd5e1]">Git</span>
            </div>
            <div className="mt-3 flex items-end justify-between gap-3">
              <div className="flex flex-col gap-1.5 font-mono text-[11px] text-muted">
                <span>{metrics.planLockedCount} plan locked</span>
                <Sparkline value={metrics.planLockedCount} maxRef={Math.max(1, metrics.projectCount)} color="#94a3b8" />
              </div>
              <span className="text-[40px] font-bold leading-none tracking-tight text-ink tabular-nums">
                {metrics.projectCount}
              </span>
            </div>
          </button>

          <button
            type="button"
            onClick={() => onFilterJump('IN_PROGRESS')}
            className="group flex min-h-[120px] flex-col justify-between rounded-2xl border border-cyan/20 bg-gradient-to-br from-[#17253a] to-[#111820] p-5 text-left transition-all duration-150 hover:-translate-y-0.5 hover:border-cyan/50 cursor-pointer"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-[13px] font-semibold text-ink">In Progress</span>
              <span className="font-mono text-[11px] text-cyan">Worker</span>
            </div>
            <div className="mt-3 flex items-end justify-between gap-3">
              <div className="flex flex-col gap-1.5 font-mono text-[11px] text-muted">
                <span>{metrics.inProgress > 0 ? 'Worker active' : 'No active tasks'}</span>
                <Sparkline value={metrics.inProgress} maxRef={taskScale} color="#22d3ee" />
              </div>
              <span className="text-[40px] font-bold leading-none tracking-tight text-ink tabular-nums">
                {metrics.inProgress}
              </span>
            </div>
          </button>

          <button
            type="button"
            onClick={() => onFilterJump('AWAITING_REVIEW')}
            className="group flex min-h-[120px] flex-col justify-between rounded-2xl border border-[#8b5cf6]/30 bg-gradient-to-br from-[#221a35] to-[#12151e] p-5 text-left transition-all duration-150 hover:-translate-y-0.5 hover:border-[#8b5cf6]/55 cursor-pointer"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-[13px] font-semibold text-ink">Awaiting Review</span>
              <span className="font-mono text-[11px] text-[#c4b5fd]">Reviewer</span>
            </div>
            <div className="mt-3 flex items-end justify-between gap-3">
              <div className="flex flex-col gap-1.5 font-mono text-[11px] text-muted">
                <span>{metrics.awaitingReview > 0 ? 'Reviewer queue' : 'Queue clear'}</span>
                <Sparkline value={metrics.awaitingReview} maxRef={taskScale} color="#8b5cf6" />
              </div>
              <span className="text-[40px] font-bold leading-none tracking-tight text-ink tabular-nums">
                {metrics.awaitingReview}
              </span>
            </div>
          </button>

          <button
            type="button"
            onClick={() => onFilterJump('PASS')}
            className="group flex min-h-[120px] flex-col justify-between rounded-2xl border border-mint/25 bg-gradient-to-br from-[#102621] to-[#11181c] p-5 text-left transition-all duration-150 hover:-translate-y-0.5 hover:border-mint/55 cursor-pointer"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-[13px] font-semibold text-ink">Completed</span>
              <span className="font-mono text-[11px] text-mint">Passed</span>
            </div>
            <div className="mt-3 flex items-end justify-between gap-3">
              <div className="flex flex-col gap-1.5 font-mono text-[11px] text-muted">
                <span>
                  {metrics.completionRate}% of {metrics.totalTasks} tasks
                </span>
                <Sparkline value={metrics.passedCount} maxRef={taskScale} color="#16e2b3" />
              </div>
              <span className="text-[40px] font-bold leading-none tracking-tight text-ink tabular-nums">
                {metrics.passedCount}
              </span>
            </div>
          </button>
        </div>
      </div>

      {/* Right: Activity & Alerts 2 Tall Focus Cards */}
      <div className="flex flex-col">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink">Activity &amp; Alerts</h2>
          <span className="text-xs text-muted">Live task locks &amp; updates</span>
        </div>

        <div className="grid flex-1 grid-cols-1 gap-3.5 sm:grid-cols-2">
          <button
            type="button"
            onClick={() => onFilterJump('leased')}
            className="flex min-h-[246px] flex-col justify-between rounded-2xl border border-[#facc15]/35 bg-gradient-to-b from-[#2b240d] to-surface p-5 text-left transition-all duration-150 hover:-translate-y-0.5 hover:border-[#facc15]/65 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#facc15]/60 cursor-pointer"
          >
            <div>
              <div className="grid h-16 w-16 place-items-center rounded-2xl border border-[#facc15]/25 bg-[#facc15]/10 shadow-[0_10px_24px_rgba(250,204,21,0.14)]">
                <img
                  src="/assets/icons/lock.png"
                  alt="Active Locks"
                  className="h-[45px] w-[45px] object-contain drop-shadow-[0_4px_10px_rgba(0,0,0,0.45)]"
                  referrerPolicy="no-referrer"
                />
              </div>
              <div className="mt-3.5 text-[15px] font-semibold text-ink">Active Locks</div>
              <p className="mt-1 text-xs leading-relaxed text-muted">
                Tasks currently being worked on or reviewed
              </p>
            </div>
            <div className="mt-4 flex w-full items-end justify-between gap-2">
              <span className="text-[46px] font-bold leading-none tracking-tight text-ink tabular-nums">
                {metrics.activeLeases}
              </span>
              <div className="text-right font-mono text-[11px] leading-relaxed text-muted">
                <div>
                  Worker: <strong className="text-[#fde047]">{metrics.workerLeases}</strong> · Rev:{' '}
                  <strong className="text-[#fde047]">{metrics.reviewerLeases}</strong>
                </div>
                <div>
                  Next timeout:{' '}
                  <strong className={metrics.hasExpiringSoonLease ? 'text-[#fb7185]' : 'text-[#fde047]'}>
                    {metrics.earliestTTL}
                  </strong>
                </div>
              </div>
            </div>
          </button>

          <button
            type="button"
            onClick={() => onFilterJump('pending')}
            className="flex min-h-[246px] flex-col justify-between rounded-2xl border border-rose/35 bg-gradient-to-b from-[#261419] to-surface p-5 text-left transition-all duration-150 hover:-translate-y-0.5 hover:border-rose/65 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose/60 cursor-pointer"
          >
            <div>
              <div className="grid h-16 w-16 place-items-center rounded-2xl border border-rose/25 bg-rose/10 shadow-[0_10px_24px_rgba(244,63,94,0.16)]">
                <img
                  src="/assets/icons/siren.png"
                  alt="Pending Alerts"
                  className="h-[45px] w-[45px] object-contain drop-shadow-[0_4px_10px_rgba(0,0,0,0.45)]"
                  referrerPolicy="no-referrer"
                />
              </div>
              <div className="mt-3.5 text-[15px] font-semibold text-ink">Pending Alerts</div>
              <p className="mt-1 text-xs leading-relaxed text-muted">
                Review updates waiting or retrying
              </p>
            </div>
            <div className="mt-4 flex w-full items-end justify-between gap-2">
              <span className="text-[46px] font-bold leading-none tracking-tight text-ink tabular-nums">
                {metrics.pendingDelivery}
              </span>
              <div className="text-right font-mono text-[11px] leading-relaxed text-muted">
                <div>
                  Failed:{' '}
                  <strong className={metrics.deadLetters > 0 ? 'text-[#fb7185]' : 'text-mint'}>
                    {metrics.deadLetters}
                  </strong>
                </div>
                <div>
                  Mode: <strong className="text-mint">Read-only</strong>
                </div>
              </div>
            </div>
          </button>
        </div>
      </div>
    </section>
  );
}
