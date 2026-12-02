"""Security Research Engine API routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.operator import Operator
from app.models.security_finding import DeviceAssessment, SecurityFinding
from app.schemas.research import (
    AssessmentSubmitRequest,
    BrowserAssessmentSubmitRequest,
    DeviceAssessmentResponse,
    FindingStatusUpdateRequest,
    SecurityFindingResponse,
)
from app.security.rate_limit import rate_limit_auth, rate_limit_general
from app.services.audit_service import record_audit_event
from app.services.auth_service import get_current_operator
from app.services.device_service import get_device_or_404
from app.services.research_engine import (
    run_browser_security_assessment,
    run_security_assessment,
)
from app.services.session_service import consume_invitation_for_browser_assessment

router = APIRouter(
    prefix="/api/v1/research",
    tags=["Security Research"],
    dependencies=[Depends(rate_limit_general)],
)


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post(
    "/assessments",
    response_model=DeviceAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_assessment(
    payload: AssessmentSubmitRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_operator: Operator = Depends(get_current_operator),
) -> DeviceAssessmentResponse:
    """Evaluate device security configuration, permissions, and diagnostics."""
    get_device_or_404(db, payload.device_id)
    assessment = run_security_assessment(db, payload)
    record_audit_event(
        db,
        actor_type="operator",
        actor_id=current_operator.id,
        action="research.assessment_completed",
        target_type="device",
        target_id=payload.device_id,
        severity="warning" if assessment.risk_level in ("high", "critical") else "info",
        details={
            "assessment_id": assessment.id,
            "security_score": assessment.security_score,
            "risk_level": assessment.risk_level,
            "findings_count": len(assessment.findings),
        },
        ip_address=_client_ip(request),
    )
    return DeviceAssessmentResponse.model_validate(assessment)


@router.post(
    "/browser-assessments",
    response_model=DeviceAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth)],
)
def submit_browser_assessment(
    payload: BrowserAssessmentSubmitRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> DeviceAssessmentResponse:
    """Consume a single-use invitation token and evaluate browser-exposed security telemetry."""
    session, device = consume_invitation_for_browser_assessment(
        db,
        raw_token=payload.invitation_token,
        browser_name=payload.browser_name,
        browser_version=payload.browser_version,
        os_name=payload.os_name,
        os_version=payload.os_version,
    )
    assessment = run_browser_security_assessment(
        db,
        payload,
        device_id=device.id,
        session_id=session.id,
    )
    record_audit_event(
        db,
        actor_type="device",
        actor_id=device.id,
        action="research.browser_assessment_completed",
        target_type="session",
        target_id=session.id,
        severity="warning" if assessment.risk_level in ("high", "critical") else "info",
        details={
            "assessment_id": assessment.id,
            "browser_name": payload.browser_name,
            "os_name": payload.os_name,
            "security_score": assessment.security_score,
            "risk_level": assessment.risk_level,
        },
        ip_address=_client_ip(request),
    )
    return DeviceAssessmentResponse.model_validate(assessment)


@router.get("/assessments", response_model=List[DeviceAssessmentResponse])
def list_assessments(
    device_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: Operator = Depends(get_current_operator),
) -> List[DeviceAssessmentResponse]:
    """List device security assessments."""
    query = db.query(DeviceAssessment)
    if device_id:
        query = query.filter(DeviceAssessment.device_id == device_id)
    items = query.order_by(DeviceAssessment.created_at.desc()).all()
    return [DeviceAssessmentResponse.model_validate(item) for item in items]


@router.get("/assessments/{assessment_id}", response_model=DeviceAssessmentResponse)
def get_assessment(
    assessment_id: str,
    db: Session = Depends(get_db),
    _: Operator = Depends(get_current_operator),
) -> DeviceAssessmentResponse:
    assessment = db.query(DeviceAssessment).filter(DeviceAssessment.id == assessment_id).first()
    if not assessment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    return DeviceAssessmentResponse.model_validate(assessment)


@router.post(
    "/browser-assessments",
    response_model=DeviceAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth)],
)
def submit_browser_assessment(
    payload: BrowserAssessmentSubmitRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> DeviceAssessmentResponse:
    """Consume a single-use invitation token and evaluate browser-exposed security telemetry."""
    session, device = consume_invitation_for_browser_assessment(
        db,
        raw_token=payload.invitation_token,
        browser_name=payload.browser_name,
        browser_version=payload.browser_version,
        os_name=payload.os_name,
        os_version=payload.os_version,
    )
    assessment = run_browser_security_assessment(
        db,
        payload,
        device_id=device.id,
        session_id=session.id,
    )
    record_audit_event(
        db,
        actor_type="device",
        actor_id=device.id,
        action="research.browser_assessment_completed",
        target_type="session",
        target_id=session.id,
        severity="warning" if assessment.risk_level in ("high", "critical") else "info",
        details={
            "assessment_id": assessment.id,
            "browser_name": payload.browser_name,
            "os_name": payload.os_name,
            "security_score": assessment.security_score,
            "risk_level": assessment.risk_level,
        },
        ip_address=_client_ip(request),
    )
    return DeviceAssessmentResponse.model_validate(assessment)


@router.get("/findings", response_model=List[SecurityFindingResponse])
def list_findings(
    device_id: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    finding_status: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: Operator = Depends(get_current_operator),
) -> List[SecurityFindingResponse]:
    """List security findings across assessed devices."""
    query = db.query(SecurityFinding)
    if device_id:
        query = query.filter(SecurityFinding.device_id == device_id)
    if severity:
        query = query.filter(SecurityFinding.severity == severity)
    if finding_status:
        query = query.filter(SecurityFinding.status == finding_status)
    findings = query.order_by(SecurityFinding.created_at.desc()).all()
    return [SecurityFindingResponse.model_validate(f) for f in findings]


@router.patch("/findings/{finding_id}", response_model=SecurityFindingResponse)
def update_finding_status(
    finding_id: str,
    payload: FindingStatusUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_operator: Operator = Depends(get_current_operator),
) -> SecurityFindingResponse:
    """Update triage status of a security finding."""
    finding = db.query(SecurityFinding).filter(SecurityFinding.id == finding_id).first()
    if not finding:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found.")
    finding.status = payload.status
    db.commit()
    db.refresh(finding)
    record_audit_event(
        db,
        actor_type="operator",
        actor_id=current_operator.id,
        action="research.finding_updated",
        target_type="finding",
        target_id=finding.id,
        details={"status": payload.status, "rule_id": finding.rule_id},
        ip_address=_client_ip(request),
    )
    return SecurityFindingResponse.model_validate(finding)
