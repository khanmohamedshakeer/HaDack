"""Security research engine and reporting schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ConfigurationSnapshot(BaseModel):
    developer_options_enabled: bool = False
    usb_debugging_enabled: bool = False
    adb_over_network_enabled: bool = False
    unknown_sources_enabled: bool = False
    screen_lock_enabled: bool = True
    device_encrypted: bool = True
    selinux_mode: str = Field(default="enforcing", pattern=r"^(enforcing|permissive|disabled|unknown)$")
    play_protect_enabled: bool = True
    verified_boot_state: str = Field(default="green", pattern=r"^(green|yellow|orange|red|unknown)$")
    is_rooted_or_unlocked: bool = False


class PermissionEntry(BaseModel):
    package_name: str = Field(..., min_length=1, max_length=200)
    app_label: Optional[str] = Field(default=None, max_length=120)
    is_system_app: bool = False
    granted_dangerous_permissions: List[str] = Field(default_factory=list)


class DiagnosticLogEntry(BaseModel):
    timestamp: str
    level: str = Field(default="INFO", pattern=r"^(DEBUG|INFO|WARN|ERROR)$")
    tag: str = Field(..., max_length=64)
    message: str = Field(..., max_length=500)


class AssessmentSubmitRequest(BaseModel):
    device_id: str
    session_id: Optional[str] = None
    android_version: str = Field(..., max_length=32)
    sdk_int: int = Field(..., ge=21, le=50)
    security_patch: Optional[str] = Field(default=None, max_length=32)
    configuration: ConfigurationSnapshot
    permissions: List[PermissionEntry] = Field(default_factory=list)
    diagnostic_logs: List[DiagnosticLogEntry] = Field(default_factory=list)


class SecurityFindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    assessment_id: str
    device_id: str
    rule_id: str
    title: str
    category: str
    severity: str
    description: str
    evidence: Dict[str, Any]
    remediation: str
    status: str
    created_at: datetime


class DeviceAssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    device_id: str
    session_id: Optional[str] = None
    android_version: str
    sdk_int: int
    security_patch: Optional[str] = None
    security_score: int
    risk_level: str
    configuration_snapshot: Dict[str, Any]
    permission_inventory: List[Dict[str, Any]]
    diagnostic_logs: List[Dict[str, Any]]
    created_at: datetime
    findings: List[SecurityFindingResponse] = Field(default_factory=list)


class FindingStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern=r"^(open|acknowledged|resolved)$")
