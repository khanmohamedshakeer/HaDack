"""Security Research Engine and PDF Reporting Engine API tests."""


def test_security_assessment_and_pdf_report(client, auth_headers):
    dev_res = client.post(
        "/api/v1/devices/register",
        json={
            "device_identifier": "samsung-s23-lab-02",
            "name": "Galaxy S23 Lab",
            "manufacturer": "Samsung",
            "model": "SM-S911B",
            "android_version": "13",
            "sdk_int": 33,
            "security_patch": "2024-01-01",
        },
        headers=auth_headers,
    )
    device_id = dev_res.json()["id"]

    assess_res = client.post(
        "/api/v1/research/assessments",
        json={
            "device_id": device_id,
            "android_version": "13",
            "sdk_int": 33,
            "security_patch": "2024-01-01",
            "configuration": {
                "developer_options_enabled": True,
                "usb_debugging_enabled": True,
                "adb_over_network_enabled": True,
                "unknown_sources_enabled": True,
                "screen_lock_enabled": True,
                "device_encrypted": True,
                "selinux_mode": "enforcing",
                "play_protect_enabled": True,
                "verified_boot_state": "green",
                "is_rooted_or_unlocked": False,
            },
            "permissions": [
                {
                    "package_name": "com.example.labapp",
                    "app_label": "Lab App",
                    "is_system_app": False,
                    "granted_dangerous_permissions": [
                        "android.permission.CAMERA",
                        "android.permission.RECORD_AUDIO",
                        "android.permission.ACCESS_FINE_LOCATION",
                    ],
                }
            ],
            "diagnostic_logs": [
                {
                    "timestamp": "2026-12-01T12:00:00Z",
                    "level": "INFO",
                    "tag": "HaDackAudit",
                    "message": "Configuration snapshot collected.",
                }
            ],
        },
        headers=auth_headers,
    )
    assert assess_res.status_code == 201
    assessment = assess_res.json()
    assert assessment["security_score"] < 100
    assert len(assessment["findings"]) >= 4

    finding_id = assessment["findings"][0]["id"]
    upd = client.patch(
        f"/api/v1/research/findings/{finding_id}",
        json={"status": "acknowledged"},
        headers=auth_headers,
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "acknowledged"

    pdf_res = client.get(
        f"/api/v1/reports/assessments/{assessment['id']}/pdf",
        headers=auth_headers,
    )
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF")


def test_zero_install_browser_assessment_workflow(client, auth_headers):
    sess_res = client.post(
        "/api/v1/sessions",
        json={
            "title": "Zero-Install Android Chrome Check",
            "purpose": "Assess browser transport and security capabilities.",
            "duration_minutes": 30,
            "invitation_ttl_minutes": 10,
        },
        headers=auth_headers,
    )
    assert sess_res.status_code == 201
    raw_token = sess_res.json()["invitation_token"]
    session_id = sess_res.json()["session"]["id"]

    submit = client.post(
        "/api/v1/research/browser-assessments",
        json={
            "invitation_token": raw_token,
            "browser_name": "Chrome",
            "browser_version": "115.0.0.0",
            "os_name": "Android",
            "os_version": "14",
            "platform": "Linux armv8l",
            "user_agent": "Mozilla/5.0 (Linux; Android 14) Chrome/115.0.0.0 Mobile Safari/537.36",
            "screen_width": 412,
            "screen_height": 915,
            "viewport_width": 412,
            "viewport_height": 780,
            "device_pixel_ratio": 2.625,
            "is_secure_context": True,
            "https_used": True,
            "webrtc_supported": True,
            "connection_info": {"effective_type": "4g", "downlink_mbps": 10.0, "rtt_ms": 50},
            "security_features": {
                "web_crypto": True,
                "service_worker": True,
                "webauthn": True,
                "permissions_api": True,
                "clipboard_api": True,
                "cookies_enabled": True,
            },
        },
    )
    assert submit.status_code == 201
    data = submit.json()
    assert data["session_id"] == session_id
    assert data["configuration_snapshot"]["assessment_mode"] == "zero_install_browser"
    assert len(data["configuration_snapshot"]["limitations"]) >= 1
    rule_ids = [f["rule_id"] for f in data["findings"]]
    assert "WEB-BROW-001" in rule_ids

    # Token cannot be reused
    reuse = client.post(
        "/api/v1/research/browser-assessments",
        json={
            "invitation_token": raw_token,
            "browser_name": "Chrome",
            "os_name": "Android",
            "user_agent": "Mozilla/5.0",
            "screen_width": 400,
            "screen_height": 800,
            "viewport_width": 400,
            "viewport_height": 700,
            "is_secure_context": True,
            "https_used": True,
            "webrtc_supported": True,
            "security_features": {},
        },
    )
    assert reuse.status_code == 410

    # Session must NOT have screen sharing or remote support authorized
    sess_detail = client.get(f"/api/v1/sessions/{session_id}", headers=auth_headers).json()
    assert sess_detail["screen_sharing_consented"] is False
    assert sess_detail["remote_support_consented"] is False

    # PDF export succeeds
    pdf_res = client.get(f"/api/v1/reports/assessments/{data['id']}/pdf", headers=auth_headers)
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF")
