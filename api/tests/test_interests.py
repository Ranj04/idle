def test_interests_requires_auth(client):
    assert client.get("/interests").status_code in (401, 403)


def test_interests_lists_seeded_catalog(client, make_user, sfsu_campus_id, seeded_interest_ids):
    user = make_user(sfsu_campus_id, "a@sfsu.edu")
    resp = client.get("/interests", headers=user["headers"])
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == len(seeded_interest_ids)
    assert all("id" in i and "label" in i for i in body)
