from tests.conftest import login


def test_login_me_logout(client):
    r = login(client, "  Student@CanteenGo.test ")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["user"]["role"] == "customer"
    assert body["user"]["stalls"] == []
    assert "cg_session" in client.cookies and "cg_csrf" in client.cookies

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "student@canteengo.test"

    # Logout without the CSRF header is refused.
    assert client.post("/api/v1/auth/logout").status_code == 403
    r = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": body["csrf_token"]})
    assert r.status_code == 204
    client.cookies.clear()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_session_cookie_is_httponly(client):
    r = login(client, "student@canteengo.test")
    cookies = r.headers.get_list("set-cookie")
    session_cookie = next(c for c in cookies if c.startswith("cg_session="))
    assert "HttpOnly" in session_cookie and "samesite=lax" in session_cookie.lower()
    csrf_cookie = next(c for c in cookies if c.startswith("cg_csrf="))
    assert "HttpOnly" not in csrf_cookie


def test_staff_sees_assigned_stall(client):
    r = login(client, "sweettooth@canteengo.test")
    assert r.status_code == 200
    user = r.json()["user"]
    assert user["role"] == "staff"
    assert [s["slug"] for s in user["stalls"]] == ["sweet-tooth"]


def test_wrong_password_and_unknown_email(client):
    for email, pw in [("student@canteengo.test", "nope"), ("nobody@canteengo.test", "nope")]:
        r = login(client, email, pw)
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "invalid_credentials"


def test_login_rejects_foreign_origin(client):
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "student@canteengo.test", "password": "x"},
        headers={"Origin": "https://evil.example"},
    )
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "bad_origin"


def test_invalid_input_uses_error_envelope(client):
    r = client.post("/api/v1/auth/login", json={"email": "a"})
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "invalid_input"
    assert {d["field"] for d in err["details"]} >= {"email", "password"}


def test_me_requires_session(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "not_authenticated"
