"""Research session, single-use invitation, and device-owner authorization routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.operator import Operator
from app.schemas.session import (
    DeviceAuthorizationRequest,
    DeviceAuthorizationResponse,
    InvitationVerifyResponse,
    SessionConsentUpdateRequest,
    SessionCreatedResponse,
    SessionCreateRequest,
    SessionResponse,
    SessionTerminateRequest,
)
from app.security.rate_limit import rate_limit_auth, rate_limit_general
from app.services.audit_service import record_audit_event
from app.services.auth_service import get_current_operator
from app.services.session_service import (
    authorize_device_session,
    create_research_session,
    get_session_or_404,
    list_sessions,
    terminate_session,
    update_session_consent,
    verify_invitation_token,
)

router = APIRouter(prefix="/api/v1/sessions", tags=["Sessions & Invitations"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post(
    "",
    response_model=SessionCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_general)],
)
def create_session(
    payload: SessionCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_operator: Operator = Depends(get_current_operator),
) -> SessionCreatedResponse:
    """Create a new authorized test session and single-use invitation link."""
    session, raw_token, invitation_url, invite_expires = create_research_session(
        db, current_operator, payload
    )
    record_audit_event(
        db,
        actor_type="operator",
        actor_id=current_operator.id,
        action="session.created",
        target_type="session",
        target_id=session.id,
        details={"title": session.title, "duration_minutes": payload.duration_minutes},
        ip_address=_client_ip(request),
    )
    return SessionCreatedResponse(
        session=SessionResponse.model_validate(session),
        invitation_token=raw_token,
        invitation_url=invitation_url,
        invitation_expires_at=invite_expires,
    )


@router.get(
    "",
    response_model=List[SessionResponse],
    dependencies=[Depends(rate_limit_general)],
)
def get_sessions(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    device_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: Operator = Depends(get_current_operator),
) -> List[SessionResponse]:
    """List research sessions (active and historical)."""
    sessions = list_sessions(db, status_filter=status_filter, device_id=device_id)
    return [SessionResponse.model_validate(s) for s in sessions]


@router.get(
    "/invitations/{invitation_token}/verify",
    response_model=InvitationVerifyResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def verify_invitation(
    invitation_token: str,
    request: Request,
    db: Session = Depends(get_db),
) -> InvitationVerifyResponse:
    """Verify a short-lived invitation token and return session purpose for device-owner review."""
    invitation, session, operator = verify_invitation_token(db, invitation_token)
    record_audit_event(
        db,
        actor_type="device",
        action="invitation.verified",
        target_type="session",
        target_id=session.id,
        details={"token_fingerprint": invitation.token_fingerprint},
        ip_address=_client_ip(request),
    )
    return InvitationVerifyResponse(
        valid=True,
        session_id=session.id,
        title=session.title,
        purpose=session.purpose,
        operator_name=operator.full_name,
        expires_at=invitation.expires_at,
    )


@router.post(
    "/authorize",
    response_model=DeviceAuthorizationResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def authorize_device(
    payload: DeviceAuthorizationRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> DeviceAuthorizationResponse:
    """Device owner explicitly approves or declines the session invitation."""
    session, device, device_token, message = authorize_device_session(db, payload)
    record_audit_event(
        db,
        actor_type="device",
        actor_id=device.id,
        action="session.approved" if payload.approved else "session.declined",
        target_type="session",
        target_id=session.id,
        severity="info" if payload.approved else "warning",
        details={
            "device_identifier": device.device_identifier,
            "screen_sharing_consented": session.screen_sharing_consented,
            "remote_support_consented": session.remote_support_consented,
        },
        ip_address=_client_ip(request),
    )
    return DeviceAuthorizationResponse(
        session=SessionResponse.model_validate(session),
        device_id=device.id,
        device_token=device_token,
        message=message,
    )


@router.get(
    "/{session_id}",
    response_model=SessionResponse,
    dependencies=[Depends(rate_limit_general)],
)
def get_session(
    session_id: str,
    db: Session = Depends(get_db),
    _: Operator = Depends(get_current_operator),
) -> SessionResponse:
    """Retrieve details for a specific research session."""
    session = get_session_or_404(db, session_id)
    return SessionResponse.model_validate(session)


@router.post(
    "/{session_id}/terminate",
    response_model=SessionResponse,
    dependencies=[Depends(rate_limit_general)],
)
def terminate_research_session(
    session_id: str,
    payload: SessionTerminateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_operator: Operator = Depends(get_current_operator),
) -> SessionResponse:
    """Terminate an active or pending session immediately."""
    session = terminate_session(db, session_id, reason=payload.reason, new_status="terminated")
    record_audit_event(
        db,
        actor_type="operator",
        actor_id=current_operator.id,
        action="session.terminated",
        target_type="session",
        target_id=session.id,
        details={"reason": payload.reason},
        ip_address=_client_ip(request),
    )
    return SessionResponse.model_validate(session)


@router.post(
    "/{session_id}/revoke",
    response_model=SessionResponse,
    dependencies=[Depends(rate_limit_general)],
)
def revoke_research_session(
    session_id: str,
    payload: SessionTerminateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_operator: Operator = Depends(get_current_operator),
) -> SessionResponse:
    """Revoke a session for security or policy reasons."""
    session = terminate_session(db, session_id, reason=payload.reason, new_status="revoked")
    record_audit_event(
        db,
        actor_type="operator",
        actor_id=current_operator.id,
        action="session.revoked",
        target_type="session",
        target_id=session.id,
        severity="alert",
        details={"reason": payload.reason},
        ip_address=_client_ip(request),
    )
    return SessionResponse.model_validate(session)


@router.patch(
    "/{session_id}/consent",
    response_model=SessionResponse,
    dependencies=[Depends(rate_limit_general)],
)
def update_consent(
    session_id: str,
    payload: SessionConsentUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_operator: Operator = Depends(get_current_operator),
) -> SessionResponse:
    """Update explicit screen-sharing or remote-support consent flags on an active session."""
    session = update_session_consent(db, session_id, payload)
    record_audit_event(
        db,
        actor_type="operator",
        actor_id=current_operator.id,
        action="session.consent_updated",
        target_type="session",
        target_id=session.id,
        details={
            "screen_sharing_consented": session.screen_sharing_consented,
            "remote_support_consented": session.remote_support_consented,
        },
        ip_address=_client_ip(request),
    )
    return SessionResponse.model_validate(session)
