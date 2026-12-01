"""Device registration and status schemas."""

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field


class DeviceRegisterRequest(BaseModel):
    device_identifier: str = Field(..., min_length=3, max_length=128)
    name: str = Field(..., min_length=1, max_length=120)
    manufacturer: str = Field(..., min_length=1, max_length=80)
    model: str = Field(..., min_length=1, max_length=80)
    android_version: str = Field(..., min_length=1, max_length=32)
    sdk_int: int = Field(..., ge=21, le=50)
    security_patch: Optional[str] = Field(default=None, max_length=32)
    is_rooted_or_unlocked: bool = False
    owner_label: Optional[str] = Field(default=None, max_length=120)
    capabilities: Dict[str, Any] = Field(default_factory=dict)


class DeviceHeartbeatRequest(BaseModel):
    status: str = Field(default="online", pattern=r"^(online|offline|in_session)$")
    capabilities: Optional[Dict[str, Any]] = None


class DeviceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    device_identifier: str
    name: str
    manufacturer: str
    model: str
    android_version: str
    sdk_int: int
    security_patch: Optional[str] = None
    is_rooted_or_unlocked: bool
    status: str
    owner_label: Optional[str] = None
    capabilities: Dict[str, Any]
    registered_at: datetime
    last_seen_at: Optional[datetime] = None
