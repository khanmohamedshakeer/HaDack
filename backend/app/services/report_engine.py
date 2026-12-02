"""HaDack Reporting Engine — generates forensic-grade PDF assessment reports."""

import io
import json
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.device import Device
from app.models.security_finding import DeviceAssessment


def generate_assessment_pdf(device: Device, assessment: DeviceAssessment) -> bytes:
    """Render a structured PDF security assessment report for an Android device."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"HaDack Security Report - {device.name}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "HaDackTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "HaDackSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        "HaDackSection",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "HaDackBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
    )

    elements = [
        Paragraph("HaDack Security Assessment Report", title_style),
        Paragraph(
            f"Advanced Android Cybersecurity Research Platform | Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            subtitle_style,
        ),
        Paragraph("1. Device & Assessment Summary", section_style),
    ]

    summary_rows = [
        ["Device Name", device.name, "Assessment ID", assessment.id[:12] + "..."],
        ["Manufacturer / Model", f"{device.manufacturer} {device.model}", "Security Score", f"{assessment.security_score} / 100"],
        ["Android Version", f"{assessment.android_version} (API {assessment.sdk_int})", "Risk Level", assessment.risk_level.upper()],
        ["Security Patch", assessment.security_patch or "Unknown", "Findings Count", str(len(assessment.findings))],
    ]
    summary_table = Table(summary_rows, colWidths=[38 * mm, 52 * mm, 35 * mm, 47 * mm])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 10))

    elements.append(Paragraph("2. Vulnerability Findings & Remediation", section_style))
    if not assessment.findings:
        elements.append(
            Paragraph("No security misconfigurations or high-risk findings were detected in this assessment.", body_style)
        )
    else:
        for idx, finding in enumerate(assessment.findings, start=1):
            elements.append(
                Paragraph(
                    f"<b>{idx}. [{finding.severity.upper()}] {finding.title}</b> ({finding.rule_id} - {finding.category})",
                    body_style,
                )
            )
            elements.append(Paragraph(f"Description: {finding.description}", body_style))
            elements.append(
                Paragraph(f"Evidence: <font name='Courier' size='8'>{json.dumps(finding.evidence)}</font>", body_style)
            )
            elements.append(Paragraph(f"Remediation: {finding.remediation}", body_style))
            elements.append(Spacer(1, 7))

    elements.append(Paragraph("3. Configuration Snapshot", section_style))
    cfg_rows = [["Setting", "Observed Value"]]
    limitations = assessment.configuration_snapshot.get("limitations")
    for k, v in assessment.configuration_snapshot.items():
        if k == "limitations":
            continue
        cfg_rows.append([str(k), str(v)])
    cfg_table = Table(cfg_rows, colWidths=[85 * mm, 87 * mm])
    cfg_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(cfg_table)

    if isinstance(limitations, list) and limitations:
        elements.append(Paragraph("4. Assessment Limitations", section_style))
        for item in limitations:
            elements.append(Paragraph(f"• {item}", body_style))

    doc.build(elements)
    return buffer.getvalue()
