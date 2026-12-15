import uuid


def _friend(client, user, target):
    return client.put(f"/me/friends/{target['user_id']}", headers=user["headers"])


def _feed_ids(client, user):
    return {item["id"] for item in client.get("/activities", headers=user["headers"]).json()}


def test_one_way_friend_cannot_see_friends_activity(
    client, make_user, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    viewer = make_user(sfsu_campus_id, "viewer@sfsu.edu")
    activity = make_activity(owner["headers"], visibility="friends")

    assert _friend(client, owner, viewer).status_code == 200
    assert activity["id"] not in _feed_ids(client, viewer)
    assert (
        client.get(f"/activities/{activity['id']}", headers=viewer["headers"]).status_code
        == 404
    )
    assert (
        client.post(
            f"/activities/{activity['id']}/requests", headers=viewer["headers"]
        ).status_code
        == 404
    )


def test_mutual_friend_and_creator_can_see_friends_activity(
    client, make_user, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu", display_name="Owner")
    friend = make_user(sfsu_campus_id, "friend@sfsu.edu", display_name="Friend")
    activity = make_activity(owner["headers"], visibility="friends")

    assert _friend(client, owner, friend).status_code == 200
    assert _friend(client, friend, owner).status_code == 200
    assert activity["id"] in _feed_ids(client, owner)
    assert activity["id"] in _feed_ids(client, friend)
    assert client.get(f"/activities/{activity['id']}", headers=friend["headers"]).status_code == 200
    assert (
        client.post(
            f"/activities/{activity['id']}/requests", headers=friend["headers"]
        ).status_code
        == 201
    )

    listed = client.get("/me/friends", headers=owner["headers"])
    assert listed.status_code == 200
    assert listed.json() == [
        {"id": str(friend["user_id"]), "display_name": "Friend", "photo_url": None}
    ]


def test_campus_activity_visibility_is_unchanged(
    client, make_user, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    viewer = make_user(sfsu_campus_id, "viewer@sfsu.edu")
    activity = make_activity(owner["headers"], visibility="campus")

    assert activity["id"] in _feed_ids(client, viewer)
    assert client.get(f"/activities/{activity['id']}", headers=viewer["headers"]).status_code == 200


def test_unfriending_revokes_access(
    client, make_user, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    friend = make_user(sfsu_campus_id, "friend@sfsu.edu")
    _friend(client, owner, friend)
    _friend(client, friend, owner)
    activity = make_activity(owner["headers"], visibility="friends")
    assert activity["id"] in _feed_ids(client, friend)

    response = client.delete(
        f"/me/friends/{owner['user_id']}", headers=friend["headers"]
    )
    assert response.status_code == 204
    assert activity["id"] not in _feed_ids(client, friend)
    assert client.get(f"/activities/{activity['id']}", headers=friend["headers"]).status_code == 404
    assert client.get("/me/friends", headers=owner["headers"]).json() == []


def test_blocked_users_cannot_be_friended(
    client, make_user, sfsu_campus_id
):
    a = make_user(sfsu_campus_id, "a@sfsu.edu")
    b = make_user(sfsu_campus_id, "b@sfsu.edu")
    assert (
        client.post(
            "/blocks", headers=a["headers"], json={"blocked_id": str(b["user_id"])}
        ).status_code
        == 201
    )

    assert _friend(client, a, b).status_code == 403
    assert _friend(client, b, a).status_code == 403


def test_friend_input_validation(
    client, make_user, make_campus, sfsu_campus_id
):
    user = make_user(sfsu_campus_id, "a@sfsu.edu")
    assert _friend(client, user, user).status_code == 400
    assert (
        client.put(
            f"/me/friends/{uuid.UUID(int=0)}", headers=user["headers"]
        ).status_code
        == 404
    )

    other_campus = make_campus("UC Berkeley", "berkeley.edu", -122.2585, 37.8719)
    outsider = make_user(other_campus, "b@berkeley.edu")
    assert _friend(client, user, outsider).status_code == 404


def test_adding_same_friend_edge_is_idempotent(
    client, make_user, sfsu_campus_id
):
    a = make_user(sfsu_campus_id, "a@sfsu.edu")
    b = make_user(sfsu_campus_id, "b@sfsu.edu")
    assert _friend(client, a, b).status_code == 200
    assert _friend(client, a, b).status_code == 200


def test_block_hides_friends_activity_from_mutual_friend(
    client, make_user, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    friend = make_user(sfsu_campus_id, "friend@sfsu.edu")
    activity = make_activity(owner["headers"], visibility="friends")
    assert _friend(client, owner, friend).status_code == 200
    assert _friend(client, friend, owner).status_code == 200
    assert client.get(f"/activities/{activity['id']}", headers=friend["headers"]).status_code == 200

    assert (
        client.post(
            "/blocks", headers=owner["headers"], json={"blocked_id": str(friend["user_id"])}
        ).status_code
        == 201
    )
    assert client.get(f"/activities/{activity['id']}", headers=friend["headers"]).status_code == 404
    assert activity["id"] not in _feed_ids(client, friend)


def test_unfriended_approved_participant_keeps_access(
    client, make_user, make_activity, sfsu_campus_id
):
    owner = make_user(sfsu_campus_id, "owner@sfsu.edu")
    friend = make_user(sfsu_campus_id, "friend@sfsu.edu")
    _friend(client, owner, friend)
    _friend(client, friend, owner)
    activity = make_activity(owner["headers"], visibility="friends")
    aid = activity["id"]
    assert client.post(f"/activities/{aid}/requests", headers=friend["headers"]).status_code == 201
    assert (
        client.post(
            f"/activities/{aid}/requests/{friend['user_id']}/approve", headers=owner["headers"]
        ).status_code
        == 200
    )

    unfriend = client.delete(f"/me/friends/{friend['user_id']}", headers=owner["headers"])
    assert unfriend.status_code == 204
    # Not discoverable any more, but the approved participant can still use it.
    assert aid not in _feed_ids(client, friend)
    assert client.get(f"/activities/{aid}", headers=friend["headers"]).status_code == 200
    assert (
        client.post(
            f"/activities/{aid}/messages", headers=friend["headers"], json={"body": "still here"}
        ).status_code
        == 201
    )
    assert client.post(f"/activities/{aid}/leave", headers=friend["headers"]).status_code == 200
    assert client.get(f"/activities/{aid}", headers=friend["headers"]).status_code == 404
