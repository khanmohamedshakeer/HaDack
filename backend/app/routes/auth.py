"""Operator authentication routes."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.operator import Operator
from app.schemas.auth import (
    OperatorLoginRequest,
    OperatorRegisterRequest,
    OperatorResponse,
    TokenResponse,
)
from app.security.rate_limit import rate_limit_auth
from app.services.audit_service import record_audit_event
from app.services.auth_service import (
    authenticate_operator,
    create_operator,
    get_current_operator,
    issue_operator_token,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth)],
)
def register_operator(
    payload: OperatorRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Register a new operator account and return a short-lived JWT."""
    is_first_operator = db.query(Operator).count() == 0
    operator = create_operator(
        db,
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
        role="admin" if is_first_operator else "researcher",
    )
    token, expires_in = issue_operator_token(operator)
    record_audit_event(
        db,
        actor_type="operator",
        actor_id=operator.id,
        action="operator.registered",
        target_type="operator",
        target_id=operator.id,
        details={"email": operator.email, "role": operator.role},
        ip_address=_client_ip(request),
    )
    return TokenResponse(
        access_token=token,
        expires_in_minutes=expires_in,
        operator=OperatorResponse.model_validate(operator),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def login_operator(
    payload: OperatorLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate an operator with email and password."""
    operator = authenticate_operator(db, email=payload.email, password=payload.password)
    if not operator:
        record_audit_event(
            db,
            actor_type="system",
            action="operator.login_failed",
            severity="warning",
            details={"email": payload.email.lower().strip()},
            ip_address=_client_ip(request),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token, expires_in = issue_operator_token(operator)
    record_audit_event(
        db,
        actor_type="operator",
        actor_id=operator.id,
        action="operator.login",
        target_type="operator",
        target_id=operator.id,
        details={"email": operator.email},
        ip_address=_client_ip(request),
    )
    return TokenResponse(
        access_token=token,
        expires_in_minutes=expires_in,
        operator=OperatorResponse.model_validate(operator),
    )


@router.get("/me", response_model=OperatorResponse)
def get_me(current_operator: Operator = Depends(get_current_operator)) -> OperatorResponse:
    """Return the currently authenticated operator profile."""
    return OperatorResponse.model_validate(current_operator)
