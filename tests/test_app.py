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


def test_api_me_reports_profiles(client):
    assert client.get("/api/me", headers=ADMIN).json() == {
        "username": "admin",
        "profiles": ["Admin"],
        "is_admin": True,
    }
    assert client.get("/api/me", headers=READONLY).json() == {
        "username": "readonly",
        "profiles": ["ReadOnly"],
        "is_admin": False,
    }


def test_admin_authorization_comes_from_db_profile_not_username(client):
    from app.database import SessionLocal
    from app.models import AppUser, Profile, UserProfile

    with SessionLocal() as session:
        admin_id = session.query(AppUser.user_id).filter_by(username="admin").scalar()
        admin_profile_id = (
            session.query(Profile.profile_id).filter_by(profile_name="Admin").scalar()
        )
        mapping = (
            session.query(UserProfile)
            .filter_by(user_id=admin_id, profile_id=admin_profile_id)
            .one()
        )
        session.delete(mapping)
        session.commit()

    try:
        resp = client.put(
            "/api/clusters/1", headers=ADMIN, json={"server_count": 1}
        )
        assert resp.status_code == 403
    finally:
        with SessionLocal() as session:
            session.add(
                UserProfile(user_id=admin_id, profile_id=admin_profile_id)
            )
            session.commit()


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


def test_alphanumeric_count_is_rejected(client):
    # The reviewer asked specifically: what if someone puts letters in the
    # count field? Pydantic refuses to coerce a string to int, so the
    # request is rejected at the type-validation layer before our handler
    # ever runs.
    cluster = _cluster_by_name(client, "Michigan")
    resp = client.put(
        f"/api/clusters/{cluster['id']}",
        headers=ADMIN,
        json={"server_count": "abc"},
    )
    assert resp.status_code == 422


def test_count_at_maximum_is_accepted(client):
    from app.constants import MAX_NODE_COUNT

    cluster = _cluster_by_name(client, "Rhino")
    resp = client.put(
        f"/api/clusters/{cluster['id']}",
        headers=ADMIN,
        json={"server_count": MAX_NODE_COUNT},
    )
    assert resp.status_code == 200
    assert resp.json()["server_count"] == MAX_NODE_COUNT


def test_count_over_maximum_is_rejected(client):
    from app.constants import MAX_NODE_COUNT

    cluster = _cluster_by_name(client, "Rhino")
    resp = client.put(
        f"/api/clusters/{cluster['id']}",
        headers=ADMIN,
        json={"server_count": MAX_NODE_COUNT + 1},
    )
    assert resp.status_code == 422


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


# --------------------------------------------------------------------------
# DB-down handling
# --------------------------------------------------------------------------
def _operational_error():
    from sqlalchemy.exc import OperationalError
    return OperationalError("SELECT 1", None, Exception("simulated db down"))


def test_healthz_does_not_touch_db_so_stays_up(client, monkeypatch):
    # /healthz is liveness — must stay 200 even when the DB is gone, so
    # the orchestrator doesn't kill the process during a DB outage.
    monkeypatch.setattr("app.main.ping_db", lambda: False)
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_healthz_db_returns_503_when_db_unavailable(client, monkeypatch):
    monkeypatch.setattr("app.main.ping_db", lambda: False)
    resp = client.get("/healthz/db")
    assert resp.status_code == 503
    assert resp.json() == {"status": "db_unavailable"}


def test_healthz_db_returns_200_when_db_ok(client):
    resp = client.get("/healthz/db")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_api_returns_503_when_db_unavailable(client, monkeypatch):
    def _boom():
        raise _operational_error()
    monkeypatch.setattr("app.main.list_clusters", _boom)
    resp = client.get("/api/clusters", headers=ADMIN)
    assert resp.status_code == 503
    assert "unreachable" in resp.json()["detail"].lower()


def test_ui_renders_friendly_page_when_db_unavailable(client, monkeypatch):
    def _boom():
        raise _operational_error()
    monkeypatch.setattr("app.main.list_clusters", _boom)
    resp = client.get("/", headers=ADMIN)
    assert resp.status_code == 503
    assert "Database is currently unreachable" in resp.text


# --------------------------------------------------------------------------
# Schema: profile / user / cluster_node tables
# --------------------------------------------------------------------------
def test_profiles_are_seeded(client):
    from app.database import SessionLocal
    from app.models import Profile

    with SessionLocal() as session:
        names = {p.profile_name for p in session.query(Profile).all()}
    assert names == {"Admin", "ReadOnly"}


def test_users_are_seeded_with_bcrypt_hashes(client):
    import bcrypt

    from app.database import SessionLocal
    from app.models import AppUser

    with SessionLocal() as session:
        users = {u.username: u.password_hash for u in session.query(AppUser).all()}

    assert set(users) == {"admin", "readonly"}
    # Stored value is a bcrypt hash, never the plaintext password.
    assert users["admin"] != "admin"
    assert users["admin"].startswith("$2")
    assert bcrypt.checkpw(b"admin", users["admin"].encode())
    assert bcrypt.checkpw(b"readonly", users["readonly"].encode())


def test_admin_user_is_mapped_to_admin_profile(client):
    from app.database import SessionLocal
    from app.models import AppUser

    with SessionLocal() as session:
        admin = session.query(AppUser).filter_by(username="admin").one()
        profiles = {p.profile_name for p in admin.profiles}
    assert profiles == {"Admin"}


def test_update_records_last_updated_user(client):
    from app.database import SessionLocal
    from app.models import AppUser, ClusterNode

    cluster = _cluster_by_name(client, "Tahoe")
    resp = client.put(
        f"/api/clusters/{cluster['id']}",
        headers=ADMIN,
        json={"server_count": 42},
    )
    assert resp.status_code == 200

    with SessionLocal() as session:
        node = session.get(ClusterNode, cluster["id"])
        admin_id = session.query(AppUser.user_id).filter_by(username="admin").scalar()
    assert node.last_updated_user_id == admin_id


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
