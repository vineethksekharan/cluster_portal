import base64

import pytest


def _basic(username: str, password: str) -> dict:
    token = base64.b64encode(f"{username}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


ADMIN = _basic("admin", "admin")


# --------------------------------------------------------------------------
# Security response headers
# --------------------------------------------------------------------------
_EXPECTED_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


@pytest.mark.parametrize("path", ["/healthz", "/healthz/db"])
def test_security_headers_present_on_json_endpoints(client, path):
    resp = client.get(path)
    for header, value in _EXPECTED_HEADERS.items():
        assert resp.headers.get(header) == value, f"{header} missing or wrong on {path}"
    assert "Strict-Transport-Security" in resp.headers
    assert "Content-Security-Policy" in resp.headers


def test_security_headers_present_on_ui_page(client):
    resp = client.get("/", headers=ADMIN)
    assert resp.status_code == 200
    for header, value in _EXPECTED_HEADERS.items():
        assert resp.headers.get(header) == value
    csp = resp.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in csp
    assert "default-src 'self'" in csp


# --------------------------------------------------------------------------
# Identifier validation (regex on natural-key fields)
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "path, field, bad_value",
    [
        ("/api/v1/clusters",  "cluster_name", "<script>alert(1)</script>"),
        ("/api/v1/clusters",  "cluster_name", "name with \"quotes\""),
        ("/api/v1/clusters",  "cluster_name", "name; DROP TABLE clusters;--"),
        ("/api/v1/app-users", "username",     "<img src=x>"),
        ("/api/v1/app-users", "username",     "bad/name"),
        ("/api/v1/profiles",  "profile_name", "<b>bold</b>"),
    ],
)
def test_unsafe_identifier_is_rejected(client, path, field, bad_value):
    body = {field: bad_value}
    if path.endswith("/app-users"):
        body["password"] = "whatever"
    resp = client.post(path, headers=ADMIN, json=body)
    assert resp.status_code == 422, (
        f"Expected 422 for unsafe value '{bad_value}' on {path}, got {resp.status_code}"
    )


def test_safe_identifiers_are_accepted(client):
    # The regex allows letters, digits, space, underscore, dot, hyphen.
    resp = client.post(
        "/api/v1/clusters", headers=ADMIN, json={"cluster_name": "us-east_1.zone"}
    )
    assert resp.status_code == 201

    resp = client.post(
        "/api/v1/profiles", headers=ADMIN, json={"profile_name": "Senior Operator"}
    )
    assert resp.status_code == 201
