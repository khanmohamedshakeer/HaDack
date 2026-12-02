import React from 'react';
import { RefreshCw, Smartphone } from 'lucide-react';
import type { DeviceAssessment } from '../types';

interface DeviceInformationTabProps {
  assessments: DeviceAssessment[];
  loading: boolean;
  onRefresh: () => void;
}

export const DeviceInformationTab: React.FC<DeviceInformationTabProps> = ({
  assessments,
  loading,
  onRefresh,
}) => {
  return (
    <div className="space-y-5 max-w-4xl">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-zinc-100">Collected Device Information</h2>
          <p className="text-xs text-zinc-400 mt-0.5">
            Browser-exposed OS, screen, viewport, secure-context, WebRTC, and security feature data.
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
          <Smartphone className="h-8 w-8 text-zinc-600 mx-auto mb-2" />
          <div className="text-sm font-medium text-zinc-300">No device telemetry collected yet</div>
          <p className="text-xs text-zinc-500 mt-1">
            When a recipient completes a browser assessment, collected telemetry appears here.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {assessments.map((a) => {
            const snap = a.configuration_snapshot as Record<string, unknown>;
            const features = (snap.security_features || {}) as Record<string, boolean>;
            const conn = (snap.connection_info || null) as Record<string, unknown> | null;
            return (
              <div key={a.id} className="rounded-xl border border-zinc-800 bg-[#111115] p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800/80 pb-3">
                  <div className="text-sm font-semibold text-zinc-100">
                    {String(snap.browser_name || 'Browser')} {String(snap.browser_version || '')} on{' '}
                    {String(snap.os_name || 'OS')} {String(snap.os_version || '')}
                  </div>
                  <div className="text-xs text-zinc-500">{new Date(a.created_at).toLocaleString()}</div>
                </div>

                <dl className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  <div>
                    <dt className="text-zinc-500">Screen</dt>
                    <dd className="text-zinc-200 font-mono">{String(snap.screen_dimensions || '—')}</dd>
                  </div>
                  <div>
                    <dt className="text-zinc-500">Viewport</dt>
                    <dd className="text-zinc-200 font-mono">{String(snap.viewport_dimensions || '—')}</dd>
                  </div>
                  <div>
                    <dt className="text-zinc-500">HTTPS / Secure Context</dt>
                    <dd className={snap.is_secure_context && snap.https_used ? 'text-emerald-400' : 'text-red-400'}>
                      {snap.https_used ? 'HTTPS' : 'HTTP'} / {snap.is_secure_context ? 'Secure' : 'Insecure'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-zinc-500">WebRTC Support</dt>
                    <dd className={snap.webrtc_supported ? 'text-emerald-400' : 'text-amber-400'}>
                      {snap.webrtc_supported ? 'Supported' : 'Unavailable'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-zinc-500">Platform</dt>
                    <dd className="text-zinc-300 font-mono">{String(snap.platform || '—')}</dd>
                  </div>
                  <div>
                    <dt className="text-zinc-500">Pixel Ratio</dt>
                    <dd className="text-zinc-300 font-mono">{String(snap.device_pixel_ratio || '1')}</dd>
                  </div>
                  <div>
                    <dt className="text-zinc-500">Connection</dt>
                    <dd className="text-zinc-300 font-mono">
                      {conn?.effective_type ? `${conn.effective_type} (${conn.rtt_ms ?? '?'}ms)` : 'Not exposed'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-zinc-500">Session ID</dt>
                    <dd className="text-zinc-400 font-mono truncate">{a.session_id || '—'}</dd>
                  </div>
                </dl>

                <div className="flex flex-wrap gap-2 pt-1 text-[11px]">
                  {Object.entries(features).map(([k, v]) => (
                    <span
                      key={k}
                      className={`px-2 py-0.5 rounded border ${
                        v
                          ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-300'
                          : 'bg-zinc-900 border-zinc-800 text-zinc-500'
                      }`}
                    >
                      {k}: {v ? 'yes' : 'no'}
                    </span>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
