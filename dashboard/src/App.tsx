import React, { useCallback, useEffect, useState } from 'react';
import { Layout, type NavTab } from './components/Layout';
import { AuthProvider, useAuth } from './hooks/useAuth';
import { ConnectedDeviceTab } from './pages/ConnectedDeviceTab';
import { GenerateLinkTab } from './pages/GenerateLinkTab';
import { InviteApprovalPage } from './pages/InviteApprovalPage';
import { LiveScreenTab } from './pages/LiveScreenTab';
import { LoginPage } from './pages/LoginPage';
import { SecurityTestingTab } from './pages/SecurityTestingTab';
import { api } from './services/api';
import type { Device, ResearchSession } from './types';

const DashboardShell: React.FC = () => {
  const { operator, loading: authLoading } = useAuth();
  const [tab, setTab] = useState<NavTab>('generate');
  const [sessions, setSessions] = useState<ResearchSession[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [loadingData, setLoadingData] = useState(false);

  const refreshState = useCallback(async () => {
    if (!operator) return;
    setLoadingData(true);
    try {
      const [s, d] = await Promise.all([api.listSessions(), api.listDevices()]);
      setSessions(s);
      setDevices(d);
    } finally {
      setLoadingData(false);
    }
  }, [operator]);

  useEffect(() => {
    refreshState();
  }, [refreshState]);

  // Public device-owner invitation route (/invite/<token>)
  const inviteMatch = window.location.pathname.match(/^\/invite\/([^/]+)$/);
  if (inviteMatch) {
    return <InviteApprovalPage token={decodeURIComponent(inviteMatch[1])} />;
  }

  if (authLoading) {
    return (
      <div className="min-h-screen bg-[#09090b] flex items-center justify-center text-xs text-zinc-500">
        Loading HaDack...
      </div>
    );
  }

  if (!operator) {
    return <LoginPage />;
  }

  const activeSession = sessions.find((s) => s.status === 'active') || null;

  const handleTerminate = async (sessionId: string) => {
    await api.terminateSession(sessionId, 'Terminated by operator');
    await refreshState();
  };

  return (
    <Layout activeTab={tab} onSelectTab={setTab} hasActiveSession={Boolean(activeSession)}>
      {tab === 'generate' && <GenerateLinkTab onSessionCreated={refreshState} />}
      {tab === 'connected' && (
        <ConnectedDeviceTab
          sessions={sessions}
          devices={devices}
          loading={loadingData}
          onRefresh={refreshState}
          onTerminate={handleTerminate}
          onOpenLiveScreen={() => setTab('live')}
        />
      )}
      {tab === 'live' && (
        <LiveScreenTab activeSession={activeSession} onTerminate={handleTerminate} />
      )}
      {tab === 'security' && <SecurityTestingTab devices={devices} />}
    </Layout>
  );
};

export const App: React.FC = () => (
  <AuthProvider>
    <DashboardShell />
  </AuthProvider>
);

export default App;
