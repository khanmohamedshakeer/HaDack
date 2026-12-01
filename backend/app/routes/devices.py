"""Android test device registration and status routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.operator import Operator
from app.schemas.device import DeviceHeartbeatRequest, DeviceRegisterRequest, DeviceResponse
from app.security.rate_limit import rate_limit_general
from app.services.audit_service import record_audit_event
from app.services.auth_service import get_current_operator
from app.services.device_service import (
    get_device_or_404,
    list_devices,
    register_or_update_device,
    update_device_heartbeat,
)

router = APIRouter(
    prefix="/api/v1/devices",
    tags=["Devices"],
    dependencies=[Depends(rate_limit_general)],
)


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("/register", response_model=DeviceResponse, status_code=status.HTTP_201_CREATED)
def register_device(
    payload: DeviceRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_operator: Operator = Depends(get_current_operator),
) -> DeviceResponse:
    """Register or update an authorized Android test device."""
    device, created = register_or_update_device(db, payload)
    record_audit_event(
        db,
        actor_type="operator",
        actor_id=current_operator.id,
        action="device.registered" if created else "device.updated",
        target_type="device",
        target_id=device.id,
        details={
            "device_identifier": device.device_identifier,
            "model": device.model,
            "android_version": device.android_version,
        },
        ip_address=_client_ip(request),
    )
    return DeviceResponse.model_validate(device)


@router.get("", response_model=List[DeviceResponse])
def get_devices(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: Operator = Depends(get_current_operator),
) -> List[DeviceResponse]:
    """List all registered Android test devices."""
    devices = list_devices(db, status_filter=status_filter)
    return [DeviceResponse.model_validate(d) for d in devices]


@router.get("/{device_id}", response_model=DeviceResponse)
def get_device(
    device_id: str,
    db: Session = Depends(get_db),
    _: Operator = Depends(get_current_operator),
) -> DeviceResponse:
    """Retrieve detailed metadata for a single device."""
    device = get_device_or_404(db, device_id)
    return DeviceResponse.model_validate(device)


@router.post("/{device_id}/heartbeat", response_model=DeviceResponse)
def device_heartbeat(
    device_id: str,
    payload: DeviceHeartbeatRequest,
    db: Session = Depends(get_db),
    _: Operator = Depends(get_current_operator),
) -> DeviceResponse:
    """Update a device's connection status and last_seen timestamp."""
    device = update_device_heartbeat(db, device_id, payload)
    return DeviceResponse.model_validate(device)


@router.post("/{device_id}/revoke", response_model=DeviceResponse)
def revoke_device(
    device_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_operator: Operator = Depends(get_current_operator),
) -> DeviceResponse:
    """Revoke a device's authorization to connect to future sessions."""
    device = get_device_or_404(db, device_id)
    device.status = "revoked"
    db.commit()
    db.refresh(device)
    record_audit_event(
        db,
        actor_type="operator",
        actor_id=current_operator.id,
        action="device.revoked",
        target_type="device",
        target_id=device.id,
        severity="warning",
        details={"device_identifier": device.device_identifier},
        ip_address=_client_ip(request),
    )
    return DeviceResponse.model_validate(device)
