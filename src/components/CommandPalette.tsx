import { useEffect, useMemo, useRef, useState } from 'react';
import { Search } from 'lucide-react';
import { NAV_SECTIONS, type ProjectRecord, type TaskRecord } from '../data/dashboardData';
import { searchPaletteItems, type PaletteItem } from '../utils/dashboard';
import { StatusText } from './StatusBadge';

interface CommandPaletteProps {
  open: boolean;
  tasks: TaskRecord[];
  projects: ProjectRecord[];
  onClose: () => void;
  onSelectTask: (taskId: string) => void;
  onSelectRepo: (repoId: string) => void;
  onSelectSection: (sectionId: string) => void;
}

export function CommandPalette({
  open,
  tasks,
  projects,
  onClose,
  onSelectTask,
  onSelectRepo,
  onSelectSection,
}: CommandPaletteProps) {
  const [query, setQuery] = useState('');
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const items = useMemo(
    () => searchPaletteItems(query, tasks, projects, NAV_SECTIONS),
    [query, tasks, projects],
  );

  useEffect(() => {
    if (open) {
      setQuery('');
      setActiveIndex(0);
      const timer = window.setTimeout(() => inputRef.current?.focus(), 20);
      return () => window.clearTimeout(timer);
    }
  }, [open]);

  useEffect(() => {
    setActiveIndex(0);
  }, [query]);

  if (!open) return null;

  const activate = (item: PaletteItem) => {
    onClose();
    if (item.taskId) onSelectTask(item.taskId);
    else if (item.repoId) onSelectRepo(item.repoId);
    else if (item.sectionId) onSelectSection(item.sectionId);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      setActiveIndex((prev) => (items.length ? (prev + 1) % items.length : 0));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActiveIndex((prev) => (items.length ? (prev - 1 + items.length) % items.length : 0));
    } else if (e.key === 'Enter' && items[activeIndex]) {
      e.preventDefault();
      activate(items[activeIndex]);
    }
  };

  const groups: PaletteItem['group'][] = ['Tasks', 'Repositories', 'Sections'];

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Quick Jump Command Palette"
      className="fixed inset-0 z-50 flex items-start justify-center px-4 pt-[10vh]"
      onKeyDown={handleKeyDown}
    >
      <div className="w-full max-w-[560px] overflow-hidden rounded-2xl border border-line-teal bg-[#0e1519] shadow-[0_24px_64px_rgba(0,0,0,0.65)]">
        <div className="flex items-center gap-3 border-b border-line px-4 py-3.5">
          <Search className="h-4 w-4 shrink-0 text-mint" aria-hidden="true" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Quick jump search"
            placeholder="Jump to section, repository, or task ID (e.g. T-104, billing-api)…"
            className="flex-1 bg-transparent text-sm text-ink placeholder:text-muted focus:outline-none"
          />
          <kbd className="rounded border border-line-strong bg-white/[0.04] px-1.5 py-0.5 font-mono text-[10px] text-muted">
            ESC
          </kbd>
        </div>

        <div className="flex max-h-[360px] flex-col gap-0.5 overflow-y-auto p-2">
          {items.length === 0 ? (
            <div className="px-4 py-8 text-center text-sm text-muted">
              No matching tasks, repos, or sections.
            </div>
          ) : (
            groups.map((group) => {
              const groupItems = items.filter((i) => i.group === group);
              if (groupItems.length === 0) return null;
              return (
                <div key={group} className="mb-1">
                  <div className="px-2.5 pb-1 pt-2 text-[10.5px] font-bold uppercase tracking-[0.08em] text-muted">
                    {group}
                  </div>
                  {groupItems.map((item) => {
                    const flatIdx = items.indexOf(item);
                    const selected = flatIdx === activeIndex;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onMouseEnter={() => setActiveIndex(flatIdx)}
                        onClick={() => activate(item)}
                        className={`flex w-full items-center justify-between gap-3 rounded-lg px-2.5 py-2 text-left text-[13px] transition-colors cursor-pointer ${
                          selected ? 'bg-mint/12 text-ink' : 'text-ink-soft hover:bg-white/[0.04]'
                        }`}
                      >
                        <span className="min-w-0 truncate">
                          {item.group === 'Tasks' ? (
                            <>
                              <span className="mr-2 font-mono text-xs font-bold text-mint">
                                {item.sublabel}
                              </span>{' '}
                              {item.label}
                            </>
                          ) : item.group === 'Repositories' ? (
                            <span className="font-mono">{item.label}</span>
                          ) : (
                            <span>{item.label}</span>
                          )}
                        </span>
                        {item.status ? (
                          <StatusText status={item.status} compact />
                        ) : item.group === 'Repositories' ? (
                          <span className="font-mono text-[11px] text-muted shrink-0">
                            Scope repo
                          </span>
                        ) : (
                          <span className="font-mono text-[11px] text-muted shrink-0">
                            {item.sublabel}
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              );
            })
          )}
        </div>

        <div className="flex items-center justify-between gap-3 border-t border-line bg-chrome/60 px-4 py-2 font-mono text-[10.5px] text-muted">
          <div className="flex items-center gap-3">
            <span>
              <kbd className="rounded border border-line-strong bg-white/[0.04] px-1 py-0.5 text-[10px]">↑↓</kbd> Navigate
            </span>
            <span>
              <kbd className="rounded border border-line-strong bg-white/[0.04] px-1 py-0.5 text-[10px]">↵</kbd> Open
            </span>
            <span>
              <kbd className="rounded border border-line-strong bg-white/[0.04] px-1 py-0.5 text-[10px]">Esc</kbd> Close
            </span>
          </div>
          <span aria-live="polite" className="tabular-nums">
            {items.length} {items.length === 1 ? 'result' : 'results'}
          </span>
        </div>
      </div>
    </div>
  );
}
