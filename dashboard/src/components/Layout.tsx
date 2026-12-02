import React from 'react';
import { Activity, Download, Link2, LogOut, Shield, ShieldAlert, Smartphone } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';

export type NavTab = 'generate' | 'active' | 'device' | 'findings' | 'export';

interface LayoutProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  activeCount: number;
  children: React.ReactNode;
}

const TABS: Array<{ id: NavTab; label: string; icon: React.FC<{ className?: string }> }> = [
  { id: 'generate', label: 'Generate Link', icon: Link2 },
  { id: 'active', label: 'Active Assessments', icon: Activity },
  { id: 'device', label: 'Device Information', icon: Smartphone },
  { id: 'findings', label: 'Security Findings', icon: ShieldAlert },
  { id: 'export', label: 'Export Report', icon: Download },
];

export const Layout: React.FC<LayoutProps> = ({
  activeTab,
  onSelectTab,
  activeCount,
  children,
}) => {
  const { operator, logout } = useAuth();

  return (
    <div className="min-h-screen bg-[#09090b] text-zinc-100 flex flex-col">
      <header className="border-b border-zinc-800/80 bg-[#0b0b0e] px-4 lg:px-6">
        <div className="max-w-6xl mx-auto h-14 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <Shield className="h-5 w-5 text-emerald-400" />
            <span className="text-sm font-semibold tracking-wide text-zinc-100">HaDack</span>
            <span className="hidden sm:inline text-xs text-zinc-500">
              · Zero-Install Android Security Assessment
            </span>
          </div>

          <div className="flex items-center gap-3 text-xs">
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border ${
                activeCount > 0
                  ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
                  : 'bg-zinc-900 border-zinc-800 text-zinc-400'
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  activeCount > 0 ? 'bg-emerald-400 animate-pulse' : 'bg-zinc-600'
                }`}
              />
              {activeCount > 0 ? `${activeCount} Pending` : 'Ready'}
            </span>

            <span className="hidden sm:inline text-zinc-400">{operator?.email}</span>
            <button
              onClick={logout}
              title="Sign out"
              className="p-1.5 rounded-md text-zinc-400 hover:text-red-400 hover:bg-zinc-800"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>

        <nav className="max-w-6xl mx-auto flex gap-1 overflow-x-auto pb-2">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => onSelectTab(tab.id)}
                className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-medium whitespace-nowrap transition-colors ${
                  active
                    ? 'bg-zinc-800 text-zinc-100 border border-zinc-700'
                    : 'text-zinc-400 hover:text-zinc-200 hover:bg-zinc-900 border border-transparent'
                }`}
              >
                <Icon className={`h-3.5 w-3.5 ${active ? 'text-emerald-400' : 'text-zinc-500'}`} />
                {tab.label}
              </button>
            );
          })}
        </nav>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto p-4 lg:p-6">{children}</main>
    </div>
  );
};
