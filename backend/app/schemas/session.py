"""Session, invitation, and device-owner authorization schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.device import DeviceRegisterRequest


class SessionCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    purpose: str = Field(..., min_length=10, max_length=1000)
    duration_minutes: int = Field(default=60, ge=5, le=480)
    invitation_ttl_minutes: int = Field(default=10, ge=1, le=60)


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    purpose: str
    operator_id: str
    device_id: Optional[str] = None
    status: str
    screen_sharing_consented: bool
    remote_support_consented: bool
    created_at: datetime
    approved_at: Optional[datetime] = None
    expires_at: datetime
    ended_at: Optional[datetime] = None
    termination_reason: Optional[str] = None


class SessionCreatedResponse(BaseModel):
    session: SessionResponse
    invitation_token: str
    invitation_url: str
    invitation_expires_at: datetime


class InvitationVerifyResponse(BaseModel):
    valid: bool
    session_id: str
    title: str
    purpose: str
    operator_name: str
    expires_at: datetime


class DeviceAuthorizationRequest(BaseModel):
    invitation_token: str = Field(..., min_length=16, max_length=256)
    approved: bool
    screen_sharing_consented: bool = False
    remote_support_consented: bool = False
    device: DeviceRegisterRequest


class DeviceAuthorizationResponse(BaseModel):
    session: SessionResponse
    device_id: str
    device_token: Optional[str] = None
    message: str


class SessionTerminateRequest(BaseModel):
    reason: str = Field(default="Terminated by operator", min_length=3, max_length=255)


class SessionConsentUpdateRequest(BaseModel):
    screen_sharing_consented: Optional[bool] = None
    remote_support_consented: Optional[bool] = None
