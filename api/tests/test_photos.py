"""Phase 5: disposable camera / memories — locked uploads, server-side unlock
gating, signed URLs, visibility, /me/memories."""

import httpx

IMG = b"\xff\xd8\xff\xe0fake-jpeg-bytes"


def _upload(client, headers, activity_id, content=IMG):
    return client.post(
        f"/activities/{activity_id}/photos",
        headers=headers,
        files={"file": ("shot.jpg", content, "image/jpeg")},
    )


def _approve(client, act, owner, joiner):
    client.post(f"/activities/{act['id']}/requests", headers=joiner["headers"])
    client.post(
        f"/activities/{act['id']}/requests/{joiner['user_id']}/approve",
        headers=owner["headers"],
    )


def test_upload_is_locked_with_no_url(client, make_user, make_activity, sfsu_campus_id):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    act = make_activity(owner["headers"])
    resp = _upload(client, owner["headers"], act["id"])
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["locked"] is True
    assert body["url"] is None
    assert body["visibility"] == "private"

    listed = client.get(f"/activities/{act['id']}/photos", headers=owner["headers"]).json()
    assert len(listed) == 1
    assert listed[0]["locked"] is True and listed[0]["url"] is None


def test_unlock_yields_working_signed_url(
    client, make_user, make_activity, sfsu_campus_id, force_unlock
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    act = make_activity(owner["headers"])
    photo_id = _upload(client, owner["headers"], act["id"]).json()["id"]

    force_unlock(photo_id)  # simulate time past ends_at

    photo = client.get(f"/activities/{act['id']}/photos", headers=owner["headers"]).json()[0]
    assert photo["locked"] is False
    assert photo["url"] is not None

    fetched = httpx.get(photo["url"])
    assert fetched.status_code == 200
    assert fetched.content == IMG

    # The bucket is private: the same object without the signature is denied.
    unsigned = photo["url"].split("?")[0]
    assert httpx.get(unsigned).status_code in (401, 403)


def test_private_photo_never_appears_to_others(
    client, make_user, make_activity, sfsu_campus_id, force_unlock
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    member = make_user(sfsu_campus_id, "member@sfsu.edu")
    act = make_activity(owner["headers"])
    _approve(client, act, owner, member)

    photo_id = _upload(client, owner["headers"], act["id"]).json()["id"]
    force_unlock(photo_id)

    member_view = client.get(f"/activities/{act['id']}/photos", headers=member["headers"]).json()
    assert member_view == []  # private, unlocked, but not shared
    owner_view = client.get(f"/activities/{act['id']}/photos", headers=owner["headers"]).json()
    assert len(owner_view) == 1


def test_shared_visibility_respected(
    client, make_user, make_activity, sfsu_campus_id, force_unlock
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    member = make_user(sfsu_campus_id, "member@sfsu.edu")
    act = make_activity(owner["headers"])
    _approve(client, act, owner, member)

    photo_id = _upload(client, owner["headers"], act["id"]).json()["id"]
    force_unlock(photo_id)

    # Share to campus -> now visible to the other participant with a URL.
    patched = client.patch(
        f"/photos/{photo_id}", headers=owner["headers"], json={"visibility": "campus"}
    )
    assert patched.status_code == 200

    member_view = client.get(f"/activities/{act['id']}/photos", headers=member["headers"]).json()
    assert len(member_view) == 1
    assert member_view[0]["id"] == photo_id
    assert member_view[0]["url"] is not None


def test_patch_visibility_owner_only(
    client, make_user, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    member = make_user(sfsu_campus_id, "member@sfsu.edu")
    act = make_activity(owner["headers"])
    _approve(client, act, owner, member)
    photo_id = _upload(client, owner["headers"], act["id"]).json()["id"]

    resp = client.patch(
        f"/photos/{photo_id}", headers=member["headers"], json={"visibility": "profile"}
    )
    assert resp.status_code == 403


def test_me_memories_returns_unlocked_only(
    client, make_user, make_activity, sfsu_campus_id, force_unlock
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    act = make_activity(owner["headers"])
    unlocked_id = _upload(client, owner["headers"], act["id"]).json()["id"]
    _locked_id = _upload(client, owner["headers"], act["id"]).json()["id"]
    force_unlock(unlocked_id)

    memories = client.get("/me/memories", headers=owner["headers"]).json()
    assert [m["id"] for m in memories] == [unlocked_id]
    assert memories[0]["url"] is not None
    assert memories[0]["activity_title"] == "Coffee"


def test_non_participant_and_other_campus_blocked(
    client, make_user, make_campus, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    outsider = make_user(sfsu_campus_id, "out@sfsu.edu")
    act = make_activity(owner["headers"])

    assert _upload(client, outsider["headers"], act["id"]).status_code == 403
    assert (
        client.get(f"/activities/{act['id']}/photos", headers=outsider["headers"]).status_code
        == 403
    )

    other_campus = make_campus("UC Berkeley", "berkeley.edu", -122.2585, 37.8719)
    bear = make_user(other_campus, "b@berkeley.edu")
    assert (
        client.get(f"/activities/{act['id']}/photos", headers=bear["headers"]).status_code == 404
    )


def test_moderation_blocks_share(
    client, make_user, make_activity, sfsu_campus_id, force_unlock, monkeypatch
):
    from app.moderation import ModerationResult

    async def _blocked(_key):
        return ModerationResult(allowed=False, reason="blocked")

    monkeypatch.setattr("app.routers.photos.moderate_image", _blocked)

    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    act = make_activity(owner["headers"])
    photo_id = _upload(client, owner["headers"], act["id"]).json()["id"]
    force_unlock(photo_id)

    resp = client.patch(
        f"/photos/{photo_id}", headers=owner["headers"], json={"visibility": "campus"}
    )
    assert resp.status_code == 422
    # Removed by moderation -> no longer listed.
    listed = client.get(f"/activities/{act['id']}/photos", headers=owner["headers"]).json()
    assert listed == []


def test_upload_rejects_svg_and_mismatched_content_type(
    client, make_user, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    act = make_activity(owner["headers"])

    svg = client.post(
        f"/activities/{act['id']}/photos",
        headers=owner["headers"],
        files={"file": ("shot.svg", b"<svg></svg>", "image/svg+xml")},
    )
    assert svg.status_code == 400

    mismatch = client.post(
        f"/activities/{act['id']}/photos",
        headers=owner["headers"],
        files={"file": ("shot.png", IMG, "image/png")},
    )
    assert mismatch.status_code == 400


def test_upload_accepts_png_magic_bytes(
    client, make_user, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    act = make_activity(owner["headers"])
    png = b"\x89PNG\r\n\x1a\nminimal"
    response = client.post(
        f"/activities/{act['id']}/photos",
        headers=owner["headers"],
        files={"file": ("shot.png", png, "image/png")},
    )
    assert response.status_code == 201, response.text


def test_upload_rejects_over_limit_while_reading(
    client, make_user, make_activity, sfsu_campus_id, monkeypatch
):
    from app.routers import photos

    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    act = make_activity(owner["headers"])
    monkeypatch.setattr(photos.settings, "max_photo_bytes", 8)

    response = _upload(client, owner["headers"], act["id"], content=IMG)
    assert response.status_code == 413
