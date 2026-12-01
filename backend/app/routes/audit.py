"""Audit log query routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audit_log import AuditLog
from app.models.operator import Operator
from app.schemas.audit import AuditLogResponse
from app.security.rate_limit import rate_limit_general
from app.services.auth_service import get_current_operator

router = APIRouter(
    prefix="/api/v1/audit-logs",
    tags=["Audit Logs"],
    dependencies=[Depends(rate_limit_general)],
)


@router.get("", response_model=List[AuditLogResponse])
def list_audit_logs(
    action: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: Operator = Depends(get_current_operator),
) -> List[AuditLogResponse]:
    """Retrieve recent security audit events in reverse chronological order."""
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action == action)
    if severity:
        query = query.filter(AuditLog.severity == severity)
    logs = query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [AuditLogResponse.model_validate(entry) for entry in logs]
