from tests.conftest import auth_headers

URL = "/api/v1/businesses/"


def _create(client, name="Acme Support", user="alice", **extra):
    return client.post(URL, json={"name": name, **extra}, headers=auth_headers(user))


def test_create_business(client):
    response = _create(client, description="We sell anvils")
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Acme Support"
    assert body["slug"].startswith("acme-support-")
    assert body["description"] == "We sell anvils"
    assert body["is_active"] is True


def test_create_business_validation(client):
    assert _create(client, name="x").status_code == 422
    assert _create(client, name="   ").status_code == 422


def test_slugs_are_unique_for_identical_names(client):
    slugs = {_create(client).json()["slug"] for _ in range(5)}
    assert len(slugs) == 5


def test_list_returns_only_own_businesses(client):
    _create(client, "Alice One")
    _create(client, "Alice Two")
    _create(client, "Bob Shop", user="bob")
    names = {b["name"] for b in client.get(URL, headers=auth_headers("alice")).json()}
    assert names == {"Alice One", "Alice Two"}


def test_get_business(client):
    business = _create(client).json()
    response = client.get(f"{URL}{business['id']}", headers=auth_headers("alice"))
    assert response.status_code == 200
    assert response.json()["id"] == business["id"]


def test_get_missing_business_is_404(client):
    assert client.get(f"{URL}9999", headers=auth_headers()).status_code == 404


def test_update_business_changes_only_given_fields_and_keeps_slug(client):
    business = _create(client, description="old").json()
    response = client.patch(
        f"{URL}{business['id']}", json={"name": "Renamed"}, headers=auth_headers()
    )
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Renamed"
    assert body["description"] == "old"
    assert body["slug"] == business["slug"]


def test_update_rejects_explicit_null_name(client):
    business = _create(client).json()
    response = client.patch(
        f"{URL}{business['id']}", json={"name": None}, headers=auth_headers()
    )
    assert response.status_code == 422


def test_can_clear_description_and_deactivate(client):
    business = _create(client, description="something").json()
    body = client.patch(
        f"{URL}{business['id']}",
        json={"description": None, "is_active": False},
        headers=auth_headers(),
    ).json()
    assert body["description"] is None
    assert body["is_active"] is False


def test_delete_business(client):
    business = _create(client).json()
    assert client.delete(f"{URL}{business['id']}", headers=auth_headers()).status_code == 204
    assert client.get(f"{URL}{business['id']}", headers=auth_headers()).status_code == 404


def test_other_user_cannot_read_update_or_delete(client):
    business = _create(client, user="alice").json()
    url = f"{URL}{business['id']}"
    bob = auth_headers("bob")
    assert client.get(url, headers=bob).status_code == 404
    assert client.patch(url, json={"name": "Hacked"}, headers=bob).status_code == 404
    assert client.delete(url, headers=bob).status_code == 404
    # Still intact for the owner
    still = client.get(url, headers=auth_headers("alice"))
    assert still.status_code == 200 and still.json()["name"] == "Acme Support"
