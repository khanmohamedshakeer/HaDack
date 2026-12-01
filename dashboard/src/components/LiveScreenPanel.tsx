import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Monitor, MousePointerClick, PhoneOff, ShieldCheck, Wifi, WifiOff } from 'lucide-react';
import { getStoredToken } from '../services/api';
import type { ResearchSession } from '../types';

interface LiveScreenPanelProps {
  session: ResearchSession;
  onTerminate: () => void;
}

export const LiveScreenPanel: React.FC<LiveScreenPanelProps> = ({ session, onTerminate }) => {
  const [wsConnected, setWsConnected] = useState(false);
  const [deviceConnected, setDeviceConnected] = useState(false);
  const [hasVideoStream, setHasVideoStream] = useState(false);
  const [latestFrame, setLatestFrame] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string>('Connecting to signaling channel...');
  const [diagLogs, setDiagLogs] = useState<string[]>([]);

  const wsRef = useRef<WebSocket | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const pcRef = useRef<RTCPeerConnection | null>(null);
  const pendingIceRef = useRef<RTCIceCandidateInit[]>([]);

  const appendLog = useCallback((entry: string) => {
    const ts = new Date().toISOString().slice(11, 19);
    const line = `[${ts}] ${entry}`;
    console.info('[HaDack LiveScreen]', line);
    setDiagLogs((prev) => [...prev.slice(-39), line]);
  }, []);

  useEffect(() => {
    const token = getStoredToken();
    if (!token || session.status !== 'active') return;

    setHasVideoStream(false);
    setLatestFrame(null);
    pendingIceRef.current = [];

    const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '');
    const wsBase = apiBase
      ? apiBase.replace(/^https:/, 'wss:').replace(/^http:/, 'ws:')
      : `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`;
    const wsUrl = `${wsBase}/ws/sessions/${session.id}?token=${encodeURIComponent(token)}`;

    appendLog(`Session ID: ${session.id}`);
    appendLog(`Connecting WebSocket (${wsBase}/ws/sessions/${session.id})`);
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    const pc = new RTCPeerConnection({
      iceServers: [
        { urls: 'stun:stun.l.google.com:19302' },
        { urls: 'stun:stun1.l.google.com:19302' },
      ],
    });
    pcRef.current = pc;

    pc.oniceconnectionstatechange = () => {
      appendLog(`ICE connection state: ${pc.iceConnectionState}`);
      if (pc.iceConnectionState === 'connected' || pc.iceConnectionState === 'completed') {
        setStatusMessage('WebRTC ICE connected');
      } else if (pc.iceConnectionState === 'failed' || pc.iceConnectionState === 'disconnected') {
        setStatusMessage(`WebRTC ICE ${pc.iceConnectionState}`);
      }
    };

    pc.onconnectionstatechange = () => {
      appendLog(`PeerConnection state: ${pc.connectionState}`);
    };

    pc.ontrack = (event) => {
      const stream = event.streams[0] || new MediaStream([event.track]);
      appendLog(
        `Remote track received: kind=${event.track.kind} id=${event.track.id} enabled=${event.track.enabled} state=${event.track.readyState}`
      );
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        videoRef.current
          .play()
          .then(() => {
            setHasVideoStream(true);
            setStatusMessage('Live WebRTC stream playing');
            appendLog('Video element playback started');
          })
          .catch((err) => {
            appendLog(`Video play() error: ${err instanceof Error ? err.message : String(err)}`);
          });
      }
    };

    pc.onicecandidate = (event) => {
      if (event.candidate && ws.readyState === WebSocket.OPEN) {
        ws.send(
          JSON.stringify({
            type: 'webrtc_ice',
            candidate: {
              candidate: event.candidate.candidate,
              sdpMid: event.candidate.sdpMid,
              sdpMLineIndex: event.candidate.sdpMLineIndex,
            },
          })
        );
      }
    };

    ws.onopen = () => {
      setWsConnected(true);
      setStatusMessage('Signaling channel connected. Waiting for Android device stream...');
      appendLog('WebSocket state: OPEN');
      ws.send(JSON.stringify({ type: 'request_offer' }));
    };

    ws.onerror = () => {
      appendLog('WebSocket state: ERROR');
    };

    ws.onmessage = async (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === 'peer_status') {
          const connected = Boolean(msg.device_connected);
          const opConnected = Boolean(msg.operator_connected);
          const peerCount = Number(connected) + Number(opConnected);
          setDeviceConnected(connected);
          appendLog(
            `Presence update: device_connected=${connected} operator_connected=${opConnected} peers=${peerCount}`
          );
          if (connected && !hasVideoStream) {
            ws.send(JSON.stringify({ type: 'request_offer' }));
          }
        } else if (msg.type === 'screen_frame' && typeof msg.data === 'string') {
          setLatestFrame(`data:image/jpeg;base64,${msg.data}`);
          setStatusMessage('Receiving authorized screen frames');
        } else if (msg.type === 'webrtc_offer' && msg.sdp) {
          appendLog('Received webrtc_offer from Android device');
          const offerDesc =
            typeof msg.sdp === 'string'
              ? { type: 'offer' as RTCSdpType, sdp: msg.sdp }
              : (msg.sdp as RTCSessionDescriptionInit);
          await pc.setRemoteDescription(new RTCSessionDescription(offerDesc));
          for (const ice of pendingIceRef.current) {
            await pc.addIceCandidate(new RTCIceCandidate(ice));
          }
          pendingIceRef.current = [];
          const answer = await pc.createAnswer();
          await pc.setLocalDescription(answer);
          ws.send(JSON.stringify({ type: 'webrtc_answer', sdp: answer }));
          appendLog('Sent webrtc_answer to Android device');
        } else if (msg.type === 'webrtc_ice' && msg.candidate) {
          const cand = msg.candidate as RTCIceCandidateInit;
          if (pc.remoteDescription) {
            await pc.addIceCandidate(new RTCIceCandidate(cand));
          } else {
            pendingIceRef.current.push(cand);
          }
        } else if (msg.type === 'session_ended') {
          setStatusMessage(`Session ended: ${msg.reason || msg.status}`);
          appendLog(`Session ended: ${msg.reason || msg.status}`);
        } else if (msg.type === 'error') {
          setStatusMessage(msg.detail || 'Signaling error');
          appendLog(`Signaling error: ${msg.detail || 'unknown'}`);
        }
      } catch (err) {
        appendLog(`Message handling error: ${err instanceof Error ? err.message : String(err)}`);
      }
    };

    ws.onclose = (ev) => {
      setWsConnected(false);
      appendLog(`WebSocket state: CLOSED (code=${ev.code})`);
    };

    return () => {
      ws.close();
      pc.close();
    };
  }, [session.id, session.status, appendLog]);

  const sendRemoteSupportAction = (action: string, extra: Record<string, unknown> = {}) => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
    wsRef.current.send(
      JSON.stringify({
        type: 'remote_support_action',
        action,
        ...extra,
      })
    );
  };

  return (
    <div className="rounded-xl border border-zinc-800 bg-[#111115] p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800/80 pb-4">
        <div>
          <h3 className="text-sm font-semibold text-zinc-100 flex items-center gap-2">
            <Monitor className="h-4 w-4 text-emerald-400" />
            Live Session View — {session.title}
          </h3>
          <p className="text-xs text-zinc-400 mt-0.5">{statusMessage}</p>
        </div>

        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs border ${
              wsConnected && deviceConnected
                ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
                : 'bg-zinc-800 border-zinc-700 text-zinc-400'
            }`}
          >
            {wsConnected && deviceConnected ? (
              <Wifi className="h-3.5 w-3.5" />
            ) : (
              <WifiOff className="h-3.5 w-3.5" />
            )}
            {deviceConnected ? 'Device Connected' : 'Awaiting Device'}
          </span>

          <button
            onClick={onTerminate}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-500/10 hover:bg-red-500/20 border border-red-500/30 text-red-400 text-xs font-medium transition-colors"
          >
            <PhoneOff className="h-3.5 w-3.5" />
            End Session
          </button>
        </div>
      </div>

      {/* Consent badges */}
      <div className="flex flex-wrap gap-2 text-xs">
        <span
          className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border ${
            session.screen_sharing_consented
              ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-300'
              : 'bg-zinc-900 border-zinc-800 text-zinc-500'
          }`}
        >
          <ShieldCheck className="h-3.5 w-3.5" />
          Screen Sharing: {session.screen_sharing_consented ? 'Approved' : 'Not Consented'}
        </span>
        <span
          className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border ${
            session.remote_support_consented
              ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-300'
              : 'bg-zinc-900 border-zinc-800 text-zinc-500'
          }`}
        >
          <MousePointerClick className="h-3.5 w-3.5" />
          Remote Support: {session.remote_support_consented ? 'Approved' : 'View-Only'}
        </span>
      </div>

      {/* Viewport */}
      <div className="relative aspect-video max-h-[420px] w-full rounded-lg bg-black border border-zinc-800 flex items-center justify-center overflow-hidden">
        <video
          ref={videoRef}
          autoPlay
          muted
          playsInline
          onLoadedMetadata={() => {
            setHasVideoStream(true);
            appendLog('Video metadata loaded');
          }}
          onPlaying={() => {
            setHasVideoStream(true);
            appendLog('Video playback active');
          }}
          onError={(e) => {
            const mediaErr = e.currentTarget.error;
            appendLog(`Video element error: ${mediaErr?.message || mediaErr?.code || 'unknown'}`);
          }}
          className="h-full w-full object-contain"
        />
        {latestFrame && !hasVideoStream && (
          <img
            src={latestFrame}
            alt="Authorized Android screen frame"
            className="absolute inset-0 h-full w-full object-contain"
          />
        )}
        {!hasVideoStream && !latestFrame && (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-center px-6 pointer-events-none">
            <Monitor className="h-10 w-10 text-zinc-700 mx-auto mb-2" />
            <p className="text-xs text-zinc-500">
              {session.screen_sharing_consented
                ? 'Stream will render here once the Android client starts MediaProjection.'
                : 'Device owner did not enable screen sharing for this session.'}
            </p>
          </div>
        )}
      </div>

      {/* Authorized remote-support controls */}
      {session.remote_support_consented && (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <span className="text-xs text-zinc-400 mr-2">Authorized Navigation:</span>
          {['back', 'home', 'recents', 'scroll_down', 'scroll_up'].map((act) => (
            <button
              key={act}
              onClick={() => sendRemoteSupportAction(act)}
              className="px-2.5 py-1 rounded-md bg-zinc-900 hover:bg-zinc-800 border border-zinc-700 text-xs text-zinc-200 transition-colors"
            >
              {act.replace('_', ' ')}
            </button>
          ))}
        </div>
      )}

      {/* Diagnostic Stream Logs */}
      {diagLogs.length > 0 && (
        <div className="rounded-lg bg-zinc-950 border border-zinc-800/80 p-3 max-h-32 overflow-y-auto font-mono text-[11px] text-zinc-400 space-y-0.5">
          {diagLogs.map((line, i) => (
            <div key={i}>{line}</div>
          ))}
        </div>
      )}
    </div>
  );
};
