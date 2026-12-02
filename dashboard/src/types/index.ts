export interface Operator {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  operator: Operator;
}

export interface Device {
  id: string;
  device_identifier: string;
  name: string;
  manufacturer: string;
  model: string;
  android_version: string;
  sdk_int: number;
  security_patch: string | null;
  is_rooted_or_unlocked: boolean;
  status: 'online' | 'offline' | 'in_session' | 'revoked';
  owner_label: string | null;
  capabilities: Record<string, unknown>;
  registered_at: string;
  last_seen_at: string | null;
}

export interface ResearchSession {
  id: string;
  title: string;
  purpose: string;
  operator_id: string;
  device_id: string | null;
  status: 'pending_approval' | 'active' | 'completed' | 'declined' | 'expired' | 'terminated' | 'revoked';
  screen_sharing_consented: boolean;
  remote_support_consented: boolean;
  created_at: string;
  approved_at: string | null;
  expires_at: string;
  ended_at: string | null;
  termination_reason: string | null;
}

export interface SessionCreatedResponse {
  session: ResearchSession;
  invitation_token: string;
  invitation_url: string;
  invitation_expires_at: string;
}

export interface InvitationVerifyResponse {
  valid: boolean;
  session_id: string;
  title: string;
  purpose: string;
  operator_name: string;
  expires_at: string;
}

export interface SecurityFinding {
  id: string;
  assessment_id: string;
  device_id: string;
  rule_id: string;
  title: string;
  category: string;
  severity: 'info' | 'low' | 'medium' | 'high' | 'critical';
  description: string;
  evidence: Record<string, unknown>;
  remediation: string;
  status: 'open' | 'acknowledged' | 'resolved';
  created_at: string;
}

export interface DeviceAssessment {
  id: string;
  device_id: string;
  session_id: string | null;
  android_version: string;
  sdk_int: number;
  security_patch: string | null;
  security_score: number;
  risk_level: 'low' | 'medium' | 'high' | 'critical';
  configuration_snapshot: Record<string, unknown>;
  permission_inventory: Array<{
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
  created_at: string;
  findings: SecurityFinding[];
}

export interface AuditLog {
  id: string;
  actor_type: string;
  actor_id: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  severity: 'info' | 'warning' | 'alert';
  details: Record<string, unknown>;
  ip_address: string | null;
  created_at: string;
}
