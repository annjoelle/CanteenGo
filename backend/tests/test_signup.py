from tests.conftest import new_client

ORIGIN = {"Origin": "http://localhost:5173"}


def _signup(client, **overrides):
    body = {
        "email": "juana@student.test",
        "password": "a-good-password",
        "display_name": "Juana Dela Cruz",
        "student_number": "2023000001",
        "course": "BS Information Technology",
    }
    body.update(overrides)
    return client.post("/api/v1/auth/signup", json=body, headers=ORIGIN)


def test_signup_creates_customer_and_signs_in():
    c = new_client()
    r = _signup(c, email="  New.Student@Student.test ", student_number="2023000101")
    assert r.status_code == 201, r.text
    user = r.json()["user"]
    assert user["role"] == "customer" and user["email"] == "new.student@student.test"
    assert user["course"] == "BS Information Technology"
    assert "student_number" not in user  # never echoed back
    assert c.get("/api/v1/auth/me").status_code == 200


def test_signup_duplicates_are_409():
    c = new_client()
    assert _signup(c, email="dup@student.test", student_number="2023000201").status_code == 201
    r = _signup(new_client(), email="DUP@student.test", student_number="2023000202")
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"
    r = _signup(new_client(), email="other@student.test", student_number="2023000201")
    assert r.status_code == 409 and r.json()["error"]["code"] == "student_number_taken"


def test_signup_validation():
    c = new_client()
    r = _signup(c, email="bad", password="short", student_number="12AB", display_name=" ")
    assert r.status_code == 422
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert fields == {"email", "password", "student_number", "display_name"}


def test_signup_rejects_foreign_origin():
    c = new_client()
    r = c.post(
        "/api/v1/auth/signup",
        json={"email": "x@y.test", "password": "longenough", "display_name": "X Y", "student_number": "2023000301"},
        headers={"Origin": "https://evil.example"},
    )
    assert r.status_code == 403
