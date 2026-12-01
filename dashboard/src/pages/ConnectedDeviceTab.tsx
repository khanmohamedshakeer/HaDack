import React from 'react';
import { RefreshCw, Smartphone, XCircle } from 'lucide-react';
import type { Device, ResearchSession } from '../types';

interface ConnectedDeviceTabProps {
  sessions: ResearchSession[];
  devices: Device[];
  loading: boolean;
  onRefresh: () => void;
  onTerminate: (sessionId: string) => void;
  onOpenLiveScreen: () => void;
}

export const ConnectedDeviceTab: React.FC<ConnectedDeviceTabProps> = ({
  sessions,
  devices,
  loading,
  onRefresh,
  onTerminate,
  onOpenLiveScreen,
}) => {
  const activeSessions = sessions.filter((s) => s.status === 'active');

  return (
    <div className="space-y-5 max-w-3xl">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-zinc-100">Connected Android Device</h2>
          <p className="text-xs text-zinc-400 mt-0.5">
            Shows devices that have explicitly approved an active research session.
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
      ) : activeSessions.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-800 bg-[#111115] p-10 text-center">
          <Smartphone className="h-8 w-8 text-zinc-600 mx-auto mb-2" />
          <div className="text-sm font-medium text-zinc-300">No active device connection</div>
          <p className="text-xs text-zinc-500 mt-1">
            Generate an invitation link and approve it on your Android test device to connect.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {activeSessions.map((sess) => {
            const dev = devices.find((d) => d.id === sess.device_id);
            return (
              <div
                key={sess.id}
                className="rounded-xl border border-zinc-800 bg-[#111115] p-5 space-y-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="h-2 w-2 rounded-full bg-emerald-400" />
                      <span className="text-sm font-semibold text-zinc-100">
                        {dev ? `${dev.name} (${dev.manufacturer} ${dev.model})` : 'Authorized Device'}
                      </span>
                    </div>
                    <div className="text-xs text-zinc-400 mt-1">
                      Session: {sess.title} · Approved {sess.approved_at ? new Date(sess.approved_at).toLocaleTimeString() : '—'}
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={onOpenLiveScreen}
                      className="px-3 py-1.5 rounded-lg bg-emerald-600/20 border border-emerald-500/30 text-xs text-emerald-300 hover:bg-emerald-600/30"
                    >
                      Open Live Screen
                    </button>
                    <button
                      onClick={() => onTerminate(sess.id)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-red-500/30 text-xs text-red-400 hover:bg-red-500/10"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Terminate
                    </button>
                  </div>
                </div>

                {dev && (
                  <dl className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 border-t border-zinc-800/80 text-xs">
                    <div>
                      <dt className="text-zinc-500">Android</dt>
                      <dd className="text-zinc-200">
                        {dev.android_version} (API {dev.sdk_int})
                      </dd>
                    </div>
                    <div>
                      <dt className="text-zinc-500">Security Patch</dt>
                      <dd className="font-mono text-zinc-200">{dev.security_patch || 'Unknown'}</dd>
                    </div>
                    <div>
                      <dt className="text-zinc-500">Screen Share</dt>
                      <dd className={sess.screen_sharing_consented ? 'text-emerald-400' : 'text-zinc-400'}>
                        {sess.screen_sharing_consented ? 'Consented' : 'Off'}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-zinc-500">Remote Support</dt>
                      <dd className={sess.remote_support_consented ? 'text-emerald-400' : 'text-zinc-400'}>
                        {sess.remote_support_consented ? 'Consented' : 'View-Only'}
                      </dd>
                    </div>
                  </dl>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
