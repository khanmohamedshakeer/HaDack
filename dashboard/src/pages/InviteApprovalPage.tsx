import React, { useEffect, useState } from 'react';
import { CheckCircle2, Shield, ShieldAlert, XCircle } from 'lucide-react';
import { api } from '../services/api';
import type { DeviceAssessment, InvitationVerifyResponse } from '../types';

interface InviteApprovalPageProps {
  token: string;
}

interface NavigatorUAData {
  brands?: Array<{ brand: string; version: string }>;
  platform?: string;
  getHighEntropyValues?: (hints: string[]) => Promise<{
    platformVersion?: string;
    fullVersionList?: Array<{ brand: string; version: string }>;
  }>;
}

interface NetworkInformationLike {
  effectiveType?: string;
  downlink?: number;
  rtt?: number;
  saveData?: boolean;
}

async function collectBrowserTelemetry(token: string) {
  const ua = navigator.userAgent;
  const uaData = (navigator as Navigator & { userAgentData?: NavigatorUAData }).userAgentData;

  let browserName = 'Unknown Browser';
  let browserVersion: string | undefined;
  let osName = 'Unknown OS';
  let osVersion: string | undefined;

  if (uaData?.brands?.length) {
    const preferred = uaData.brands.find(
      (b) => !b.brand.includes('Not') && !b.brand.includes('Chromium')
    ) || uaData.brands[0];
    browserName = preferred.brand;
    browserVersion = preferred.version;
  } else if (ua.includes('Firefox/')) {
    browserName = 'Firefox';
    browserVersion = ua.split('Firefox/')[1]?.split(' ')[0];
  } else if (ua.includes('Edg/')) {
    browserName = 'Edge';
    browserVersion = ua.split('Edg/')[1]?.split(' ')[0];
  } else if (ua.includes('Chrome/')) {
    browserName = 'Chrome';
    browserVersion = ua.split('Chrome/')[1]?.split(' ')[0];
  } else if (ua.includes('Safari/') && !ua.includes('Chrome/')) {
    browserName = 'Safari';
    browserVersion = ua.split('Version/')[1]?.split(' ')[0];
  }

  if (ua.includes('Android')) {
    osName = 'Android';
    const match = ua.match(/Android\s+([0-9.]+)/);
    osVersion = match?.[1];
  } else if (ua.includes('Windows')) {
    osName = 'Windows';
  } else if (ua.includes('Mac OS X')) {
    osName = 'macOS';
  } else if (ua.includes('Linux')) {
    osName = 'Linux';
  }

  if (uaData?.getHighEntropyValues) {
    try {
      const high = await uaData.getHighEntropyValues(['platformVersion', 'fullVersionList']);
      if (high.platformVersion && osName === 'Android') {
        osVersion = high.platformVersion;
      }
      const fullBrand = high.fullVersionList?.find(
        (b) => !b.brand.includes('Not') && !b.brand.includes('Chromium')
      );
      if (fullBrand) {
        browserName = fullBrand.brand;
        browserVersion = fullBrand.version;
      }
    } catch {
      // ignore if user-agent client hints are restricted
    }
  }

  const conn = (navigator as Navigator & { connection?: NetworkInformationLike }).connection;

  return {
    invitation_token: token,
    browser_name: browserName,
    browser_version: browserVersion,
    os_name: osName,
    os_version: osVersion,
    platform: uaData?.platform || navigator.platform || undefined,
    user_agent: ua.slice(0, 512),
    screen_width: window.screen?.width || 0,
    screen_height: window.screen?.height || 0,
    viewport_width: window.innerWidth || 0,
    viewport_height: window.innerHeight || 0,
    device_pixel_ratio: window.devicePixelRatio || 1,
    is_secure_context: Boolean(window.isSecureContext),
    https_used: window.location.protocol === 'https:',
    webrtc_supported: typeof RTCPeerConnection !== 'undefined',
    connection_info: conn
      ? {
          effective_type: conn.effectiveType,
          downlink_mbps: typeof conn.downlink === 'number' ? conn.downlink : undefined,
          rtt_ms: typeof conn.rtt === 'number' ? conn.rtt : undefined,
          save_data: typeof conn.saveData === 'boolean' ? conn.saveData : undefined,
        }
      : undefined,
    security_features: {
      web_crypto: Boolean(window.crypto && window.crypto.subtle),
      service_worker: 'serviceWorker' in navigator,
      webauthn: typeof window.PublicKeyCredential !== 'undefined',
      permissions_api: 'permissions' in navigator,
      clipboard_api: Boolean(navigator.clipboard),
      cookies_enabled: Boolean(navigator.cookieEnabled),
    },
  };
}

export const InviteApprovalPage: React.FC<InviteApprovalPageProps> = ({ token }) => {
  const [invite, setInvite] = useState<InvitationVerifyResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [stopped, setStopped] = useState(false);
  const [assessment, setAssessment] = useState<DeviceAssessment | null>(null);

  useEffect(() => {
    api
      .verifyInvitation(token)
      .then((data) => setInvite(data))
      .catch((err) => setError(err instanceof Error ? err.message : 'Invalid or expired invitation'))
      .finally(() => setLoading(false));
  }, [token]);

  const handleStartAssessment = async () => {
    setRunning(true);
    setError(null);
    try {
      const payload = await collectBrowserTelemetry(token);
      if (stopped) return;
      const result = await api.submitBrowserAssessment(payload);
      setAssessment(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Assessment failed');
    } finally {
      setRunning(false);
    }
  };

  const handleStop = () => {
    setStopped(true);
    setRunning(false);
  };

  return (
    <div className="min-h-screen bg-[#09090b] flex items-center justify-center p-4">
      <div className="w-full max-w-lg rounded-2xl border border-zinc-800 bg-[#111115] p-6 space-y-5">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400">
            <Shield className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-base font-semibold text-zinc-100">
              HaDack Zero-Install Security Assessment
            </h1>
            <p className="text-xs text-zinc-400">Transparent Browser-Based Security Check</p>
          </div>
        </div>

        {loading && <div className="text-xs text-zinc-400">Verifying single-use assessment link...</div>}

        {error && (
          <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-400">
            {error}
          </div>
        )}

        {stopped && !assessment && (
          <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-4 text-xs text-zinc-300">
            Assessment stopped by recipient. No browser telemetry was submitted.
          </div>
        )}

        {invite && !stopped && !assessment && (
          <div className="space-y-4">
            <div className="rounded-xl bg-zinc-950 border border-zinc-800 p-4 space-y-2 text-xs">
              <div>
                <span className="text-zinc-500">Session Title:</span>{' '}
                <span className="text-zinc-100 font-medium">{invite.title}</span>
              </div>
              <div>
                <span className="text-zinc-500">Requested By:</span>{' '}
                <span className="text-zinc-200">{invite.operator_name}</span>
              </div>
              <div>
                <span className="text-zinc-500">Purpose:</span>
                <p className="text-zinc-300 mt-1">{invite.purpose}</p>
              </div>
            </div>

            <div className="rounded-xl border border-zinc-800 bg-zinc-950/70 p-4 space-y-2 text-xs text-zinc-400">
              <div className="font-semibold text-zinc-200">Assessment Disclosure</div>
              <p>
                With your consent, this page collects only attributes legitimately exposed by your browser:
                browser name/version, OS platform, screen and viewport dimensions, HTTPS &amp; secure-context
                status, WebRTC support, network type (if exposed), and standard security API availability.
              </p>
              <p className="text-zinc-500">
                It does not install software, access private apps, collect credentials or messages, or
                enable remote device control.
              </p>
            </div>

            <div className="flex gap-3">
              <button
                type="button"
                onClick={handleStop}
                className="flex-1 inline-flex items-center justify-center gap-1.5 py-2.5 rounded-lg border border-red-500/30 bg-red-500/10 hover:bg-red-500/20 text-xs font-medium text-red-400"
              >
                <XCircle className="h-4 w-4" />
                Stop / Decline
              </button>
              <button
                type="button"
                disabled={running}
                onClick={handleStartAssessment}
                className="flex-1 inline-flex items-center justify-center gap-1.5 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-xs font-medium text-white"
              >
                <CheckCircle2 className="h-4 w-4" />
                {running ? 'Running Assessment...' : 'Start Assessment'}
              </button>
            </div>
          </div>
        )}

        {assessment && (
          <div className="space-y-4">
            <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-xs space-y-1">
              <div className="font-semibold text-emerald-300 flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4" />
                Assessment Complete — Security Score: {assessment.security_score}/100 (
                {assessment.risk_level.toUpperCase()})
              </div>
              <p className="text-zinc-300">
                Results have been recorded for this session. You may now close this tab.
              </p>
            </div>

            {assessment.findings.length > 0 && (
              <div className="space-y-2">
                <div className="text-xs font-semibold text-zinc-200 flex items-center gap-1.5">
                  <ShieldAlert className="h-3.5 w-3.5 text-amber-400" />
                  Findings ({assessment.findings.length})
                </div>
                {assessment.findings.map((f) => (
                  <div
                    key={f.id}
                    className="rounded-lg bg-zinc-950 border border-zinc-800 p-3 text-xs space-y-1"
                  >
                    <div className="font-medium text-zinc-100">
                      [{f.severity.toUpperCase()}] {f.title}
                    </div>
                    <p className="text-zinc-400">{f.description}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
