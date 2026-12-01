"""Session creation, single-use invitation, expiration, authorization, and WS tests."""

from datetime import datetime, timedelta, timezone

from app.models.session import InvitationToken


def test_invitation_and_device_owner_approval_workflow(client, auth_headers):
    # 1. Operator creates session
    create_res = client.post(
        "/api/v1/sessions",
        json={
            "title": "Android 14 Permission Audit",
            "purpose": "Evaluate runtime permission prompts and TLS pinning behavior.",
            "duration_minutes": 45,
            "invitation_ttl_minutes": 10,
        },
        headers=auth_headers,
    )
    assert create_res.status_code == 201
    created = create_res.json()
    session_id = created["session"]["id"]
    raw_token = created["invitation_token"]
    assert created["session"]["status"] == "pending_approval"

    # 2. Device verifies invitation and inspects purpose
    verify_res = client.get(f"/api/v1/sessions/invitations/{raw_token}/verify")
    assert verify_res.status_code == 200
    verified = verify_res.json()
    assert verified["valid"] is True
    assert verified["session_id"] == session_id
    assert "TLS pinning" in verified["purpose"]

    # 3. Device owner explicitly approves session
    auth_res = client.post(
        "/api/v1/sessions/authorize",
        json={
            "invitation_token": raw_token,
            "approved": True,
            "screen_sharing_consented": True,
            "remote_support_consented": False,
            "device": {
                "device_identifier": "pixel-7-lab-01",
                "name": "Pixel 7 Research",
                "manufacturer": "Google",
                "model": "Pixel 7",
                "android_version": "14",
                "sdk_int": 34,
            },
        },
    )
    assert auth_res.status_code == 200
    auth_data = auth_res.json()
    assert auth_data["session"]["status"] == "active"
    assert auth_data["session"]["screen_sharing_consented"] is True
    assert auth_data["session"]["remote_support_consented"] is False
    assert auth_data["device_token"] is not None

    # 4. Single-use enforcement: reusing token must fail with 410 Gone
    reuse = client.get(f"/api/v1/sessions/invitations/{raw_token}/verify")
    assert reuse.status_code == 410

    # 5. Raw invitation token must never appear in audit logs
    logs = client.get("/api/v1/audit-logs", headers=auth_headers).json()
    assert raw_token not in str(logs)

    # 6. WebSocket signaling works when screen sharing is consented, blocks unconsented remote support
    device_token = auth_data["device_token"]
    operator_token = auth_headers["Authorization"].split(" ")[1]

    with client.websocket_connect(f"/ws/sessions/{session_id}?token={device_token}") as dev_ws:
        with client.websocket_connect(f"/ws/sessions/{session_id}?token={operator_token}") as op_ws:
            # Consume initial peer_status frames
            dev_ws.receive_json()
            op_ws.receive_json()

            # Unconsented remote_support_action must be blocked
            op_ws.send_json({"type": "remote_support_action", "action": "tap", "x": 100, "y": 200})
            err = op_ws.receive_json()
            assert err["type"] == "error"

            # Consented screen_state / webrtc_offer is relayed
            dev_ws.send_json({"type": "screen_state", "streaming": True})
            relayed = op_ws.receive_json()
            assert relayed["type"] == "screen_state"
            assert relayed["streaming"] is True

    # 7. Terminate session
    term = client.post(
        f"/api/v1/sessions/{session_id}/terminate",
        json={"reason": "Testing complete"},
        headers=auth_headers,
    )
    assert term.status_code == 200
    assert term.json()["status"] == "terminated"


def test_expired_invitation_rejected(client, auth_headers, db_session):
    create_res = client.post(
        "/api/v1/sessions",
        json={
            "title": "Expiry Test",
            "purpose": "Verify expired invitations cannot be redeemed.",
            "duration_minutes": 30,
            "invitation_ttl_minutes": 5,
        },
        headers=auth_headers,
    )
    raw_token = create_res.json()["invitation_token"]

    inv = db_session.query(InvitationToken).first()
    inv.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()

    verify_res = client.get(f"/api/v1/sessions/invitations/{raw_token}/verify")
    assert verify_res.status_code == 410
