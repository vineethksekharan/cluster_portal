"""Pytest configuration.

The test-suite runs entirely against an isolated SQLite database so it
needs no PostgreSQL server. We point the app at SQLite by setting the
DATABASE_URL environment variable *before* any application module is
imported (this is the variable config.Settings actually reads).
"""
import os
import pathlib
import sys
import tempfile

import pytest

# --- isolate the database -------------------------------------------------
_TEST_DB = pathlib.Path(tempfile.gettempdir()) / "cluster_portal_test.db"
if _TEST_DB.exists():
    _TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"

# --- make the project root importable -------------------------------------
_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))


@pytest.fixture(scope="session")
def client():
    """A FastAPI TestClient.

    Using it as a context manager runs the app's lifespan handler, which
    creates the schema (ORM) and seeds the four default clusters.
    """
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


def teardown_module():  # pragma: no cover - best-effort cleanup
    if _TEST_DB.exists():
        _TEST_DB.unlink()
