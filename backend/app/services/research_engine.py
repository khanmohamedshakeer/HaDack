"""HaDack Security Research Engine for Android configuration & permission auditing."""

from datetime import datetime, timezone
from typing import List

from sqlalchemy.orm import Session

from app.models.security_finding import DeviceAssessment, SecurityFinding
from app.schemas.research import AssessmentSubmitRequest, BrowserAssessmentSubmitRequest

_HIGH_RISK_PERMISSIONS = {
    "android.permission.READ_SMS",
    "android.permission.RECEIVE_SMS",
    "android.permission.READ_CALL_LOG",
    "android.permission.RECORD_AUDIO",
    "android.permission.CAMERA",
    "android.permission.ACCESS_FINE_LOCATION",
    "android.permission.ACCESS_BACKGROUND_LOCATION",
    "android.permission.SYSTEM_ALERT_WINDOW",
    "android.permission.BIND_ACCESSIBILITY_SERVICE",
    "android.permission.REQUEST_INSTALL_PACKAGES",
}

_SEVERITY_PENALTY = {
    "critical": 25,
    "high": 15,
    "medium": 8,
    "low": 3,
    "info": 0,
}


def _compute_risk_level(score: int) -> str:
    if score >= 85:
        return "low"
    if score >= 65:
        return "medium"
    if score >= 40:
        return "high"
    return "critical"


def _evaluate_rules(payload: AssessmentSubmitRequest) -> List[dict]:
    findings: List[dict] = []
    cfg = payload.configuration

    # 1. Android OS / SDK support check (Android 12 = SDK 31 minimum recommended baseline)
    if payload.sdk_int < 31:
        findings.append(
            {
                "rule_id": "AND-OS-001",
                "title": "Outdated Android OS Version (Below Android 12 / API 31)",
                "category": "OS & Patch Management",
                "severity": "high",
                "description": (
                    f"Device is running Android {payload.android_version} (API {payload.sdk_int}), "
                    "which no longer receives active monthly security bulletins from AOSP."
                ),
                "evidence": {"android_version": payload.android_version, "sdk_int": payload.sdk_int},
                "remediation": "Upgrade test device firmware to Android 13+ or isolate on a segmented research VLAN.",
            }
        )

    # 2. Security patch staleness check (> 180 days)
    if payload.security_patch:
        try:
            patch_dt = datetime.strptime(payload.security_patch[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
            age_days = (datetime.now(timezone.utc) - patch_dt).days
            if age_days > 180:
                findings.append(
                    {
                        "rule_id": "AND-PATCH-001",
                        "title": "Stale Android Security Patch Level",
                        "category": "OS & Patch Management",
                        "severity": "medium",
                        "description": f"Security patch level {payload.security_patch} is {age_days} days old.",
                        "evidence": {"security_patch": payload.security_patch, "age_days": age_days},
                        "remediation": "Install the latest vendor security maintenance release (SMR).",
                    }
                )
        except ValueError:
            pass

    # 3. ADB over network
    if cfg.adb_over_network_enabled:
        findings.append(
            {
                "rule_id": "AND-CFG-001",
                "title": "ADB Over Network Enabled",
                "category": "Debug & Attack Surface",
                "severity": "critical",
                "description": "Wireless ADB debugging is active, exposing shell and package management on the local network.",
                "evidence": {"adb_over_network_enabled": True},
                "remediation": "Disable Wireless Debugging in Developer Options immediately after local lab testing.",
            }
        )

    # 4. USB debugging
    if cfg.usb_debugging_enabled:
        findings.append(
            {
                "rule_id": "AND-CFG-002",
                "title": "USB Debugging (ADB) Enabled",
                "category": "Debug & Attack Surface",
                "severity": "medium",
                "description": "USB Debugging is enabled; physical USB access could allow authorized host debugging.",
                "evidence": {"usb_debugging_enabled": True},
                "remediation": "Disable USB debugging when not actively conducting instrumentation.",
            }
        )

    # 5. SELinux enforcing check
    if cfg.selinux_mode != "enforcing":
        findings.append(
            {
                "rule_id": "AND-MAC-001",
                "title": f"SELinux Not Enforcing ({cfg.selinux_mode})",
                "category": "Platform Integrity",
                "severity": "critical" if cfg.selinux_mode == "disabled" else "high",
                "description": "Mandatory Access Control (SELinux) is not in enforcing mode, weakening process sandboxing.",
                "evidence": {"selinux_mode": cfg.selinux_mode},
                "remediation": "Restore stock kernel/boot image with SELinux enforcing enabled.",
            }
        )

    # 6. Storage encryption
    if not cfg.device_encrypted:
        findings.append(
            {
                "rule_id": "AND-ENC-001",
                "title": "Device Storage Encryption Disabled",
                "category": "Data Protection",
                "severity": "high",
                "description": "File-based or full-disk encryption is not active on the device.",
                "evidence": {"device_encrypted": False},
                "remediation": "Enable file-based encryption (FBE) in device security settings.",
            }
        )

    # 7. Screen lock
    if not cfg.screen_lock_enabled:
        findings.append(
            {
                "rule_id": "AND-AUTH-001",
                "title": "No Device Screen Lock Configured",
                "category": "Authentication",
                "severity": "high",
                "description": "Device lacks a PIN, pattern, password, or biometric lock screen.",
                "evidence": {"screen_lock_enabled": False},
                "remediation": "Enforce a minimum 6-digit PIN or alphanumeric passphrase.",
            }
        )

    # 8. Unknown sources / sideloading
    if cfg.unknown_sources_enabled:
        findings.append(
            {
                "rule_id": "AND-APP-001",
                "title": "Install from Unknown Sources Permitted",
                "category": "Application Security",
                "severity": "medium",
                "description": "One or more apps are permitted to sideload APKs outside managed stores.",
                "evidence": {"unknown_sources_enabled": True},
                "remediation": "Revoke REQUEST_INSTALL_PACKAGES permission for non-essential apps.",
            }
        )

    # 9. Rooted / unlocked bootloader
    if cfg.is_rooted_or_unlocked or cfg.verified_boot_state in ("orange", "red"):
        findings.append(
            {
                "rule_id": "AND-INT-001",
                "title": "Root Access or Unlocked Bootloader Detected",
                "category": "Platform Integrity",
                "severity": "high",
                "description": "Device reports root privileges or an unlocked/unverified boot state.",
                "evidence": {
                    "is_rooted_or_unlocked": cfg.is_rooted_or_unlocked,
                    "verified_boot_state": cfg.verified_boot_state,
                },
                "remediation": "Use locked-bootloader production builds for baseline compliance testing.",
            }
        )

    # 10. Play Protect
    if not cfg.play_protect_enabled:
        findings.append(
            {
                "rule_id": "AND-APP-002",
                "title": "Google Play Protect Disabled",
                "category": "Application Security",
                "severity": "low",
                "description": "On-device application verification (Play Protect) is turned off.",
                "evidence": {"play_protect_enabled": False},
                "remediation": "Enable Google Play Protect app scanning.",
            }
        )

    # 11. Permission inventory analysis for third-party apps with excessive dangerous permissions
    overprivileged_apps = []
    for entry in payload.permissions:
        if entry.is_system_app:
            continue
        risky = [p for p in entry.granted_dangerous_permissions if p in _HIGH_RISK_PERMISSIONS]
        if len(risky) >= 3:
            overprivileged_apps.append(
                {"package_name": entry.package_name, "dangerous_permissions": risky}
            )

    if overprivileged_apps:
        findings.append(
            {
                "rule_id": "AND-PERM-001",
                "title": "Third-Party Applications with Excessive High-Risk Permissions",
                "category": "Permission Hygiene",
                "severity": "medium",
                "description": (
                    f"{len(overprivileged_apps)} non-system app(s) hold 3 or more high-risk permissions."
                ),
                "evidence": {"apps": overprivileged_apps[:10]},
                "remediation": "Audit and revoke unnecessary background location, SMS, accessibility, or overlay permissions.",
            }
        )

    return findings


def run_security_assessment(
    db: Session,
    payload: AssessmentSubmitRequest,
) -> DeviceAssessment:
    """Evaluate submitted device telemetry, persist assessment and findings."""
    evaluated = _evaluate_rules(payload)
    penalty = sum(_SEVERITY_PENALTY.get(item["severity"], 0) for item in evaluated)
    score = max(0, min(100, 100 - penalty))
    risk_level = _compute_risk_level(score)

    assessment = DeviceAssessment(
        device_id=payload.device_id,
        session_id=payload.session_id,
        android_version=payload.android_version,
        sdk_int=payload.sdk_int,
        security_patch=payload.security_patch,
        security_score=score,
        risk_level=risk_level,
        configuration_snapshot=payload.configuration.model_dump(),
        permission_inventory=[p.model_dump() for p in payload.permissions],
        diagnostic_logs=[d.model_dump() for d in payload.diagnostic_logs[:200]],
    )
    db.add(assessment)
    db.flush()

    for item in evaluated:
        finding = SecurityFinding(
            assessment_id=assessment.id,
            device_id=payload.device_id,
            rule_id=item["rule_id"],
            title=item["title"],
            category=item["category"],
            severity=item["severity"],
            description=item["description"],
            evidence=item["evidence"],
            remediation=item["remediation"],
        )
        db.add(finding)

    db.commit()
    db.refresh(assessment)
    return assessment


_BROWSER_LIMITATIONS = [
    "Browser-based assessment only inspects attributes legitimately exposed by standard Web APIs.",
    "Operating system kernel patch level, SELinux state, and installed third-party packages are not accessible from a browser.",
    "Browser version checks are only flagged when a reliable major version is exposed by the User-Agent or UA-CH API.",
]


def _parse_major_version(version_str: str | None) -> int | None:
    if not version_str:
        return None
    head = version_str.split(".", 1)[0].strip()
    return int(head) if head.isdigit() else None


def run_browser_security_assessment(
    db: Session,
    payload: BrowserAssessmentSubmitRequest,
    *,
    device_id: str,
    session_id: str,
) -> DeviceAssessment:
    """Evaluate legitimately exposed browser security attributes and persist findings."""
    findings: List[dict] = []

    if not payload.https_used:
        findings.append(
            {
                "rule_id": "WEB-TLS-001",
                "title": "Assessment Loaded Over Insecure HTTP",
                "category": "Transport Security",
                "severity": "high",
                "description": "The page was not served over HTTPS, exposing session metadata to network interception.",
                "evidence": {"https_used": False},
                "remediation": "Serve the assessment platform strictly over HTTPS with HSTS enabled.",
            }
        )

    if not payload.is_secure_context:
        findings.append(
            {
                "rule_id": "WEB-CTX-001",
                "title": "Browser Not Running in a Secure Context",
                "category": "Browser Security Context",
                "severity": "high",
                "description": "window.isSecureContext is false, which disables WebCrypto, WebAuthn, and Service Workers.",
                "evidence": {"is_secure_context": False},
                "remediation": "Ensure the origin uses valid TLS certificates and HTTPS.",
            }
        )

    if not payload.webrtc_supported:
        findings.append(
            {
                "rule_id": "WEB-RTC-001",
                "title": "WebRTC Unavailable in Browser",
                "category": "Browser Capabilities",
                "severity": "low",
                "description": "RTCPeerConnection is not exposed; peer-to-peer WebRTC diagnostics are unavailable.",
                "evidence": {"webrtc_supported": False},
                "remediation": "No action required unless WebRTC media diagnostics are needed.",
            }
        )

    feats = payload.security_features
    missing_security_apis = [
        name
        for name, supported in (
            ("WebCrypto (crypto.subtle)", feats.web_crypto),
            ("WebAuthn (PublicKeyCredential)", feats.webauthn),
            ("Service Worker", feats.service_worker),
        )
        if not supported
    ]
    if missing_security_apis:
        findings.append(
            {
                "rule_id": "WEB-FEAT-001",
                "title": "Modern Browser Security APIs Unavailable",
                "category": "Browser Security Features",
                "severity": "medium",
                "description": f"Missing security-related Web APIs: {', '.join(missing_security_apis)}.",
                "evidence": {"missing_apis": missing_security_apis},
                "remediation": "Use an up-to-date browser over HTTPS to enable WebCrypto and WebAuthn.",
            }
        )

    major_ver = _parse_major_version(payload.browser_version)
    browser_lower = payload.browser_name.lower()
    if major_ver is not None and ("chrome" in browser_lower or "firefox" in browser_lower or "edge" in browser_lower):
        if major_ver < 120:
            findings.append(
                {
                    "rule_id": "WEB-BROW-001",
                    "title": f"Potentially Outdated {payload.browser_name} Version ({payload.browser_version})",
                    "category": "Browser Patch Currency",
                    "severity": "medium",
                    "description": (
                        f"Identified {payload.browser_name} major version {major_ver}, which is behind current "
                        "security release baselines."
                    ),
                    "evidence": {
                        "browser_name": payload.browser_name,
                        "browser_version": payload.browser_version,
                    },
                    "remediation": "Update the browser to the latest stable release via the device app store.",
                }
            )

    penalty = sum(_SEVERITY_PENALTY.get(item["severity"], 0) for item in findings)
    score = max(0, min(100, 100 - penalty))
    risk_level = _compute_risk_level(score)

    snapshot = {
        "assessment_mode": "zero_install_browser",
        "browser_name": payload.browser_name,
        "browser_version": payload.browser_version,
        "os_name": payload.os_name,
        "os_version": payload.os_version,
        "platform": payload.platform,
        "user_agent": payload.user_agent,
        "screen_dimensions": f"{payload.screen_width}x{payload.screen_height}",
        "viewport_dimensions": f"{payload.viewport_width}x{payload.viewport_height}",
        "device_pixel_ratio": payload.device_pixel_ratio,
        "is_secure_context": payload.is_secure_context,
        "https_used": payload.https_used,
        "webrtc_supported": payload.webrtc_supported,
        "connection_info": payload.connection_info.model_dump() if payload.connection_info else None,
        "security_features": feats.model_dump(),
        "limitations": _BROWSER_LIMITATIONS,
    }

    assessment = DeviceAssessment(
        device_id=device_id,
        session_id=session_id,
        android_version=payload.os_version or payload.os_name,
        sdk_int=0,
        security_patch=None,
        security_score=score,
        risk_level=risk_level,
        configuration_snapshot=snapshot,
        permission_inventory=[],
        diagnostic_logs=[
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "level": "INFO",
                "tag": "HaDackBrowserAssessment",
                "message": f"Zero-install browser assessment completed ({payload.browser_name} on {payload.os_name}).",
            }
        ],
    )
    db.add(assessment)
    db.flush()

    for item in findings:
        finding = SecurityFinding(
            assessment_id=assessment.id,
            device_id=device_id,
            rule_id=item["rule_id"],
            title=item["title"],
            category=item["category"],
            severity=item["severity"],
            description=item["description"],
            evidence=item["evidence"],
            remediation=item["remediation"],
        )
        db.add(finding)

    db.commit()
    db.refresh(assessment)
    return assessment
