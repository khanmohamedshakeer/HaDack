import React from 'react';
import { RefreshCw, ShieldAlert } from 'lucide-react';
import type { DeviceAssessment } from '../types';

interface SecurityFindingsTabProps {
  assessments: DeviceAssessment[];
  loading: boolean;
  onRefresh: () => void;
}

export const SecurityFindingsTab: React.FC<SecurityFindingsTabProps> = ({
  assessments,
  loading,
  onRefresh,
}) => {
  return (
    <div className="space-y-5 max-w-4xl">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-zinc-100">Security Findings &amp; Limitations</h2>
          <p className="text-xs text-zinc-400 mt-0.5">
            Verifiable browser transport, secure-context, capability, and version findings.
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
      ) : assessments.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-800 bg-[#111115] p-10 text-center">
          <ShieldAlert className="h-8 w-8 text-zinc-600 mx-auto mb-2" />
          <div className="text-sm font-medium text-zinc-300">No security findings yet</div>
          <p className="text-xs text-zinc-500 mt-1">
            Findings from completed browser assessments will appear here.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {assessments.map((a) => {
            const snap = a.configuration_snapshot as Record<string, unknown>;
            const limitations = Array.isArray(snap.limitations) ? (snap.limitations as string[]) : [];
            return (
              <div key={a.id} className="rounded-xl border border-zinc-800 bg-[#111115] p-5 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <span className="text-sm font-semibold text-zinc-100">
                      Score: {a.security_score}/100
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${
                        a.risk_level === 'critical' || a.risk_level === 'high'
                          ? 'bg-red-500/10 border-red-500/30 text-red-400'
                          : a.risk_level === 'medium'
                          ? 'bg-amber-500/10 border-amber-500/30 text-amber-400'
                          : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
                      }`}
                    >
                      {a.risk_level.toUpperCase()}
                    </span>
                  </div>
                  <span className="text-xs text-zinc-500">
                    {String(snap.browser_name || '')} on {String(snap.os_name || '')}
                  </span>
                </div>

                {a.findings.length === 0 ? (
                  <div className="text-xs text-emerald-400">
                    No security misconfigurations detected in browser-exposed attributes.
                  </div>
                ) : (
                  <div className="space-y-2">
                    {a.findings.map((f) => (
                      <div key={f.id} className="rounded-lg bg-zinc-950 border border-zinc-800 p-3 text-xs space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-zinc-400">{f.rule_id}</span>
                          <span className="font-semibold text-zinc-100">{f.title}</span>
                          <span className="text-[11px] uppercase text-red-400">({f.severity})</span>
                        </div>
                        <p className="text-zinc-400">{f.description}</p>
                        <p className="text-emerald-400/90">Remediation: {f.remediation}</p>
                      </div>
                    ))}
                  </div>
                )}

                {limitations.length > 0 && (
                  <div className="pt-2 border-t border-zinc-800/80 text-[11px] text-zinc-500 space-y-0.5">
                    <div className="font-medium text-zinc-400">Assessment Limitations:</div>
                    {limitations.map((item, idx) => (
                      <div key={idx}>• {item}</div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
