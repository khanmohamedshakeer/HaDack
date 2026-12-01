"""Authentication and operator profile API tests."""


def test_register_login_and_me(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "analyst@hadack.local",
            "full_name": "Security Analyst",
            "password": "VerySecurePassword!2026",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["operator"]["email"] == "analyst@hadack.local"
    assert data["operator"]["role"] == "admin"
    assert "hashed_password" not in data["operator"]

    # Duplicate email rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "analyst@hadack.local",
            "full_name": "Duplicate",
            "password": "VerySecurePassword!2026",
        },
    )
    assert dup.status_code == 409

    # Login succeeds
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@hadack.local", "password": "VerySecurePassword!2026"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    # /me returns profile
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "analyst@hadack.local"


def test_invalid_login_rejected_and_logged(client, auth_headers):
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "lead@hadack.local", "password": "WrongPassword123"},
    )
    assert bad.status_code == 401

    logs = client.get("/api/v1/audit-logs", headers=auth_headers)
    assert logs.status_code == 200
    actions = [entry["action"] for entry in logs.json()]
    assert "operator.login_failed" in actions
