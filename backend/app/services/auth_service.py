"""Operator authentication and authorization service."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.operator import Operator
from app.security.jwt import create_operator_access_token, decode_access_token
from app.security.password import hash_password, verify_password

bearer_scheme = HTTPBearer(auto_error=False)


def get_operator_by_email(db: Session, email: str) -> Optional[Operator]:
    return db.query(Operator).filter(Operator.email == email.lower().strip()).first()


def create_operator(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    role: str = "researcher",
) -> Operator:
    normalized_email = email.lower().strip()
    if get_operator_by_email(db, normalized_email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An operator with this email already exists.",
        )
    operator = Operator(
        email=normalized_email,
        full_name=full_name.strip(),
        hashed_password=hash_password(password),
        role=role,
        is_active=True,
    )
    db.add(operator)
    db.commit()
    db.refresh(operator)
    return operator


def authenticate_operator(db: Session, *, email: str, password: str) -> Optional[Operator]:
    operator = get_operator_by_email(db, email)
    if not operator or not operator.is_active:
        return None
    if not verify_password(password, operator.hashed_password):
        return None
    operator.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(operator)
    return operator


def issue_operator_token(operator: Operator) -> tuple[str, int]:
    settings = get_settings()
    token = create_operator_access_token(
        operator_id=operator.id,
        email=operator.email,
        role=operator.role,
    )
    return token, settings.ACCESS_TOKEN_EXPIRE_MINUTES


def get_current_operator(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Operator:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(credentials.credentials)
    if not payload or payload.get("token_type") != "operator":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired operator token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    operator_id = payload.get("sub")
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    if not operator or not operator.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Operator account is inactive or no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return operator


def bootstrap_admin_if_configured(db: Session) -> None:
    """Create initial admin operator if BOOTSTRAP_ADMIN_* env vars are provided."""
    settings = get_settings()
    if not settings.BOOTSTRAP_ADMIN_EMAIL or not settings.BOOTSTRAP_ADMIN_PASSWORD:
        return
    if get_operator_by_email(db, settings.BOOTSTRAP_ADMIN_EMAIL):
        return
    create_operator(
        db,
        email=settings.BOOTSTRAP_ADMIN_EMAIL,
        full_name=settings.BOOTSTRAP_ADMIN_NAME,
        password=settings.BOOTSTRAP_ADMIN_PASSWORD,
        role="admin",
    )
