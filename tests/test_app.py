"""Automated tests for the Cluster Node Portal.

Covers: authentication, role-based authorization, seed data, the
cluster CRUD API and input validation. Runs on SQLite (see conftest.py).
"""
import base64

import pytest

EXPECTED_DEFAULTS = {
    "Amazon": 850,
    "Michigan": 904,
    "Rhino": 1208,
    "Tahoe": 150,
}


def _basic(username: str, password: str) -> dict:
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


ADMIN = _basic("admin", "admin")
READONLY = _basic("readonly", "readonly")


def _cluster_by_name(client, name, headers=ADMIN):
    clusters = client.get("/api/clusters", headers=headers).json()
    return next(c for c in clusters if c["name"] == name)


# --------------------------------------------------------------------------
# Health / auth
# --------------------------------------------------------------------------
def test_healthz_needs_no_auth(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_portal_requires_authentication(client):
    resp = client.get("/")
    assert resp.status_code == 401
    assert resp.headers.get("WWW-Authenticate") == "Basic"


def test_wrong_password_is_rejected(client):
    resp = client.get("/api/clusters", headers=_basic("admin", "wrong"))
    assert resp.status_code == 401


def test_unknown_user_is_rejected(client):
    resp = client.get("/api/clusters", headers=_basic("ghost", "ghost"))
    assert resp.status_code == 401


def test_api_me_reports_roles(client):
    assert client.get("/api/me", headers=ADMIN).json() == {
        "username": "admin",
        "role": "admin",
    }
    assert client.get("/api/me", headers=READONLY).json() == {
        "username": "readonly",
        "role": "readonly",
    }


# --------------------------------------------------------------------------
# Seed data
# --------------------------------------------------------------------------
def test_four_clusters_are_seeded(client):
    clusters = client.get("/api/clusters", headers=READONLY).json()
    assert len(clusters) == 4
    assert {c["name"] for c in clusters} == set(EXPECTED_DEFAULTS)


def test_default_server_counts(client):
    clusters = client.get("/api/clusters", headers=ADMIN).json()
    counts = {c["name"]: c["server_count"] for c in clusters}
    assert counts == EXPECTED_DEFAULTS


# --------------------------------------------------------------------------
# Authorization on the read side
# --------------------------------------------------------------------------
def test_readonly_user_can_view_clusters(client):
    resp = client.get("/api/clusters", headers=READONLY)
    assert resp.status_code == 200


def test_admin_sees_edit_controls_in_portal(client):
    # The pencil <button> is rendered with class="edit-btn ..." for admins.
    html = client.get("/", headers=ADMIN).text
    assert 'class="edit-btn' in html


def test_readonly_user_has_no_edit_controls(client):
    # No edit/save buttons are rendered in the markup for read-only users.
    html = client.get("/", headers=READONLY).text
    assert 'class="edit-btn' not in html
    assert 'class="save-btn' not in html


# --------------------------------------------------------------------------
# Update endpoint (admin only)
# --------------------------------------------------------------------------
def test_readonly_user_cannot_update(client):
    cluster = _cluster_by_name(client, "Rhino")
    resp = client.put(
        f"/api/clusters/{cluster['id']}",
        headers=READONLY,
        json={"server_count": 1},
    )
    assert resp.status_code == 403


def test_update_requires_authentication(client):
    cluster = _cluster_by_name(client, "Rhino")
    resp = client.put(
        f"/api/clusters/{cluster['id']}", json={"server_count": 1}
    )
    assert resp.status_code == 401


def test_negative_count_is_rejected(client):
    cluster = _cluster_by_name(client, "Michigan")
    resp = client.put(
        f"/api/clusters/{cluster['id']}",
        headers=ADMIN,
        json={"server_count": -5},
    )
    assert resp.status_code == 422  # Pydantic validation failure


def test_update_missing_cluster_returns_404(client):
    resp = client.put(
        "/api/clusters/999999", headers=ADMIN, json={"server_count": 10}
    )
    assert resp.status_code == 404


def test_admin_can_update_and_change_persists(client):
    cluster = _cluster_by_name(client, "Amazon")
    new_value = 1234

    resp = client.put(
        f"/api/clusters/{cluster['id']}",
        headers=ADMIN,
        json={"server_count": new_value},
    )
    assert resp.status_code == 200
    assert resp.json()["server_count"] == new_value

    # value is reflected on a fresh read
    refreshed = _cluster_by_name(client, "Amazon")
    assert refreshed["server_count"] == new_value


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
