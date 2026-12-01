"""Reporting Engine routes for exporting PDF forensic assessment reports."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.operator import Operator
from app.models.security_finding import DeviceAssessment
from app.security.rate_limit import rate_limit_general
from app.services.audit_service import record_audit_event
from app.services.auth_service import get_current_operator
from app.services.device_service import get_device_or_404
from app.services.report_engine import generate_assessment_pdf

router = APIRouter(
    prefix="/api/v1/reports",
    tags=["Reporting Engine"],
    dependencies=[Depends(rate_limit_general)],
)


@router.get("/assessments/{assessment_id}/pdf")
def export_assessment_pdf(
    assessment_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_operator: Operator = Depends(get_current_operator),
) -> Response:
    """Export an assessment and its security findings as a PDF report."""
    assessment = db.query(DeviceAssessment).filter(DeviceAssessment.id == assessment_id).first()
    if not assessment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
    device = get_device_or_404(db, assessment.device_id)
    pdf_bytes = generate_assessment_pdf(device, assessment)

    record_audit_event(
        db,
        actor_type="operator",
        actor_id=current_operator.id,
        action="report.exported_pdf",
        target_type="assessment",
        target_id=assessment.id,
        details={"device_id": device.id},
        ip_address=request.client.host if request.client else None,
    )

    filename = f"hadack-report-{device.model.replace(' ', '_')}-{assessment.id[:8]}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
