import { useEffect, useId, useRef, useState } from 'react';
import { Bell, Check, ChevronDown, FolderGit2, Pause, Play, RefreshCw, Search, Smartphone, Tag } from 'lucide-react';
import type { ProjectRecord } from '../data/dashboardData';

interface TopbarProps {
  projects: ProjectRecord[];
  scope: string;
  version: string;
  onScopeChange: (nextScope: string) => void;
  refreshRemaining: number;
  refreshInterval: number;
  paused: boolean;
  onTogglePause: () => void;
  onRefreshNow: () => void;
  spinning: boolean;
  pendingOwnerCount: number;
  onOpenPalette: () => void;
  onJumpToApprovals: () => void;
  onOpenPhone: () => void;
}

export function Topbar({
  projects,
  scope,
  version,
  onScopeChange,
  refreshRemaining,
  refreshInterval,
  paused,
  onTogglePause,
  onRefreshNow,
  spinning,
  pendingOwnerCount,
  onOpenPalette,
  onJumpToApprovals,
  onOpenPhone,
}: TopbarProps) {
  const progress = Math.max(0, Math.min(1, refreshRemaining / Math.max(1, refreshInterval)));
  const [menuOpen, setMenuOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const listboxId = useId();

  const options = [
    {
      id: 'ALL',
      label: 'All Projects',
      meta: `${projects.length}`,
      binding: null as ProjectRecord['binding'] | null,
    },
    ...projects.map((p) => ({
      id: p.id,
      label: p.name,
      meta: p.branch,
      binding: p.binding,
    })),
  ];

  const selectedOption = options.find((opt) => opt.id === scope) ?? options[0];
  const triggerLabel =
    selectedOption.id === 'ALL' ? `All Projects (${projects.length})` : selectedOption.label;

  useEffect(() => {
    if (!menuOpen) return;

    const handlePointerDown = (event: PointerEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    };

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        setMenuOpen(false);
        triggerRef.current?.focus();
      }
    };

    document.addEventListener('pointerdown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('pointerdown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [menuOpen]);

  const openMenu = () => {
    const currentIdx = Math.max(
      0,
      options.findIndex((opt) => opt.id === scope),
    );
    setActiveIndex(currentIdx);
    setMenuOpen(true);
  };

  const selectOption = (nextScope: string) => {
    onScopeChange(nextScope);
    setMenuOpen(false);
    triggerRef.current?.focus();
  };

  const handleTriggerKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>) => {
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      if (!menuOpen) {
        openMenu();
      } else {
        setActiveIndex((prev) => (prev + 1) % options.length);
      }
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      if (!menuOpen) {
        openMenu();
      } else {
        setActiveIndex((prev) => (prev - 1 + options.length) % options.length);
      }
    } else if (menuOpen && event.key === 'Home') {
      event.preventDefault();
      setActiveIndex(0);
    } else if (menuOpen && event.key === 'End') {
      event.preventDefault();
      setActiveIndex(options.length - 1);
    } else if (menuOpen && (event.key === 'Enter' || event.key === ' ')) {
      event.preventDefault();
      const target = options[activeIndex];
      if (target) selectOption(target.id);
    } else if (event.key === 'Tab' && menuOpen) {
      setMenuOpen(false);
    }
  };

  return (
    <header className="sticky top-0 z-40 h-16 border-b border-line bg-chrome">
      <div className="flex h-full items-center justify-between gap-2 px-2.5 sm:gap-4 sm:px-5">
        {/* Brand */}
        <a
          href="#overview"
          className="flex items-center gap-1.5 sm:gap-2.5 text-ink whitespace-nowrap shrink-0 transition-opacity hover:opacity-90"
        >
          <span className="grid h-6 w-6 sm:w-7 place-items-center" aria-hidden="true">
            <svg className="h-[18px] w-[22px] sm:h-[20px] sm:w-[26px]" viewBox="0 0 26 20" fill="none">
              <path
                d="M1 11h4l2.5-7 3.8 13 3.2-9.5L17.2 11H25"
                stroke="#16e2b3"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="animate-wave-pulse"
              />
            </svg>
          </span>
          <span className="text-[15.5px] sm:text-[17px] font-bold tracking-tight">Claudex</span>
          <span className="hidden sm:inline font-mono text-[11px] font-semibold text-mint/90">MCP</span>
        </a>

        {/* Controls */}
        <div className="flex items-center gap-1.5 sm:gap-2 min-w-0">
          {/* Project Scope Filter */}
          <div ref={dropdownRef} className="relative flex items-center min-w-0 shrink">
            <button
              ref={triggerRef}
              type="button"
              aria-label="Project Scope"
              aria-haspopup="listbox"
              aria-expanded={menuOpen}
              aria-controls={menuOpen ? listboxId : undefined}
              onClick={() => (menuOpen ? setMenuOpen(false) : openMenu())}
              onKeyDown={handleTriggerKeyDown}
              className={`group flex h-9 w-full max-w-[144px] sm:max-w-none items-center gap-1.5 sm:gap-2 rounded-[10px] border px-2 sm:px-2.5 text-[11.5px] sm:text-xs font-semibold text-ink transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mint/40 cursor-pointer ${
                menuOpen
                  ? 'border-mint/55 bg-mint/[0.11] shadow-[0_0_0_3px_rgba(22,226,179,0.08)]'
                  : 'border-line-teal bg-mint/[0.06] hover:border-mint/50 hover:bg-mint/[0.10]'
              }`}
            >
              <FolderGit2 className="h-3.5 w-3.5 shrink-0 text-mint" aria-hidden="true" />
              <span className="truncate">{triggerLabel}</span>
              <ChevronDown
                className={`ml-auto h-3.5 w-3.5 shrink-0 text-muted transition-transform duration-150 group-hover:text-ink-soft ${
                  menuOpen ? 'rotate-180 text-mint' : ''
                }`}
                aria-hidden="true"
              />
            </button>

            {menuOpen && (
              <div
                id={listboxId}
                role="listbox"
                aria-label="Project Scope options"
                className="absolute right-0 sm:left-0 sm:right-auto top-full z-50 mt-2 w-[228px] sm:w-[252px] origin-top-right sm:origin-top-left rounded-2xl border border-line-strong bg-surface-elevated p-1.5 shadow-[0_18px_48px_rgba(0,0,0,0.68),0_0_0_1px_rgba(255,255,255,0.03)] animate-toast-in"
              >
                {options.map((opt, idx) => {
                  const isSelected = opt.id === scope;
                  const isActive = idx === activeIndex;

                  return (
                    <div key={opt.id}>
                      {idx === 1 && <div className="my-1 border-t border-line" role="separator" />}
                      <button
                        type="button"
                        role="option"
                        aria-selected={isSelected}
                        onMouseEnter={() => setActiveIndex(idx)}
                        onClick={() => selectOption(opt.id)}
                        className={`flex w-full items-center gap-2.5 rounded-[10px] px-2.5 py-2 text-left transition-colors duration-100 cursor-pointer focus-visible:outline-none ${
                          isSelected
                            ? 'bg-mint/[0.12] text-ink'
                            : isActive
                              ? 'bg-white/[0.06] text-ink'
                              : 'text-ink-soft hover:bg-white/[0.06] hover:text-ink'
                        }`}
                      >
                        {opt.id === 'ALL' ? (
                          <FolderGit2 className="h-3.5 w-3.5 shrink-0 text-mint" aria-hidden="true" />
                        ) : (
                          <span
                            className={`h-2 w-2 shrink-0 rounded-full ${
                              opt.binding === 'Plan Locked'
                                ? 'bg-mint shadow-[0_0_6px_rgba(22,226,179,0.55)]'
                                : 'bg-muted/60'
                            }`}
                            aria-hidden="true"
                          />
                        )}
                        {opt.id === 'ALL' ? (
                          <span className="flex min-w-0 flex-1 items-center justify-between gap-2">
                            <span
                              className={`truncate text-[12.5px] leading-snug ${
                                isSelected ? 'font-semibold text-ink' : 'font-medium'
                              }`}
                            >
                              {opt.label}
                            </span>
                            <span className="shrink-0 font-mono text-[10.5px] text-muted tabular-nums">
                              {opt.meta}
                            </span>
                          </span>
                        ) : (
                          <span className="flex min-w-0 flex-1 flex-col">
                            <span
                              className={`truncate text-[12.5px] leading-tight ${
                                isSelected ? 'font-semibold text-ink' : 'font-medium'
                              }`}
                            >
                              {opt.label}
                            </span>
                            <span className="mt-0.5 truncate font-mono text-[10.5px] leading-tight text-muted">
                              {opt.meta}
                            </span>
                          </span>
                        )}
                        <Check
                          className={`h-3.5 w-3.5 shrink-0 transition-opacity ${
                            isSelected ? 'text-mint opacity-100' : 'opacity-0'
                          }`}
                          aria-hidden="true"
                        />
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Search Command Palette Trigger */}
          <button
            type="button"
            onClick={onOpenPalette}
            aria-label="Open quick jump search"
            className="hidden sm:inline-flex h-9 items-center gap-2 rounded-[10px] border border-line bg-surface px-3 text-xs font-medium text-ink-soft transition-colors hover:border-line-teal hover:bg-surface-elevated hover:text-ink whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Search className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
            <span>Search</span>
            <kbd className="rounded border border-line-strong bg-white/[0.04] px-1.5 py-0.5 font-mono text-[10px] text-muted">
              Ctrl K
            </kbd>
          </button>

          {/* Auto-refresh status & controls */}
          <div className="hidden md:flex items-center gap-1.5 rounded-[10px] border border-line bg-surface px-2.5 h-9 text-xs text-muted font-mono tabular-nums whitespace-nowrap shrink-0">
            <span
              className={`h-2 w-2 rounded-full transition-colors ${
                paused ? 'bg-amber' : 'bg-mint shadow-[0_0_8px_rgba(22,226,179,0.75)]'
              }`}
              aria-hidden="true"
            />
            <span className="text-[11px]">{paused ? 'Paused' : `Next ${refreshRemaining}s`}</span>
          </div>

          <button
            type="button"
            onClick={onTogglePause}
            aria-label={paused ? 'Resume auto-refresh' : 'Pause auto-refresh'}
            className="inline-flex h-9 w-9 sm:w-auto items-center justify-center gap-1.5 rounded-[10px] border border-line bg-surface sm:px-2.5 text-xs font-medium text-ink transition-colors hover:border-line-teal hover:text-mint hover:bg-surface-elevated whitespace-nowrap shrink-0 cursor-pointer"
          >
            {paused ? <Play className="h-3.5 w-3.5" aria-hidden="true" /> : <Pause className="h-3.5 w-3.5" aria-hidden="true" />}
            <span className="hidden sm:inline">{paused ? 'Resume' : 'Pause'}</span>
          </button>

          <button
            type="button"
            onClick={onRefreshNow}
            aria-label="Refresh snapshot now"
            title="Refresh snapshot now"
            className="hidden sm:grid h-9 w-9 place-items-center rounded-[10px] border border-line bg-surface text-ink transition-colors hover:border-line-teal hover:text-mint hover:bg-surface-elevated shrink-0 cursor-pointer"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${spinning ? 'animate-spin-once' : ''}`} aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={onOpenPhone}
            aria-label="Open phone access QR"
            title="Monitor from your phone (Tailscale)"
            className="grid h-9 w-9 place-items-center rounded-[10px] border border-line bg-surface text-ink transition-colors hover:border-line-teal hover:text-mint hover:bg-surface-elevated shrink-0 cursor-pointer"
          >
            <Smartphone className="h-4 w-4" aria-hidden="true" />
          </button>

          <button
            type="button"
            onClick={onJumpToApprovals}
            aria-label={`Pending owner approvals: ${pendingOwnerCount}`}
            title="Pending owner approvals"
            className="relative grid h-9 w-9 place-items-center rounded-[10px] border border-line bg-surface text-ink transition-colors hover:border-amber/50 hover:bg-surface-elevated shrink-0 cursor-pointer"
          >
            <Bell className="h-4 w-4" aria-hidden="true" />
            {pendingOwnerCount > 0 && (
              <span className="absolute -right-1 -top-1 grid h-[17px] min-w-[17px] place-items-center rounded-full bg-amber px-1 text-[10px] font-bold text-[#111315] tabular-nums shadow-[0_2px_10px_rgba(234,179,8,0.45)]">
                {pendingOwnerCount}
              </span>
            )}
          </button>

          <div
            className="hidden lg:flex h-9 items-center gap-1.5 rounded-[10px] border border-line bg-surface px-3 font-mono text-[11px] font-medium text-ink-soft tabular-nums whitespace-nowrap shrink-0"
            title={`System version v${version}`}
            aria-label={`System version v${version}`}
          >
            <Tag className="h-3.5 w-3.5 text-mint/85" aria-hidden="true" />
            <span>v{version}</span>
          </div>
        </div>
      </div>

      {/* 2px Auto-Refresh Progress Track */}
      <div className="pointer-events-none absolute inset-x-0 -bottom-px h-[2px] overflow-hidden bg-white/[0.03]" aria-hidden="true">
        <div
          className="h-full w-full origin-left bg-gradient-to-r from-mint/40 via-mint to-cyan transition-transform duration-700 ease-linear"
          style={{ transform: `scaleX(${progress})` }}
        />
      </div>
    </header>
  );
}
