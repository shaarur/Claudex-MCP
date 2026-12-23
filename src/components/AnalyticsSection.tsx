import { useState } from 'react';
import type { ChartRange, TaskRecord, TaskStatus } from '../data/dashboardData';
import {
  buildReviewChartSeries,
  buildSmoothSplinePath,
  computeChartTotals,
  computeStatusBreakdown,
} from '../utils/dashboard';

interface AnalyticsSectionProps {
  tasks: TaskRecord[];
  range: ChartRange;
  onRangeChange: (nextRange: ChartRange) => void;
  showPassSeries: boolean;
  onTogglePassSeries: () => void;
  onFilterByStatus: (status: TaskStatus) => void;
}

const RANGES: { id: ChartRange; label: string }[] = [
  { id: 'daily', label: 'Daily' },
  { id: 'weekly', label: 'Weekly' },
  { id: 'monthly', label: 'Monthly' },
];

export function AnalyticsSection({
  tasks,
  range,
  onRangeChange,
  showPassSeries,
  onTogglePassSeries,
  onFilterByStatus,
}: AnalyticsSectionProps) {
  const [activeIdx, setActiveIdx] = useState(0);
  const [tooltipVisible, setTooltipVisible] = useState(false);
  const [hoveredStatus, setHoveredStatus] = useState<TaskStatus | null>(null);

  const points = buildReviewChartSeries(tasks, range);
  const totals = computeChartTotals(points);
  const clampedIdx = Math.max(0, Math.min(activeIdx, points.length - 1));

  // Area chart geometry
  const w = 660;
  const h = 228;
  const padL = 34;
  const padR = 20;
  const padT = 22;
  const padB = 34;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;
  const baseY = padT + plotH;
  const maxVal = Math.max(...points.map((p) => Math.max(p.reports, p.pass)), 3);
  const step = plotW / Math.max(1, points.length - 1);

  const mapCoords = (key: 'reports' | 'pass') =>
    points.map((p, i) => ({
      x: padL + i * step,
      y: padT + plotH - (p[key] / maxVal) * (plotH * 0.9),
      val: p[key],
      lbl: p.lbl,
    }));

  const repCoords = mapCoords('reports');
  const passCoords = mapCoords('pass');
  const repLine = buildSmoothSplinePath(repCoords);
  const repArea =
    repCoords.length > 0
      ? `${repLine} L ${repCoords[repCoords.length - 1].x.toFixed(1)},${baseY.toFixed(1)} L ${repCoords[0].x.toFixed(1)},${baseY.toFixed(1)} Z`
      : '';
  const passLine = buildSmoothSplinePath(passCoords);
  const activeRep = repCoords[clampedIdx];
  const activePass = passCoords[clampedIdx];
  const activePoint = points[clampedIdx];

  // Donut geometry
  const breakdown = computeStatusBreakdown(tasks);
  const totalTasks = tasks.length;
  const size = 192;
  const cx = size / 2;
  const cy = size / 2;
  const r = 70;
  const sw = 16;
  const circ = 2 * Math.PI * r;
  const nonZero = breakdown.filter((s) => s.count > 0);
  const gap = nonZero.length > 1 ? 14 : 0;

  let offset = 0;
  const arcs = nonZero.map((seg) => {
    const segLen = (seg.count / Math.max(1, totalTasks)) * circ;
    const drawLen = Math.max(2, segLen - gap);
    const shift = offset + gap / 2;
    offset += segLen;
    return { ...seg, drawLen, shift };
  });

  const activeSeg = breakdown.find((s) => s.key === hoveredStatus);
  const centerMain = activeSeg ? activeSeg.count : totalTasks;
  const centerSub = activeSeg ? `${activeSeg.label} (${activeSeg.pct}%)` : 'Total Tasks';

  return (
    <section
      aria-label="Analytics Charts"
      className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]"
    >
      {/* Left: Area Chart */}
      <div className="rounded-2xl border border-[#8b5cf6]/25 bg-surface p-5 sm:p-6 transition-colors hover:border-[#8b5cf6]/45">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-ink">Review Activity</h2>
            <div className="mt-1 flex flex-wrap items-center gap-3 font-mono text-[11px] text-muted tabular-nums">
              <span>
                Reviews <strong className="text-[#c4b5fd]">{totals.totalReports}</strong>
              </span>
              <span aria-hidden="true">·</span>
              <span>
                Passed <strong className="text-mint">{totals.totalPass}</strong>
              </span>
              <span aria-hidden="true">·</span>
              <span>
                Pass rate <strong className="text-ink-soft">{totals.passRate}%</strong>
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onTogglePassSeries}
              aria-pressed={showPassSeries}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11.5px] font-semibold transition-colors cursor-pointer whitespace-nowrap ${
                showPassSeries
                  ? 'border-mint/35 bg-mint/10 text-mint'
                  : 'border-line bg-white/[0.025] text-muted hover:text-ink'
              }`}
            >
              <span className="h-[3px] w-2.5 rounded-full bg-mint" aria-hidden="true" />
              Passed Line
            </button>

            <div
              role="tablist"
              aria-label="Chart range"
              className="inline-flex items-center gap-0.5 rounded-[10px] border border-line bg-white/[0.03] p-0.5"
            >
              {RANGES.map((item) => {
                const active = range === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => onRangeChange(item.id)}
                    className={`rounded-[7px] px-2.5 py-1 text-[11.5px] font-semibold transition-colors cursor-pointer whitespace-nowrap ${
                      active
                        ? 'bg-[#8b5cf6]/20 text-[#c4b5fd]'
                        : 'text-muted hover:text-ink'
                    }`}
                  >
                    {item.label}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        <div
          className="relative mt-3 w-full"
          onMouseLeave={() => setTooltipVisible(false)}
        >
          <svg
            viewBox={`0 0 ${w} ${h}`}
            className="block h-[232px] w-full cursor-crosshair touch-pan-y"
            role="img"
            aria-label="Throughput and Review Activity chart"
          >
            <defs>
              <linearGradient id="violetAreaGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#8b5cf6" stopOpacity="0.3" />
                <stop offset="100%" stopColor="#8b5cf6" stopOpacity="0.01" />
              </linearGradient>
            </defs>

            {[0, 0.33, 0.66, 1].map((f) => {
              const gy = padT + plotH - f * (plotH * 0.9);
              const lv = Math.round(f * maxVal);
              return (
                <g key={f}>
                  <line
                    x1={padL}
                    y1={gy}
                    x2={w - padR}
                    y2={gy}
                    stroke="rgba(255,255,255,0.055)"
                    strokeDasharray="3 4"
                  />
                  <text
                    x={padL - 8}
                    y={gy + 3.5}
                    fill="#8ca3aa"
                    fontSize="10"
                    textAnchor="end"
                    fontFamily="ui-monospace, Consolas, Menlo, monospace"
                  >
                    {lv}
                  </text>
                </g>
              );
            })}

            <line
              x1={activeRep.x}
              y1={padT}
              x2={activeRep.x}
              y2={baseY}
              stroke="rgba(139,92,246,0.45)"
              strokeWidth="1.2"
              strokeDasharray="3 4"
            />

            <path d={repArea} fill="url(#violetAreaGrad)" />
            <path
              d={repLine}
              fill="none"
              stroke="#8b5cf6"
              strokeWidth="2.4"
              strokeLinecap="round"
            />

            {showPassSeries && (
              <path
                d={passLine}
                fill="none"
                stroke="#16e2b3"
                strokeWidth="2"
                strokeDasharray="5 4"
                strokeLinecap="round"
              />
            )}

            <circle
              cx={activeRep.x}
              cy={activeRep.y}
              r="5"
              fill="#080d0f"
              stroke="#8b5cf6"
              strokeWidth="2.5"
            />
            {showPassSeries && (
              <circle
                cx={activePass.x}
                cy={activePass.y}
                r="4"
                fill="#080d0f"
                stroke="#16e2b3"
                strokeWidth="2.2"
              />
            )}

            {repCoords.map((c, i) => (
              <text
                key={c.lbl}
                x={c.x}
                y={h - 10}
                fill={i === clampedIdx ? '#eef5f6' : '#8ca3aa'}
                fontSize="11"
                fontWeight={i === clampedIdx ? '700' : '400'}
                textAnchor="middle"
                fontFamily="system-ui, -apple-system, sans-serif"
              >
                {c.lbl}
              </text>
            ))}

            {repCoords.map((c, i) => (
              <rect
                key={`hit-${c.lbl}`}
                x={c.x - step / 2}
                y={0}
                width={step}
                height={h}
                fill="transparent"
                onMouseEnter={() => {
                  setActiveIdx(i);
                  setTooltipVisible(true);
                }}
                onClick={() => {
                  setActiveIdx(i);
                  setTooltipVisible(true);
                }}
              />
            ))}
          </svg>

          {/* Tooltip */}
          <div
            role="status"
            style={{
              left: `clamp(8px, calc(${(activeRep.x / w) * 100}% - 68px), calc(100% - 148px))`,
            }}
            className={`pointer-events-none absolute top-2 z-10 min-w-[136px] rounded-[10px] border border-[#8b5cf6]/35 bg-[#0f141c]/95 px-3 py-2 text-[11.5px] shadow-xl transition-opacity duration-150 ${
              tooltipVisible ? 'opacity-100' : 'opacity-0'
            }`}
          >
            <div className="mb-1 font-bold text-ink">{activePoint.lbl}</div>
            <div className="flex justify-between gap-3 font-mono text-ink-soft tabular-nums">
              <span className="text-[#c4b5fd]">Reviews</span>
              <strong>{activePoint.reports}</strong>
            </div>
            {showPassSeries && (
              <div className="mt-0.5 flex justify-between gap-3 font-mono text-ink-soft tabular-nums">
                <span className="text-mint">Passed</span>
                <strong>{activePoint.pass}</strong>
              </div>
            )}
          </div>

          {totals.totalReports === 0 && (
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
              <span className="rounded-lg border border-dashed border-line-strong bg-surface/90 px-3.5 py-2 text-xs text-muted">
                No review verdicts recorded yet.
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Right: Donut Chart */}
      <div className="rounded-2xl border border-cyan/20 bg-surface p-5 sm:p-6 transition-colors hover:border-cyan/40">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink">Task Status Breakdown</h2>
          <span className="text-xs text-muted">Click a slice to filter table</span>
        </div>

        <div className="mt-5 grid grid-cols-1 items-center gap-4 sm:grid-cols-[minmax(0,1fr)_192px]">
          <div className="flex flex-col gap-1">
            {breakdown.map((seg) => {
              const isDimmed = hoveredStatus !== null && hoveredStatus !== seg.key;
              const isActive = hoveredStatus === seg.key;
              return (
                <button
                  key={seg.key}
                  type="button"
                  onMouseEnter={() => setHoveredStatus(seg.key)}
                  onMouseLeave={() => setHoveredStatus(null)}
                  onFocus={() => setHoveredStatus(seg.key)}
                  onBlur={() => setHoveredStatus(null)}
                  onClick={() => onFilterByStatus(seg.key)}
                  className={`flex items-center justify-between gap-3 rounded-lg border px-2.5 py-1.5 text-left transition-all duration-150 cursor-pointer ${
                    isActive
                      ? 'border-line-strong bg-white/[0.05]'
                      : 'border-transparent hover:bg-white/[0.04]'
                  } ${isDimmed ? 'opacity-35' : 'opacity-100'}`}
                >
                  <span className="flex items-center gap-2.5 min-w-0">
                    <span
                      className="h-1 w-3 rounded-full shrink-0"
                      style={{ backgroundColor: seg.color }}
                      aria-hidden="true"
                    />
                    <span className="truncate text-xs font-medium text-ink-soft">{seg.label}</span>
                  </span>
                  <span className="font-mono text-[13px] font-bold text-ink tabular-nums">
                    {seg.count}
                  </span>
                </button>
              );
            })}
          </div>

          <div className="mx-auto flex items-center justify-center">
            <svg
              viewBox={`0 0 ${size} ${size}`}
              width={size}
              height={size}
              role="img"
              aria-label="Task Status Breakdown donut chart"
            >
              <circle
                cx={cx}
                cy={cy}
                r={r}
                fill="none"
                stroke="#182428"
                strokeWidth={sw}
              />
              {arcs.map((seg) => {
                const isDimmed = hoveredStatus !== null && hoveredStatus !== seg.key;
                const isActive = hoveredStatus === seg.key;
                return (
                  <circle
                    key={seg.key}
                    cx={cx}
                    cy={cy}
                    r={r}
                    fill="none"
                    stroke={seg.color}
                    strokeWidth={isActive ? sw + 3 : sw}
                    strokeLinecap="round"
                    strokeDasharray={`${seg.drawLen.toFixed(2)} ${circ.toFixed(2)}`}
                    strokeDashoffset={(-seg.shift).toFixed(2)}
                    opacity={isDimmed ? 0.25 : 1}
                    transform={`rotate(-90 ${cx} ${cy})`}
                    className="cursor-pointer transition-opacity duration-150"
                    onMouseEnter={() => setHoveredStatus(seg.key)}
                    onMouseLeave={() => setHoveredStatus(null)}
                    onClick={() => onFilterByStatus(seg.key)}
                  />
                );
              })}
              <text
                x={cx}
                y={cy - 2}
                fill="#eef5f6"
                fontSize="30"
                fontWeight="700"
                textAnchor="middle"
                fontFamily="system-ui, -apple-system, sans-serif"
              >
                {centerMain}
              </text>
              <text
                x={cx}
                y={cy + 18}
                fill="#8ca3aa"
                fontSize="10.5"
                fontWeight="600"
                textAnchor="middle"
                fontFamily="system-ui, -apple-system, sans-serif"
              >
                {totalTasks === 0 ? 'No tasks yet' : centerSub}
              </text>
            </svg>
          </div>
        </div>
      </div>
    </section>
  );
}
