import type {
  AuditLog,
  Device,
  DeviceAssessment,
  InvitationVerifyResponse,
  Operator,
  ResearchSession,
  SecurityFinding,
  SessionCreatedResponse,
  TokenResponse,
} from '../types';

const TOKEN_STORAGE_KEY = 'hadack_operator_token';
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') || '';

export function getStoredToken(): string | null {
  return sessionStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers);
  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json');
  }
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const errBody = await response.json();
      if (typeof errBody.detail === 'string') {
        detail = errBody.detail;
      } else if (Array.isArray(errBody.detail)) {
        detail = errBody.detail
          .map((item: { loc?: unknown[]; msg?: string }) => {
            const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : '';
            return field ? `${field}: ${item.msg}` : item.msg || 'Validation error';
          })
          .join(' · ');
      }
    } catch {
      // ignore non-JSON errors
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<{ status: string; service: string; version: string }>('/health'),

  register: (payload: { email: string; full_name: string; password: string }) =>
    request<TokenResponse>('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    request<TokenResponse>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  me: () => request<Operator>('/api/v1/auth/me'),

  listDevices: (status?: string) =>
    request<Device[]>(`/api/v1/devices${status ? `?status=${encodeURIComponent(status)}` : ''}`),

  registerDevice: (payload: {
    device_identifier: string;
    name: string;
    manufacturer: string;
    model: string;
    android_version: string;
    sdk_int: number;
    security_patch?: string;
    is_rooted_or_unlocked?: boolean;
    owner_label?: string;
  }) =>
    request<Device>('/api/v1/devices/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  revokeDevice: (deviceId: string) =>
    request<Device>(`/api/v1/devices/${deviceId}/revoke`, { method: 'POST' }),

  listSessions: (status?: string) =>
    request<ResearchSession[]>(`/api/v1/sessions${status ? `?status=${encodeURIComponent(status)}` : ''}`),

  createSession: (payload: {
    title: string;
    purpose: string;
    duration_minutes: number;
    invitation_ttl_minutes: number;
  }) =>
    request<SessionCreatedResponse>('/api/v1/sessions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  terminateSession: (sessionId: string, reason: string) =>
    request<ResearchSession>(`/api/v1/sessions/${sessionId}/terminate`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),

  revokeSession: (sessionId: string, reason: string) =>
    request<ResearchSession>(`/api/v1/sessions/${sessionId}/revoke`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),

  verifyInvitation: (token: string) =>
    request<InvitationVerifyResponse>(`/api/v1/sessions/invitations/${encodeURIComponent(token)}/verify`),

  authorizeInvitation: (payload: {
    invitation_token: string;
    approved: boolean;
    screen_sharing_consented: boolean;
    remote_support_consented: boolean;
    device: {
      device_identifier: string;
      name: string;
      manufacturer: string;
      model: string;
      android_version: string;
      sdk_int: number;
      security_patch?: string;
    };
  }) =>
    request<{ session: ResearchSession; device_id: string; device_token: string | null; message: string }>(
      '/api/v1/sessions/authorize',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    ),

  listAssessments: (deviceId?: string) =>
    request<DeviceAssessment[]>(
      `/api/v1/research/assessments${deviceId ? `?device_id=${encodeURIComponent(deviceId)}` : ''}`
    ),

  submitAssessment: (payload: {
    device_id: string;
    session_id?: string;
    android_version: string;
    sdk_int: number;
    security_patch?: string;
    configuration: Record<string, unknown>;
    permissions: Array<{
      package_name: string;
      app_label?: string;
      is_system_app: boolean;
      granted_dangerous_permissions: string[];
    }>;
    diagnostic_logs: Array<{
      timestamp: string;
      level: string;
      tag: string;
      message: string;
    }>;
  }) =>
    request<DeviceAssessment>('/api/v1/research/assessments', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  submitBrowserAssessment: (payload: {
    invitation_token: string;
    browser_name: string;
    browser_version?: string;
    os_name: string;
    os_version?: string;
    platform?: string;
    user_agent: string;
    screen_width: number;
    screen_height: number;
    viewport_width: number;
    viewport_height: number;
    device_pixel_ratio: number;
    is_secure_context: boolean;
    https_used: boolean;
    webrtc_supported: boolean;
    connection_info?: {
      effective_type?: string;
      downlink_mbps?: number;
      rtt_ms?: number;
      save_data?: boolean;
    };
    security_features: {
      web_crypto: boolean;
      service_worker: boolean;
      webauthn: boolean;
      permissions_api: boolean;
      clipboard_api: boolean;
      cookies_enabled: boolean;
    };
  }) =>
    request<DeviceAssessment>('/api/v1/research/browser-assessments', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listFindings: (severity?: string) =>
    request<SecurityFinding[]>(
      `/api/v1/research/findings${severity ? `?severity=${encodeURIComponent(severity)}` : ''}`
    ),

  updateFindingStatus: (findingId: string, status: 'open' | 'acknowledged' | 'resolved') =>
    request<SecurityFinding>(`/api/v1/research/findings/${findingId}`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }),

  downloadAssessmentPdf: async (assessmentId: string) => {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE_URL}/api/v1/reports/assessments/${assessmentId}/pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      throw new Error('Failed to export PDF report');
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `hadack-assessment-${assessmentId.slice(0, 8)}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  listAuditLogs: (severity?: string) =>
    request<AuditLog[]>(`/api/v1/audit-logs${severity ? `?severity=${encodeURIComponent(severity)}` : ''}`),
};
