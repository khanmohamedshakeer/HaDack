import React from 'react';
import { Download, FileText } from 'lucide-react';
import { api } from '../services/api';
import type { DeviceAssessment } from '../types';

interface ExportReportTabProps {
  assessments: DeviceAssessment[];
  loading: boolean;
}

export const ExportReportTab: React.FC<ExportReportTabProps> = ({ assessments, loading }) => {
  return (
    <div className="space-y-5 max-w-4xl">
      <div>
        <h2 className="text-sm font-semibold text-zinc-100">Export Assessment Reports</h2>
        <p className="text-xs text-zinc-400 mt-0.5">
          Download PDF reports containing collected browser/device information, findings, and assessment limitations.
        </p>
      </div>

      {loading ? (
        <div className="h-32 rounded-xl border border-zinc-800 bg-[#111115] animate-pulse" />
      ) : assessments.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-800 bg-[#111115] p-10 text-center">
          <FileText className="h-8 w-8 text-zinc-600 mx-auto mb-2" />
          <div className="text-sm font-medium text-zinc-300">No reports available yet</div>
          <p className="text-xs text-zinc-500 mt-1">
            Complete a zero-install browser assessment to export a PDF report.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {assessments.map((a) => {
            const snap = a.configuration_snapshot as Record<string, unknown>;
            return (
              <div
                key={a.id}
                className="rounded-xl border border-zinc-800 bg-[#111115] p-4 flex flex-wrap items-center justify-between gap-3"
              >
                <div className="text-xs space-y-1">
                  <div className="text-sm font-semibold text-zinc-100">
                    {String(snap.browser_name || 'Browser')} on {String(snap.os_name || 'OS')} — Score{' '}
                    {a.security_score}/100
                  </div>
                  <div className="text-zinc-400">
                    {a.findings.length} finding(s) · {new Date(a.created_at).toLocaleString()}
                  </div>
                </div>

                <button
                  onClick={() => api.downloadAssessmentPdf(a.id)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-medium text-white"
                >
                  <Download className="h-3.5 w-3.5" />
                  Export PDF Report
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
