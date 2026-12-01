"""Android test device registration and status management service."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.device import Device
from app.schemas.device import DeviceHeartbeatRequest, DeviceRegisterRequest


def register_or_update_device(
    db: Session,
    payload: DeviceRegisterRequest,
    *,
    initial_status: str = "online",
) -> tuple[Device, bool]:
    """Register a new Android device or update an existing one by device_identifier."""
    now = datetime.now(timezone.utc)
    existing = (
        db.query(Device)
        .filter(Device.device_identifier == payload.device_identifier.strip())
        .first()
    )
    if existing:
        existing.name = payload.name.strip()
        existing.manufacturer = payload.manufacturer.strip()
        existing.model = payload.model.strip()
        existing.android_version = payload.android_version.strip()
        existing.sdk_int = payload.sdk_int
        existing.security_patch = payload.security_patch
        existing.is_rooted_or_unlocked = payload.is_rooted_or_unlocked
        if payload.owner_label is not None:
            existing.owner_label = payload.owner_label
        if payload.capabilities:
            existing.capabilities = payload.capabilities
        if existing.status != "revoked":
            existing.status = initial_status
        existing.last_seen_at = now
        db.commit()
        db.refresh(existing)
        return existing, False

    device = Device(
        device_identifier=payload.device_identifier.strip(),
        name=payload.name.strip(),
        manufacturer=payload.manufacturer.strip(),
        model=payload.model.strip(),
        android_version=payload.android_version.strip(),
        sdk_int=payload.sdk_int,
        security_patch=payload.security_patch,
        is_rooted_or_unlocked=payload.is_rooted_or_unlocked,
        status=initial_status,
        owner_label=payload.owner_label,
        capabilities=payload.capabilities,
        last_seen_at=now,
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    return device, True


def get_device_or_404(db: Session, device_id: str) -> Device:
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found.")
    return device


def update_device_heartbeat(
    db: Session,
    device_id: str,
    payload: DeviceHeartbeatRequest,
) -> Device:
    device = get_device_or_404(db, device_id)
    if device.status == "revoked":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Device access has been revoked.",
        )
    device.status = payload.status
    if payload.capabilities is not None:
        device.capabilities = payload.capabilities
    device.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(device)
    return device


def list_devices(db: Session, status_filter: Optional[str] = None) -> list[Device]:
    query = db.query(Device)
    if status_filter:
        query = query.filter(Device.status == status_filter)
    return query.order_by(Device.registered_at.desc()).all()
