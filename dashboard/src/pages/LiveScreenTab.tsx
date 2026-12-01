import React from 'react';
import { Monitor } from 'lucide-react';
import { LiveScreenPanel } from '../components/LiveScreenPanel';
import type { ResearchSession } from '../types';

interface LiveScreenTabProps {
  activeSession: ResearchSession | null;
  onTerminate: (sessionId: string) => void;
}

export const LiveScreenTab: React.FC<LiveScreenTabProps> = ({ activeSession, onTerminate }) => {
  if (!activeSession) {
    return (
      <div className="max-w-3xl rounded-xl border border-dashed border-zinc-800 bg-[#111115] p-12 text-center">
        <Monitor className="h-8 w-8 text-zinc-600 mx-auto mb-2" />
        <div className="text-sm font-medium text-zinc-300">No active live screen session</div>
        <p className="text-xs text-zinc-500 mt-1">
          Once an Android test device approves an invitation with screen sharing enabled, the live stream appears here.
        </p>
      </div>
    );
  }

  return (
    <div className="max-w-4xl">
      <LiveScreenPanel session={activeSession} onTerminate={() => onTerminate(activeSession.id)} />
    </div>
  );
};
