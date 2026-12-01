"""Device registration, heartbeat, and revocation API tests."""


def test_device_lifecycle(client, auth_headers):
    payload = {
        "device_identifier": "hadack-pixel8-test-001",
        "name": "Lab Pixel 8",
        "manufacturer": "Google",
        "model": "Pixel 8",
        "android_version": "14",
        "sdk_int": 34,
        "security_patch": "2026-10-05",
        "is_rooted_or_unlocked": False,
        "owner_label": "QA Lab Bench A",
        "capabilities": {"screen_share": True, "accessibility_support": True},
    }
    res = client.post("/api/v1/devices/register", json=payload, headers=auth_headers)
    assert res.status_code == 201
    device = res.json()
    device_id = device["id"]
    assert device["status"] == "online"

    # Heartbeat
    hb = client.post(
        f"/api/v1/devices/{device_id}/heartbeat",
        json={"status": "online"},
        headers=auth_headers,
    )
    assert hb.status_code == 200
    assert hb.json()["last_seen_at"] is not None

    # List devices
    listing = client.get("/api/v1/devices", headers=auth_headers)
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    # Revoke device
    rev = client.post(f"/api/v1/devices/{device_id}/revoke", headers=auth_headers)
    assert rev.status_code == 200
    assert rev.json()["status"] == "revoked"
