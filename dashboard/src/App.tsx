import React, { useCallback, useEffect, useState } from 'react';
import { Layout, type NavTab } from './components/Layout';
import { AuthProvider, useAuth } from './hooks/useAuth';
import { ActiveAssessmentsTab } from './pages/ActiveAssessmentsTab';
import { DeviceInformationTab } from './pages/DeviceInformationTab';
import { ExportReportTab } from './pages/ExportReportTab';
import { GenerateLinkTab } from './pages/GenerateLinkTab';
import { InviteApprovalPage } from './pages/InviteApprovalPage';
import { LoginPage } from './pages/LoginPage';
import { SecurityFindingsTab } from './pages/SecurityFindingsTab';
import { api } from './services/api';
import type { Device, DeviceAssessment, ResearchSession } from './types';

const DashboardShell: React.FC = () => {
  const { operator, loading: authLoading } = useAuth();
  const [tab, setTab] = useState<NavTab>('generate');
  const [sessions, setSessions] = useState<ResearchSession[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [assessments, setAssessments] = useState<DeviceAssessment[]>([]);
  const [loadingData, setLoadingData] = useState(false);

  const refreshState = useCallback(async () => {
    if (!operator) return;
    setLoadingData(true);
    try {
      const [s, d, a] = await Promise.all([
        api.listSessions(),
        api.listDevices(),
        api.listAssessments(),
      ]);
      setSessions(s);
      setDevices(d);
      setAssessments(a);
    } finally {
      setLoadingData(false);
    }
  }, [operator]);

  useEffect(() => {
    refreshState();
  }, [refreshState]);

  // Public zero-install browser assessment route (/invite/<token>)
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

  const pendingCount = sessions.filter(
    (s) => s.status === 'pending_approval' || s.status === 'active'
  ).length;

  const handleTerminate = async (sessionId: string) => {
    await api.terminateSession(sessionId, 'Terminated by operator');
    await refreshState();
  };

  return (
    <Layout activeTab={tab} onSelectTab={setTab} activeCount={pendingCount}>
      {tab === 'generate' && <GenerateLinkTab onSessionCreated={refreshState} />}
      {tab === 'active' && (
        <ActiveAssessmentsTab
          sessions={sessions}
          devices={devices}
          loading={loadingData}
          onRefresh={refreshState}
          onTerminate={handleTerminate}
        />
      )}
      {tab === 'device' && (
        <DeviceInformationTab
          assessments={assessments}
          loading={loadingData}
          onRefresh={refreshState}
        />
      )}
      {tab === 'findings' && (
        <SecurityFindingsTab
          assessments={assessments}
          loading={loadingData}
          onRefresh={refreshState}
        />
      )}
      {tab === 'export' && <ExportReportTab assessments={assessments} loading={loadingData} />}
    </Layout>
  );
};

export const App: React.FC = () => (
  <AuthProvider>
    <DashboardShell />
  </AuthProvider>
);

export default App;
