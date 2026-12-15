"""Phase 10: a consolidated audit of the HARD CONSTRAINTS, each as a test."""

import httpx

IMG = b"\xff\xd8\xff\xe0constraint-jpeg"


def _paths():
    from app.main import app

    # Included routers aren't flattened into app.routes on current FastAPI, so
    # read every API path from the OpenAPI schema plus the top-level routes.
    return set(app.openapi()["paths"]) | {
        r.path for r in app.routes if getattr(r, "path", None)
    }


# --- Campus scoping is server-side and absolute -----------------------------
def test_campus_scoping_is_absolute(client, make_user, make_campus, make_activity, sfsu_campus_id):
    sfsu = make_user(sfsu_campus_id, "a@sfsu.edu")
    aid = make_activity(sfsu["headers"])["id"]
    berkeley = make_user(make_campus("Berkeley", "berkeley.edu", -122.25, 37.87), "b@berkeley.edu")

    feed_ids = [c["id"] for c in client.get("/activities", headers=berkeley["headers"]).json()]
    assert aid not in feed_ids
    assert client.get(f"/activities/{aid}", headers=berkeley["headers"]).status_code == 404


# --- No stranger 1:1 messaging; messaging only in an activity thread --------
def test_no_dm_endpoints():
    paths = _paths()
    assert {p for p in paths if "messages" in p} == {"/activities/{activity_id}/messages"}
    assert not any(
        p.startswith(("/dm", "/conversations", "/threads", "/users")) for p in paths
    )


def test_non_participant_cannot_access_thread(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "o@sfsu.edu")
    outsider = make_user(sfsu_campus_id, "x@sfsu.edu")
    aid = make_activity(owner["headers"])["id"]
    assert client.get(f"/activities/{aid}/messages", headers=outsider["headers"]).status_code == 403


# --- No PII in URLs / query strings -----------------------------------------
def test_no_pii_in_url_templates():
    assert not any(
        any(bad in p for bad in ("email", "phone", "ssn"))
        for p in _paths()
    )


# --- Reject unknown campus domains at signup --------------------------------
def test_unknown_domain_rejected(client):
    assert client.post("/auth/request-otp", json={"edu_email": "x@gmail.com"}).status_code == 400


# --- Rate-limit OTP ----------------------------------------------------------
def test_otp_rate_limited(client):
    codes = [
        client.post("/auth/request-otp", json={"edu_email": "rl@sfsu.edu"}).status_code
        for _ in range(6)
    ]
    assert codes[5] == 429


# --- Photos locked until unlock; signed URLs only; private bucket -----------
def test_photos_locked_then_signed_private(
    client, make_user, make_activity, sfsu_campus_id, force_unlock
):
    owner = make_user(sfsu_campus_id, "o@sfsu.edu")
    aid = make_activity(owner["headers"])["id"]
    photo = client.post(
        f"/activities/{aid}/photos",
        headers=owner["headers"],
        files={"file": ("s.jpg", IMG, "image/jpeg")},
    ).json()
    # Locked on read: no usable URL.
    assert photo["locked"] is True and photo["url"] is None

    force_unlock(photo["id"])
    unlocked = client.get(f"/activities/{aid}/photos", headers=owner["headers"]).json()[0]
    assert unlocked["locked"] is False and unlocked["url"]
    # Signed URL works; the same object without a signature is denied (private bucket).
    assert httpx.get(unlocked["url"]).status_code == 200
    assert httpx.get(unlocked["url"].split("?")[0]).status_code in (401, 403)


# --- Moderate on write ------------------------------------------------------
def test_moderation_blocks_message(client, make_user, make_activity, sfsu_campus_id, monkeypatch):
    from app.moderation import ModerationResult

    async def _blocked(_text):
        return ModerationResult(allowed=False)

    monkeypatch.setattr("app.routers.messages.moderate_text", _blocked)
    owner = make_user(sfsu_campus_id, "o@sfsu.edu")
    aid = make_activity(owner["headers"])["id"]
    resp = client.post(f"/activities/{aid}/messages", headers=owner["headers"], json={"body": "x"})
    assert resp.status_code == 422
