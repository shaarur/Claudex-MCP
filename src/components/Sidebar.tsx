import {
  Activity,
  CheckSquare,
  Clock,
  FolderGit2,
  HelpCircle,
  LayoutGrid,
  Shield,
} from 'lucide-react';

interface SidebarProps {
  activeSection: string;
  onSelectSection: (sectionId: string) => void;
  onOpenHelp: () => void;
}

const ITEMS = [
  { id: 'overview', label: 'Overview', Icon: LayoutGrid },
  { id: 'approvals', label: 'Pending Approvals', Icon: Shield },
  { id: 'health', label: 'Task Queue & Status', Icon: Activity },
  { id: 'activity', label: 'Activity Feed', Icon: Clock },
  { id: 'reviews', label: 'Review History', Icon: CheckSquare },
  { id: 'projects', label: 'Projects', Icon: FolderGit2 },
] as const;

export function Sidebar({ activeSection, onSelectSection, onOpenHelp }: SidebarProps) {
  return (
    <nav
      aria-label="Primary Navigation"
      className="fixed inset-x-0 bottom-0 z-30 flex h-[60px] flex-row items-center justify-around border-t border-line bg-chrome/[0.98] px-2 md:sticky md:inset-x-auto md:bottom-auto md:top-16 md:h-[calc(100vh-4rem)] md:w-16 md:flex-col md:justify-between md:border-r md:border-t-0 md:px-0 md:py-4"
    >
      <div className="contents md:flex md:flex-col md:items-center md:gap-2.5">
        {ITEMS.map(({ id, label, Icon }) => {
          const isActive = activeSection === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => onSelectSection(id)}
              aria-label={label}
              aria-current={isActive ? 'page' : undefined}
              title={label}
              className={`group relative grid h-10 w-10 place-items-center rounded-xl transition-all duration-150 cursor-pointer ${
                isActive
                  ? 'bg-gradient-to-br from-[#19e6b8] to-mint-deep text-[#061915] shadow-[0_6px_18px_rgba(22,226,179,0.3)]'
                  : 'text-muted hover:bg-white/[0.06] hover:text-ink'
              }`}
            >
              <Icon className="h-[18px] w-[18px]" aria-hidden="true" />
              <span className="pointer-events-none fixed left-auto top-auto hidden -translate-x-1 rounded-lg border border-line-teal bg-[#172328] px-2.5 py-1 text-[11px] font-semibold text-ink opacity-0 shadow-lg transition-all duration-150 group-hover:translate-x-0 group-hover:opacity-100 md:absolute md:left-[52px] md:top-1/2 md:block md:-translate-y-1/2 whitespace-nowrap z-50">
                {label}
              </span>
            </button>
          );
        })}
      </div>

      <div className="contents md:flex md:flex-col md:items-center">
        <button
          type="button"
          onClick={onOpenHelp}
          aria-label="Shortcuts and Read-Only Mode"
          title="Shortcuts & Read-Only Mode (?)"
          className="group relative grid h-10 w-10 place-items-center rounded-xl text-muted transition-colors hover:bg-white/[0.06] hover:text-ink cursor-pointer"
        >
          <HelpCircle className="h-[18px] w-[18px]" aria-hidden="true" />
          <span className="pointer-events-none hidden -translate-x-1 rounded-lg border border-line-teal bg-[#172328] px-2.5 py-1 text-[11px] font-semibold text-ink opacity-0 shadow-lg transition-all duration-150 group-hover:translate-x-0 group-hover:opacity-100 md:absolute md:left-[52px] md:top-1/2 md:block md:-translate-y-1/2 whitespace-nowrap z-50">
            Shortcuts (?)
          </span>
        </button>
      </div>
    </nav>
  );
}
