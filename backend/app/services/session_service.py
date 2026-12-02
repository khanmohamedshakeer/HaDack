"""Session lifecycle, single-use invitation verification, and device authorization."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.device import Device
from app.models.operator import Operator
from app.models.session import InvitationToken, ResearchSession
from app.schemas.session import (
    DeviceAuthorizationRequest,
    SessionConsentUpdateRequest,
    SessionCreateRequest,
)
from app.security.jwt import create_device_session_token
from app.security.tokens import generate_invitation_token, hash_token, token_fingerprint
from app.services.device_service import register_or_update_device


def _ensure_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def expire_stale_sessions(db: Session) -> None:
    """Transition any past-due pending or active sessions to expired."""
    now = datetime.now(timezone.utc)
    stale = (
        db.query(ResearchSession)
        .filter(
            ResearchSession.status.in_(["pending_approval", "active"]),
            ResearchSession.expires_at < now,
        )
        .all()
    )
    if not stale:
        return
    for sess in stale:
        sess.status = "expired"
        sess.ended_at = now
        sess.termination_reason = "Session expired automatically"
        if sess.device_id:
            dev = db.query(Device).filter(Device.id == sess.device_id).first()
            if dev and dev.status == "in_session":
                dev.status = "online"
    db.commit()


def create_research_session(
    db: Session,
    operator: Operator,
    payload: SessionCreateRequest,
) -> tuple[ResearchSession, str, str, datetime]:
    """Create a research session and a single-use hashed invitation token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    session_expires = now + timedelta(minutes=payload.duration_minutes)
    invite_expires = now + timedelta(minutes=payload.invitation_ttl_minutes)

    session = ResearchSession(
        title=payload.title.strip(),
        purpose=payload.purpose.strip(),
        operator_id=operator.id,
        status="pending_approval",
        expires_at=session_expires,
    )
    db.add(session)
    db.flush()

    raw_token = generate_invitation_token()
    invitation = InvitationToken(
        session_id=session.id,
        token_hash=hash_token(raw_token),
        token_fingerprint=token_fingerprint(raw_token),
        expires_at=invite_expires,
    )
    db.add(invitation)
    db.commit()
    db.refresh(session)

    invitation_url = f"{settings.PUBLIC_BASE_URL.rstrip('/')}/invite/{raw_token}"
    return session, raw_token, invitation_url, invite_expires


def _validate_invitation(db: Session, raw_token: str) -> tuple[InvitationToken, ResearchSession]:
    now = datetime.now(timezone.utc)
    token_digest = hash_token(raw_token.strip())
    invitation = db.query(InvitationToken).filter(InvitationToken.token_hash == token_digest).first()
    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation token is invalid.",
        )
    if invitation.is_used:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Invitation token has already been used.",
        )
    if _ensure_aware(invitation.expires_at) < now:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Invitation token has expired.",
        )
    session = db.query(ResearchSession).filter(ResearchSession.id == invitation.session_id).first()
    if not session or session.status != "pending_approval":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Session is no longer awaiting approval.",
        )
    if _ensure_aware(session.expires_at) < now:
        session.status = "expired"
        session.ended_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Research session has expired.",
        )
    return invitation, session


def verify_invitation_token(db: Session, raw_token: str) -> tuple[InvitationToken, ResearchSession, Operator]:
    invitation, session = _validate_invitation(db, raw_token)
    operator = db.query(Operator).filter(Operator.id == session.operator_id).first()
    if not operator:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Operator not found.")
    return invitation, session, operator


def consume_invitation_for_browser_assessment(
    db: Session,
    *,
    raw_token: str,
    browser_name: str,
    browser_version: str | None,
    os_name: str,
    os_version: str | None,
) -> tuple[ResearchSession, Device]:
    """Validate & consume a single-use invitation for zero-install browser assessment only."""
    now = datetime.now(timezone.utc)
    invitation, session = _validate_invitation(db, raw_token)

    invitation.is_used = True
    invitation.used_at = now

    device_identifier = f"browser-{session.id}"
    device = Device(
        device_identifier=device_identifier,
        name=f"{browser_name} on {os_name}",
        manufacturer=os_name[:80],
        model=f"{browser_name} {browser_version or ''}".strip()[:80],
        android_version=(os_version or os_name)[:32],
        sdk_int=0,
        security_patch=None,
        is_rooted_or_unlocked=False,
        status="online",
        owner_label="Zero-Install Browser Assessment",
        capabilities={"zero_install_browser": True},
        last_seen_at=now,
    )
    db.add(device)
    db.flush()

    session.device_id = device.id
    session.approved_at = now
    session.status = "completed"
    session.ended_at = now
    session.screen_sharing_consented = False
    session.remote_support_consented = False
    session.termination_reason = "Zero-install browser assessment completed"
    db.commit()
    db.refresh(session)
    db.refresh(device)
    return session, device


def authorize_device_session(
    db: Session,
    payload: DeviceAuthorizationRequest,
) -> tuple[ResearchSession, Device, Optional[str], str]:
    """Complete the single-use invitation flow with explicit device-owner consent."""
    now = datetime.now(timezone.utc)
    invitation, session = _validate_invitation(db, payload.invitation_token)

    # Mark single-use token consumed immediately regardless of approve/decline
    invitation.is_used = True
    invitation.used_at = now

    device, _ = register_or_update_device(
        db,
        payload.device,
        initial_status="in_session" if payload.approved else "online",
    )
    session.device_id = device.id

    if not payload.approved:
        session.status = "declined"
        session.ended_at = now
        session.termination_reason = "Declined by device owner"
        db.commit()
        db.refresh(session)
        return session, device, None, "Session declined by device owner."

    session.status = "active"
    session.approved_at = now
    session.screen_sharing_consented = payload.screen_sharing_consented
    session.remote_support_consented = payload.remote_support_consented
    db.commit()
    db.refresh(session)

    device_token = create_device_session_token(device_id=device.id, session_id=session.id)
    return session, device, device_token, "Session approved by device owner."


def get_session_or_404(db: Session, session_id: str) -> ResearchSession:
    session = db.query(ResearchSession).filter(ResearchSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    return session


def terminate_session(
    db: Session,
    session_id: str,
    *,
    reason: str,
    new_status: str = "terminated",
) -> ResearchSession:
    session = get_session_or_404(db, session_id)
    if session.status in ("terminated", "revoked", "expired", "declined"):
        return session
    now = datetime.now(timezone.utc)
    session.status = new_status
    session.ended_at = now
    session.termination_reason = reason
    if session.device_id:
        device = db.query(Device).filter(Device.id == session.device_id).first()
        if device and device.status == "in_session":
            device.status = "online"
    db.commit()
    db.refresh(session)
    return session


def update_session_consent(
    db: Session,
    session_id: str,
    payload: SessionConsentUpdateRequest,
) -> ResearchSession:
    session = get_session_or_404(db, session_id)
    if session.status != "active":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Consent can only be updated on an active session.",
        )
    if payload.screen_sharing_consented is not None:
        session.screen_sharing_consented = payload.screen_sharing_consented
    if payload.remote_support_consented is not None:
        session.remote_support_consented = payload.remote_support_consented
    db.commit()
    db.refresh(session)
    return session


def list_sessions(
    db: Session,
    *,
    status_filter: Optional[str] = None,
    device_id: Optional[str] = None,
) -> list[ResearchSession]:
    expire_stale_sessions(db)
    query = db.query(ResearchSession)
    if status_filter:
        query = query.filter(ResearchSession.status == status_filter)
    if device_id:
        query = query.filter(ResearchSession.device_id == device_id)
    return query.order_by(ResearchSession.created_at.desc()).all()
