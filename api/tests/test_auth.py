"""Phase 2 auth tests: .edu OTP issuance, verification, campus gating, /me, rate limit."""

VALID_EMAIL = "student@sfsu.edu"
BAD_EMAIL = "someone@gmail.com"


def _code_key(email: str) -> str:
    return f"otp:code:{email.lower()}"


def _request_otp(client, email):
    return client.post("/auth/request-otp", json={"edu_email": email})


def _login(client, redis_db, email=VALID_EMAIL):
    """Full happy-path login: request code, read it from Redis, verify, return token."""
    assert _request_otp(client, email).status_code == 200
    code = redis_db.get(_code_key(email))
    resp = client.post("/auth/verify-otp", json={"edu_email": email, "code": code})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_request_otp_valid_domain_issues_code(client, redis_db):
    resp = _request_otp(client, VALID_EMAIL)
    assert resp.status_code == 200
    code = redis_db.get(_code_key(VALID_EMAIL))
    assert code is not None and len(code) == 6 and code.isdigit()


def test_request_otp_unknown_domain_rejected(client, redis_db):
    resp = _request_otp(client, BAD_EMAIL)
    assert resp.status_code == 400
    assert redis_db.get(_code_key(BAD_EMAIL)) is None


def test_verify_otp_correct_code_returns_token(client, redis_db):
    token = _login(client, redis_db)
    assert isinstance(token, str) and token.count(".") == 2  # JWT


def test_verify_otp_wrong_code_is_401(client, redis_db):
    _request_otp(client, VALID_EMAIL)
    real = redis_db.get(_code_key(VALID_EMAIL))
    wrong = "111111" if real != "111111" else "222222"
    resp = client.post("/auth/verify-otp", json={"edu_email": VALID_EMAIL, "code": wrong})
    assert resp.status_code == 401


def test_verify_otp_without_request_is_401(client):
    # No code was ever issued -> treated as invalid/expired.
    resp = client.post("/auth/verify-otp", json={"edu_email": VALID_EMAIL, "code": "123456"})
    assert resp.status_code == 401


def test_me_requires_auth(client):
    assert client.get("/me").status_code == 401


def test_me_returns_user_campus(client, redis_db):
    token = _login(client, redis_db)
    resp = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["edu_email"].lower() == VALID_EMAIL
    assert body["campus"]["name"] == "San Francisco State University"
    assert body["interests"] == []


def test_patch_me_updates_profile_and_interests(client, redis_db, seeded_interest_ids):
    token = _login(client, redis_db)
    headers = {"Authorization": f"Bearer {token}"}
    chosen = seeded_interest_ids[:3]
    resp = client.patch(
        "/me",
        headers=headers,
        json={"display_name": "Sam", "bio": "hi there", "interest_ids": chosen},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["display_name"] == "Sam"
    assert body["bio"] == "hi there"
    assert sorted(i["id"] for i in body["interests"]) == sorted(chosen)


def test_patch_me_rejects_unknown_interest(client, redis_db):
    token = _login(client, redis_db)
    resp = client.patch(
        "/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"interest_ids": [999999]},
    )
    assert resp.status_code == 400


def test_request_otp_rate_limited(client):
    # Default limit is 5 per window; the 6th request in the window is rejected.
    codes = [_request_otp(client, VALID_EMAIL).status_code for _ in range(6)]
    assert codes[:5] == [200, 200, 200, 200, 200]
    assert codes[5] == 429
