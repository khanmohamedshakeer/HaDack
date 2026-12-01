import React, { useState } from 'react';
import { Check, Copy, Link2 } from 'lucide-react';
import { api } from '../services/api';
import type { SessionCreatedResponse } from '../types';

interface GenerateLinkTabProps {
  onSessionCreated: () => void;
}

export const GenerateLinkTab: React.FC<GenerateLinkTabProps> = ({ onSessionCreated }) => {
  const [title, setTitle] = useState('Android Security Test Session');
  const [purpose, setPurpose] = useState('Authorized screen sharing and security configuration testing.');
  const [durationMinutes, setDurationMinutes] = useState(60);
  const [inviteTtlMinutes, setInviteTtlMinutes] = useState(10);
  const [created, setCreated] = useState<SessionCreatedResponse | null>(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await api.createSession({
        title,
        purpose,
        duration_minutes: Number(durationMinutes),
        invitation_ttl_minutes: Number(inviteTtlMinutes),
      });
      setCreated(res);
      onSessionCreated();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create invitation link');
    } finally {
      setSubmitting(false);
    }
  };

  // Build URL using current browser origin so LAN IPs work automatically
  const shareUrl = created
    ? `${window.location.origin}/invite/${created.invitation_token}`
    : '';
  const apiBase =
    (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') ||
    window.location.origin;
  const deepLinkUrl = created
    ? `hadack://invite/${created.invitation_token}?server=${encodeURIComponent(apiBase)}`
    : '';

  const copyText = async (text: string) => {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="max-w-2xl space-y-5">
      <div>
        <h2 className="text-sm font-semibold text-zinc-100">Generate Single-Use Invitation Link</h2>
        <p className="text-xs text-zinc-400 mt-0.5">
          Create a short-lived, cryptographically random link to open on your Android test device.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-400">
          {error}
        </div>
      )}

      <form onSubmit={handleCreate} className="rounded-xl border border-zinc-800 bg-[#111115] p-5 space-y-4">
        <div>
          <label className="block text-xs text-zinc-400 mb-1">Session Title</label>
          <input
            required
            minLength={3}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
          />
        </div>

        <div>
          <label className="block text-xs text-zinc-400 mb-1">
            Purpose (displayed to device owner before approval)
          </label>
          <textarea
            required
            minLength={10}
            rows={2}
            value={purpose}
            onChange={(e) => setPurpose(e.target.value)}
            className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
          />
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs text-zinc-400 mb-1">Session TTL (minutes)</label>
            <input
              type="number"
              min={5}
              max={480}
              value={durationMinutes}
              onChange={(e) => setDurationMinutes(Number(e.target.value))}
              className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
            />
          </div>
          <div>
            <label className="block text-xs text-zinc-400 mb-1">Invite TTL (minutes)</label>
            <input
              type="number"
              min={1}
              max={60}
              value={inviteTtlMinutes}
              onChange={(e) => setInviteTtlMinutes(Number(e.target.value))}
              className="w-full rounded-lg bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs text-zinc-100"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-xs font-medium text-white"
        >
          <Link2 className="h-3.5 w-3.5" />
          {submitting ? 'Generating...' : 'Generate Invitation Link'}
        </button>
      </form>

      {created && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-5 space-y-3">
          <div className="text-xs font-semibold text-emerald-400">
            Single-Use Link Ready (Expires {new Date(created.invitation_expires_at).toLocaleTimeString()})
          </div>

          <div className="flex items-center gap-2">
            <input
              readOnly
              value={shareUrl}
              className="flex-1 rounded-lg bg-zinc-950 border border-zinc-800 px-3 py-2 text-xs font-mono text-zinc-200"
            />
            <button
              onClick={() => copyText(shareUrl)}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-xs text-zinc-100"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? 'Copied' : 'Copy URL'}
            </button>
          </div>

          <div className="text-[11px] text-zinc-400 space-y-1">
            <div>
              Token: <span className="font-mono text-zinc-200">{created.invitation_token}</span>
            </div>
            <div className="truncate">
              Android App Deep Link:{' '}
              <span className="font-mono text-emerald-300">{deepLinkUrl}</span>
            </div>
            <div>
              Session ID: <span className="font-mono text-zinc-300">{created.session.id}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
