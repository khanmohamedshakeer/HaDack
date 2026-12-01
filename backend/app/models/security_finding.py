"""Security assessment and finding ORM models."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DeviceAssessment(Base):
    """Point-in-time Android security configuration and permission assessment."""

    __tablename__ = "device_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    device_id: Mapped[str] = mapped_column(String(36), ForeignKey("devices.id"), index=True, nullable=False)
    session_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("research_sessions.id"), index=True, nullable=True
    )
    android_version: Mapped[str] = mapped_column(String(32), nullable=False)
    sdk_int: Mapped[int] = mapped_column(Integer, nullable=False)
    security_patch: Mapped[str | None] = mapped_column(String(32), nullable=True)
    security_score: Mapped[int] = mapped_column(Integer, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    configuration_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    permission_inventory: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    diagnostic_logs: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True, nullable=False)

    findings: Mapped[list["SecurityFinding"]] = relationship(
        "SecurityFinding", back_populates="assessment", cascade="all, delete-orphan"
    )


class SecurityFinding(Base):
    """Individual vulnerability or misconfiguration identified by the Security Research Engine."""

    __tablename__ = "security_findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    assessment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("device_assessments.id"), index=True, nullable=False
    )
    device_id: Mapped[str] = mapped_column(String(36), ForeignKey("devices.id"), index=True, nullable=False)
    rule_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    remediation: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    assessment: Mapped["DeviceAssessment"] = relationship("DeviceAssessment", back_populates="findings")
