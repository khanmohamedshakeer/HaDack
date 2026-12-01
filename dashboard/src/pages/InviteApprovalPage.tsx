import React, { useEffect, useState } from 'react';
import { CheckCircle2, Shield, XCircle } from 'lucide-react';
import { api } from '../services/api';
import type { InvitationVerifyResponse } from '../types';

interface InviteApprovalPageProps {
  token: string;
}

export const InviteApprovalPage: React.FC<InviteApprovalPageProps> = ({ token }) => {
  const [invite, setInvite] = useState<InvitationVerifyResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [screenShare, setScreenShare] = useState(true);
  const [remoteSupport, setRemoteSupport] = useState(false);
  const [resultMessage, setResultMessage] = useState<string | null>(null);

  useEffect(() => {
    api
      .verifyInvitation(token)
      .then((data) => setInvite(data))
      .catch((err) => setError(err instanceof Error ? err.message : 'Invalid or expired invitation'))
      .finally(() => setLoading(false));
  }, [token]);

  const submitDecision = async (approved: boolean) => {
    setError(null);
    try {
      const res = await api.authorizeInvitation({
        invitation_token: token,
        approved,
        screen_sharing_consented: approved ? screenShare : false,
        remote_support_consented: approved ? remoteSupport : false,
        device: {
          device_identifier: `web-preview-${navigator.userAgent.length}`,
          name: 'Browser Test Device',
          manufacturer: 'Android',
          model: 'Test Handset',
          android_version: '14',
          sdk_int: 34,
        },
      });
      setResultMessage(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authorization failed');
    }
  };

  return (
    <div className="min-h-screen bg-[#09090b] flex items-center justify-center p-4">
      <div className="w-full max-w-lg rounded-2xl border border-zinc-800 bg-[#111115] p-7 space-y-5">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400">
            <Shield className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-base font-semibold text-zinc-100">HaDack Session Authorization</h1>
            <p className="text-xs text-zinc-400">Device-Owner Explicit Consent Required</p>
          </div>
        </div>

        {loading && <div className="text-xs text-zinc-400">Verifying single-use invitation...</div>}

        {error && (
          <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-400">
            {error}
          </div>
        )}

        {resultMessage && (
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-4 text-xs text-emerald-300">
            {resultMessage}
          </div>
        )}

        {invite && !resultMessage && (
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
                <span className="text-zinc-500">Research Purpose:</span>
                <p className="text-zinc-300 mt-1">{invite.purpose}</p>
              </div>
            </div>

            <div className="space-y-2 text-xs">
              <label className="flex items-center gap-2 text-zinc-300">
                <input
                  type="checkbox"
                  checked={screenShare}
                  onChange={(e) => setScreenShare(e.target.checked)}
                  className="accent-emerald-500"
                />
                Allow screen sharing (requires Android MediaProjection system prompt)
              </label>
              <label className="flex items-center gap-2 text-zinc-300">
                <input
                  type="checkbox"
                  checked={remoteSupport}
                  onChange={(e) => setRemoteSupport(e.target.checked)}
                  className="accent-emerald-500"
                />
                Allow authorized remote-support navigation actions
              </label>
            </div>

            <div className="flex gap-3 pt-2">
              <button
                onClick={() => submitDecision(false)}
                className="flex-1 inline-flex items-center justify-center gap-1.5 py-2.5 rounded-lg border border-red-500/30 bg-red-500/10 hover:bg-red-500/20 text-xs font-medium text-red-400"
              >
                <XCircle className="h-4 w-4" />
                Decline
              </button>
              <button
                onClick={() => submitDecision(true)}
                className="flex-1 inline-flex items-center justify-center gap-1.5 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-medium text-white"
              >
                <CheckCircle2 className="h-4 w-4" />
                Approve Session
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
