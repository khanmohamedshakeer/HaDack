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
