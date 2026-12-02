import React from 'react';
import { Activity, RefreshCw, XCircle } from 'lucide-react';
import type { Device, ResearchSession } from '../types';

interface ActiveAssessmentsTabProps {
  sessions: ResearchSession[];
  devices: Device[];
  loading: boolean;
  onRefresh: () => void;
  onTerminate: (sessionId: string) => void;
}

export const ActiveAssessmentsTab: React.FC<ActiveAssessmentsTabProps> = ({
  sessions,
  devices,
  loading,
  onRefresh,
  onTerminate,
}) => {
  return (
    <div className="space-y-5 max-w-4xl">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-zinc-100">Active &amp; Recent Assessments</h2>
          <p className="text-xs text-zinc-400 mt-0.5">
            Track pending, completed, and terminated zero-install assessment sessions.
          </p>
        </div>
        <button
          onClick={onRefresh}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-zinc-800 bg-zinc-900 hover:bg-zinc-800 text-xs text-zinc-300"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {loading ? (
        <div className="h-32 rounded-xl border border-zinc-800 bg-[#111115] animate-pulse" />
      ) : sessions.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-800 bg-[#111115] p-10 text-center">
          <Activity className="h-8 w-8 text-zinc-600 mx-auto mb-2" />
          <div className="text-sm font-medium text-zinc-300">No assessment sessions yet</div>
          <p className="text-xs text-zinc-500 mt-1">
            Generate an assessment link and open it in an Android or desktop browser.
          </p>
        </div>
      ) : (
        <div className="rounded-xl border border-zinc-800 bg-[#111115] overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-zinc-950/80 border-b border-zinc-800 text-zinc-400">
              <tr>
                <th className="px-4 py-3 font-medium">Session</th>
                <th className="px-4 py-3 font-medium">Device / Browser</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Created</th>
                <th className="px-4 py-3 font-medium text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/70">
              {sessions.map((s) => {
                const dev = devices.find((d) => d.id === s.device_id);
                return (
                  <tr key={s.id} className="hover:bg-zinc-900/40">
                    <td className="px-4 py-3">
                      <div className="font-medium text-zinc-200">{s.title}</div>
                      <div className="text-[11px] font-mono text-zinc-500">{s.id.slice(0, 8)}</div>
                    </td>
                    <td className="px-4 py-3 text-zinc-300">{dev ? dev.name : 'Awaiting recipient'}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] border ${
                          s.status === 'completed' || s.status === 'active'
                            ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
                            : s.status === 'pending_approval'
                            ? 'bg-amber-500/10 border-amber-500/30 text-amber-400'
                            : 'bg-zinc-800 border-zinc-700 text-zinc-400'
                        }`}
                      >
                        {s.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-zinc-400">
                      {new Date(s.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {(s.status === 'pending_approval' || s.status === 'active') && (
                        <button
                          onClick={() => onTerminate(s.id)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-red-500/30 text-red-400 hover:bg-red-500/10"
                        >
                          <XCircle className="h-3 w-3" />
                          Terminate
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
