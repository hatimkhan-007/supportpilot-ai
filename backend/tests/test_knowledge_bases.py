from tests.conftest import auth_headers

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def make_business(client, user="alice", name="Acme"):
    return client.post("/api/v1/businesses/", json={"name": name}, headers=auth_headers(user)).json()["id"]


def kb_url(business_id, suffix=""):
    return f"/api/v1/businesses/{business_id}/knowledge-bases/{suffix}"


def make_kb(client, business_id, user="alice", title="FAQ"):
    return client.post(kb_url(business_id), json={"title": title}, headers=auth_headers(user)).json()["id"]


def test_create_and_get_knowledge_base(client):
    business = make_business(client)
    response = client.post(
        kb_url(business), json={"title": "  Shipping FAQ ", "description": "Delivery info"},
        headers=auth_headers(),
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Shipping FAQ"
    assert body["business_id"] == business
    assert body["document_count"] == 0
    fetched = client.get(kb_url(business, body["id"]), headers=auth_headers())
    assert fetched.status_code == 200 and fetched.json()["id"] == body["id"]


def test_create_knowledge_base_validation(client):
    business = make_business(client)
    assert client.post(kb_url(business), json={"title": "x"}, headers=auth_headers()).status_code == 422
    assert client.post(kb_url(business), json={}, headers=auth_headers()).status_code == 422


def test_list_is_scoped_to_the_business(client):
    first, second = make_business(client, name="One"), make_business(client, name="Two")
    make_kb(client, first, title="KB one")
    make_kb(client, second, title="KB two")
    titles = [k["title"] for k in client.get(kb_url(first), headers=auth_headers()).json()]
    assert titles == ["KB one"]


def test_update_knowledge_base(client):
    business = make_business(client)
    kb = make_kb(client, business)
    response = client.patch(kb_url(business, kb), json={"title": "Renamed"}, headers=auth_headers())
    assert response.status_code == 200 and response.json()["title"] == "Renamed"
    assert client.patch(kb_url(business, kb), json={"title": None}, headers=auth_headers()).status_code == 422


def test_delete_knowledge_base(client):
    business = make_business(client)
    kb = make_kb(client, business)
    assert client.delete(kb_url(business, kb), headers=auth_headers()).status_code == 204
    assert client.get(kb_url(business, kb), headers=auth_headers()).status_code == 404


def test_other_user_cannot_access_knowledge_bases(client):
    business = make_business(client, "alice")
    kb = make_kb(client, business, "alice")
    bob = auth_headers("bob")
    assert client.get(kb_url(business), headers=bob).status_code == 404
    assert client.post(kb_url(business), json={"title": "Sneaky"}, headers=bob).status_code == 404
    assert client.get(kb_url(business, kb), headers=bob).status_code == 404
    assert client.delete(kb_url(business, kb), headers=bob).status_code == 404


def test_knowledge_base_not_reachable_through_a_different_business(client):
    """Same owner, wrong business in the URL: must not leak across businesses."""
    first, second = make_business(client, name="One"), make_business(client, name="Two")
    kb = make_kb(client, first)
    assert client.get(kb_url(second, kb), headers=auth_headers()).status_code == 404


def test_requires_authentication(client):
    assert client.get("/api/v1/businesses/1/knowledge-bases/").status_code in (401, 403)
