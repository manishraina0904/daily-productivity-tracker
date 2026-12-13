from tests.conftest import register_and_auth


def test_single_user_auth_login_and_profile(client):
    # Initial bootstrap shows registration enabled
    boot0 = client.get("/api/auth/bootstrap-status")
    assert boot0.status_code == 200
    assert boot0.json()["has_owner"] is False

    headers = register_and_auth(client, email="test1@example.com", name="Manish")

    # Once owner exists, bootstrap disables public registration
    boot1 = client.get("/api/auth/bootstrap-status")
    assert boot1.json()["has_owner"] is True
    assert boot1.json()["registration_enabled"] is False

    # Public second-user registration is blocked (single-user personal OS)
    dup = client.post(
        "/api/auth/register",
        json={"name": "Other", "email": "other@example.com", "password": "Password123!"},
    )
    assert dup.status_code == 403

    # Login works across devices
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "test1@example.com", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["user"]["name"] == "Manish"

    # Bad password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "test1@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Default categories + master Excel categories seeded (including break detection on 'Meals & rest')
    cats = client.get("/api/categories", headers=headers)
    assert cats.status_code == 200
    assert len(cats.json()) >= 10
    assert any(c["name"] == "Meals & rest" and c["is_break"] is True for c in cats.json())

    # Profile update
    upd = client.patch(
        "/api/auth/profile",
        headers=headers,
        json={"timezone": "America/New_York", "notification_preferences": {"soon_minutes": 10}},
    )
    assert upd.status_code == 200
    assert upd.json()["timezone"] == "America/New_York"
    assert upd.json()["notification_preferences"]["soon_minutes"] == 10


def test_direct_single_user_access_without_password(client):
    # Direct access creates single owner and returns token + synced master timetable
    direct1 = client.post("/api/auth/direct")
    assert direct1.status_code == 200
    body1 = direct1.json()
    assert body1["user"]["name"] == "Manish"
    assert body1["access_token"]

    # Subsequent direct calls reuse the exact same owner (never duplicate users)
    direct2 = client.post("/api/auth/direct")
    assert direct2.status_code == 200
    assert direct2.json()["user"]["id"] == body1["user"]["id"]

    # Endpoints work directly even without an Authorization header
    sched = client.get("/api/timetable/daily")
    assert sched.status_code == 200
    assert len(sched.json()["items"]) == 13
