import React, { useEffect, useState } from 'react';
import { Check, Copy, ExternalLink, Shield, Smartphone } from 'lucide-react';
import { api } from '../services/api';
import type { InvitationVerifyResponse } from '../types';

interface InviteApprovalPageProps {
  token: string;
}

export const InviteApprovalPage: React.FC<InviteApprovalPageProps> = ({ token }) => {
  const [invite, setInvite] = useState<InvitationVerifyResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [copiedToken, setCopiedToken] = useState(false);

  const apiBase =
    (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') ||
    window.location.origin;
  const appDeepLink = `hadack://invite/${encodeURIComponent(token)}?server=${encodeURIComponent(apiBase)}`;

  useEffect(() => {
    api
      .verifyInvitation(token)
      .then((data) => setInvite(data))
      .catch((err) => setError(err instanceof Error ? err.message : 'Invalid or expired invitation'))
      .finally(() => setLoading(false));
  }, [token]);

  const copyToken = async () => {
    await navigator.clipboard.writeText(token);
    setCopiedToken(true);
    setTimeout(() => setCopiedToken(false), 2000);
  };

  return (
    <div className="min-h-screen bg-[#09090b] flex items-center justify-center p-4">
      <div className="w-full max-w-lg rounded-2xl border border-zinc-800 bg-[#111115] p-7 space-y-5">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400">
            <Shield className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-base font-semibold text-zinc-100">HaDack Session Invitation</h1>
            <p className="text-xs text-zinc-400">Open in HaDack Android Client to Approve</p>
          </div>
        </div>

        {loading && <div className="text-xs text-zinc-400">Verifying single-use invitation...</div>}

        {error && (
          <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-400">
            {error}
          </div>
        )}

        {invite && (
          <div className="space-y-4">
            <div className="rounded-xl bg-zinc-950 border border-zinc-800 p-4 space-y-2 text-xs">
              <div>
                <span className="text-zinc-500">Session Title:</span>{' '}
                <span className="text-zinc-100 font-medium">{invite.title}</span>
              </div>
              <div>
                <span className="text-zinc-500">Session ID:</span>{' '}
                <span className="text-zinc-300 font-mono">{invite.session_id}</span>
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

            <div className="rounded-lg border border-zinc-800 bg-zinc-950/70 p-3 text-xs text-zinc-400 flex items-start gap-2.5">
              <Smartphone className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
              <span>
                To connect your physical Android device and enable MediaProjection screen sharing, open this
                invitation in the <strong>HaDack Research Client</strong> app. Approving in a web browser
                is disabled so the single-use token is reserved for your Android device.
              </span>
            </div>

            <div className="flex flex-col sm:flex-row gap-2.5">
              <a
                href={appDeepLink}
                className="flex-1 inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-medium text-white"
              >
                <ExternalLink className="h-4 w-4" />
                Open in HaDack Android App
              </a>
              <button
                type="button"
                onClick={copyToken}
                className="inline-flex items-center justify-center gap-1.5 py-2.5 px-4 rounded-lg border border-zinc-700 bg-zinc-900 hover:bg-zinc-800 text-xs text-zinc-200"
              >
                {copiedToken ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                {copiedToken ? 'Token Copied' : 'Copy Token'}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
