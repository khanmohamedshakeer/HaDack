import React, { useEffect, useState } from 'react';
import { Download, Play, ShieldAlert } from 'lucide-react';
import { api } from '../services/api';
import type { Device, DeviceAssessment } from '../types';

interface SecurityTestingTabProps {
  devices: Device[];
}

export const SecurityTestingTab: React.FC<SecurityTestingTabProps> = ({ devices }) => {
  const [assessments, setAssessments] = useState<DeviceAssessment[]>([]);
  const [selectedDeviceId, setSelectedDeviceId] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [config, setConfig] = useState({
    developer_options_enabled: false,
    usb_debugging_enabled: false,
    adb_over_network_enabled: false,
    unknown_sources_enabled: false,
    screen_lock_enabled: true,
    device_encrypted: true,
    selinux_mode: 'enforcing',
    play_protect_enabled: true,
    verified_boot_state: 'green',
    is_rooted_or_unlocked: false,
  });

  const loadAssessments = async () => {
    setLoading(true);
    try {
      const data = await api.listAssessments();
      setAssessments(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load assessments');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAssessments();
  }, []);

  useEffect(() => {
    if (devices.length > 0 && !selectedDeviceId) {
      setSelectedDeviceId(devices[0].id);
    }
  }, [devices, selectedDeviceId]);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    const device = devices.find((d) => d.id === selectedDeviceId);
    if (!device) return;
    setRunning(true);
    setError(null);
    try {
      await api.submitAssessment({
        device_id: device.id,
        android_version: device.android_version,
        sdk_int: device.sdk_int,
        security_patch: device.security_patch || undefined,
        configuration: config,
        permissions: [],
        diagnostic_logs: [
          {
            timestamp: new Date().toISOString(),
            level: 'INFO',
            tag: 'HaDackSecurityTest',
            message: `Assessment recorded for ${device.manufacturer} ${device.model}`,
          },
        ],
      });
      await loadAssessments();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Assessment failed');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-5 max-w-4xl">
      <div>
        <h2 className="text-sm font-semibold text-zinc-100">Security Testing & Findings</h2>
        <p className="text-xs text-zinc-400 mt-0.5">
          Evaluate connected Android device posture, record findings/evidence, and export PDF reports.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-400">
          {error}
        </div>
      )}

      {devices.length > 0 && (
        <form onSubmit={handleRun} className="rounded-xl border border-zinc-800 bg-[#111115] p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <select
              value={selectedDeviceId}
              onChange={(e) => setSelectedDeviceId(e.target.value)}
              className="rounded-lg bg-zinc-950 border border-zinc-800 px-3 py-1.5 text-xs text-zinc-100"
            >
              {devices.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.model} · Android {d.android_version})
                </option>
              ))}
            </select>

            <button
              type="submit"
              disabled={running}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-xs font-medium text-white"
            >
              <Play className="h-3.5 w-3.5" />
              {running ? 'Evaluating...' : 'Run Security Check'}
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
            {(
              [
                ['developer_options_enabled', 'Developer Options'],
                ['usb_debugging_enabled', 'USB Debugging'],
                ['adb_over_network_enabled', 'ADB Over Network'],
                ['unknown_sources_enabled', 'Unknown Sources'],
                ['screen_lock_enabled', 'Screen Lock'],
                ['device_encrypted', 'Storage Encrypted'],
                ['play_protect_enabled', 'Play Protect'],
                ['is_rooted_or_unlocked', 'Rooted / Unlocked'],
              ] as const
            ).map(([key, label]) => (
              <label
                key={key}
                className="flex items-center gap-2 rounded-lg bg-zinc-950 border border-zinc-800 px-3 py-2 cursor-pointer"
              >
                <input
                  type="checkbox"
                  checked={Boolean(config[key])}
                  onChange={(e) => setConfig({ ...config, [key]: e.target.checked })}
                  className="accent-emerald-500"
                />
                <span className="text-zinc-300">{label}</span>
              </label>
            ))}
          </div>
        </form>
      )}

      {loading ? (
        <div className="h-32 rounded-xl border border-zinc-800 bg-[#111115] animate-pulse" />
      ) : assessments.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-800 bg-[#111115] p-10 text-center">
          <ShieldAlert className="h-8 w-8 text-zinc-600 mx-auto mb-2" />
          <div className="text-sm font-medium text-zinc-300">No security assessments yet</div>
          <p className="text-xs text-zinc-500 mt-1">
            Connect an Android device and run a security check to record findings and evidence.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {assessments.map((a) => (
            <div key={a.id} className="rounded-xl border border-zinc-800 bg-[#111115] p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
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
                  <span className="text-xs text-zinc-500">
                    Android {a.android_version} · {new Date(a.created_at).toLocaleString()}
                  </span>
                </div>

                <button
                  onClick={() => api.downloadAssessmentPdf(a.id)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-zinc-700 bg-zinc-900 hover:bg-zinc-800 text-xs text-zinc-200"
                >
                  <Download className="h-3.5 w-3.5" />
                  Export PDF
                </button>
              </div>

              {a.findings.length > 0 && (
                <div className="space-y-2 pt-2 border-t border-zinc-800/80">
                  {a.findings.map((f) => (
                    <div key={f.id} className="rounded-lg bg-zinc-950 border border-zinc-800/80 p-3 text-xs space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-zinc-400">{f.rule_id}</span>
                        <span className="font-semibold text-zinc-100">{f.title}</span>
                        <span className="text-[11px] uppercase text-red-400">({f.severity})</span>
                      </div>
                      <p className="text-zinc-400">{f.description}</p>
                      <p className="text-zinc-500 font-mono text-[11px]">
                        Evidence: {JSON.stringify(f.evidence)}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
