"""End-to-end tests for the /api/v1 CRUD surface.

One happy-path test per resource plus the most important edge cases
(auth, duplicates, missing rows). The shared TestClient fixture from
conftest.py initialises the schema and seeds the same data the portal
uses, so these tests run against a realistic baseline.
"""
import base64

import pytest


def _basic(username: str, password: str) -> dict:
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


ADMIN = _basic("admin", "admin")
READONLY = _basic("readonly", "readonly")


def _cluster_by_name(client, name):
    clusters = client.get("/api/clusters", headers=ADMIN).json()
    return next(c for c in clusters if c["name"] == name)


# --------------------------------------------------------------------------
# Auth: every v1 endpoint must reject non-admins
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "method, path",
    [
        ("GET",    "/api/v1/clusters"),
        ("POST",   "/api/v1/clusters"),
        ("GET",    "/api/v1/cluster-nodes"),
        ("GET",    "/api/v1/app-users"),
        ("POST",   "/api/v1/app-users"),
        ("GET",    "/api/v1/profiles"),
        ("POST",   "/api/v1/profiles"),
        ("GET",    "/api/v1/user-profiles"),
        ("POST",   "/api/v1/user-profiles"),
    ],
)
def test_v1_endpoints_reject_readonly(client, method, path):
    resp = client.request(method, path, headers=READONLY, json={})
    assert resp.status_code == 403, f"{method} {path} should require admin"


# --------------------------------------------------------------------------
# Cluster CRUD
# --------------------------------------------------------------------------
def test_cluster_create_get_delete_round_trip(client):
    resp = client.post(
        "/api/v1/clusters", headers=ADMIN, json={"cluster_name": "Sequoia"}
    )
    assert resp.status_code == 201
    cluster_id = resp.json()["cluster_id"]

    got = client.get(f"/api/v1/clusters/{cluster_id}", headers=ADMIN).json()
    assert got["cluster_name"] == "Sequoia"

    listed = client.get("/api/v1/clusters", headers=ADMIN).json()
    assert "Sequoia" in {c["cluster_name"] for c in listed}

    resp = client.delete(f"/api/v1/clusters/{cluster_id}", headers=ADMIN)
    assert resp.status_code == 204

    assert client.get(f"/api/v1/clusters/{cluster_id}", headers=ADMIN).status_code == 404


def test_cluster_create_duplicate_name_409(client):
    resp = client.post(
        "/api/v1/clusters", headers=ADMIN, json={"cluster_name": "Amazon"}
    )
    assert resp.status_code == 409


# --------------------------------------------------------------------------
# ClusterNode (read only via v1)
# --------------------------------------------------------------------------
def test_cluster_nodes_list_contains_seeded_rows(client):
    rows = client.get("/api/v1/cluster-nodes", headers=ADMIN).json()
    # 4 seeded clusters each have a node row
    assert len(rows) >= 4
    assert all("node_count" in r for r in rows)


def test_edit_writes_a_history_row(client):
    cluster = _cluster_by_name(client, "Michigan")
    before = client.get(
        f"/api/v1/cluster-nodes/{cluster['id']}/history", headers=ADMIN
    ).json()

    resp = client.put(
        f"/api/clusters/{cluster['id']}", headers=ADMIN, json={"server_count": 777}
    )
    assert resp.status_code == 200

    after = client.get(
        f"/api/v1/cluster-nodes/{cluster['id']}/history", headers=ADMIN
    ).json()
    assert len(after) == len(before) + 1

    latest = after[0]  # endpoint orders most-recent-first
    assert latest["new_count"] == 777
    assert latest["previous_count"] == cluster["server_count"]
    assert latest["cluster_id"] == cluster["id"]
    assert latest["edited_by_user_id"] is not None


def test_first_edit_on_a_new_cluster_records_null_previous_count(client):
    created = client.post(
        "/api/v1/clusters", headers=ADMIN, json={"cluster_name": "FirstEdit"}
    ).json()

    resp = client.put(
        f"/api/clusters/{created['cluster_id']}", headers=ADMIN, json={"server_count": 5}
    )
    assert resp.status_code == 200

    history = client.get(
        f"/api/v1/cluster-nodes/{created['cluster_id']}/history", headers=ADMIN
    ).json()
    assert len(history) == 1
    assert history[0]["previous_count"] is None
    assert history[0]["new_count"] == 5


# --------------------------------------------------------------------------
# AppUser CRUD
# --------------------------------------------------------------------------
def test_app_user_create_password_is_hashed_not_returned(client):
    resp = client.post(
        "/api/v1/app-users",
        headers=ADMIN,
        json={"username": "alice", "password": "s3cret"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["username"] == "alice"
    assert "password" not in body and "password_hash" not in body

    # Confirm the hash actually persisted and is not the plaintext.
    from app.database import SessionLocal
    from app.models import AppUser
    with SessionLocal() as session:
        user = session.query(AppUser).filter_by(username="alice").one()
        assert user.password_hash != "s3cret"
        assert user.password_hash.startswith("$2")


def test_app_user_update_password_rotates_hash(client):
    created = client.post(
        "/api/v1/app-users",
        headers=ADMIN,
        json={"username": "bob", "password": "old"},
    ).json()

    from app.database import SessionLocal
    from app.models import AppUser
    with SessionLocal() as session:
        old_hash = session.query(AppUser.password_hash).filter_by(username="bob").scalar()

    resp = client.put(
        f"/api/v1/app-users/{created['user_id']}",
        headers=ADMIN,
        json={"password": "new"},
    )
    assert resp.status_code == 200

    with SessionLocal() as session:
        new_hash = session.query(AppUser.password_hash).filter_by(username="bob").scalar()
    assert new_hash != old_hash


def test_app_user_create_duplicate_username_409(client):
    resp = client.post(
        "/api/v1/app-users",
        headers=ADMIN,
        json={"username": "admin", "password": "whatever"},
    )
    assert resp.status_code == 409


# --------------------------------------------------------------------------
# Profile CRUD
# --------------------------------------------------------------------------
def test_profile_create_and_delete(client):
    resp = client.post(
        "/api/v1/profiles", headers=ADMIN, json={"profile_name": "Auditor"}
    )
    assert resp.status_code == 201
    pid = resp.json()["profile_id"]

    assert client.delete(f"/api/v1/profiles/{pid}", headers=ADMIN).status_code == 204
    assert client.get(f"/api/v1/profiles/{pid}", headers=ADMIN).status_code == 404


def test_profile_create_duplicate_409(client):
    resp = client.post(
        "/api/v1/profiles", headers=ADMIN, json={"profile_name": "Admin"}
    )
    assert resp.status_code == 409


# --------------------------------------------------------------------------
# UserProfile mapping
# --------------------------------------------------------------------------
def test_user_profile_link_and_unlink(client):
    # Create a fresh user and a fresh profile to avoid touching seeded rows
    user = client.post(
        "/api/v1/app-users",
        headers=ADMIN,
        json={"username": "charlie", "password": "pw"},
    ).json()
    profile = client.post(
        "/api/v1/profiles", headers=ADMIN, json={"profile_name": "Reviewer"}
    ).json()

    link = client.post(
        "/api/v1/user-profiles",
        headers=ADMIN,
        json={"user_id": user["user_id"], "profile_id": profile["profile_id"]},
    )
    assert link.status_code == 201

    listed = client.get(
        f"/api/v1/user-profiles?user_id={user['user_id']}", headers=ADMIN
    ).json()
    assert any(m["profile_id"] == profile["profile_id"] for m in listed)

    resp = client.delete(
        f"/api/v1/user-profiles?user_id={user['user_id']}&profile_id={profile['profile_id']}",
        headers=ADMIN,
    )
    assert resp.status_code == 204


def test_user_profile_link_unknown_user_404(client):
    resp = client.post(
        "/api/v1/user-profiles",
        headers=ADMIN,
        json={"user_id": 999999, "profile_id": 1},
    )
    assert resp.status_code == 404


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
