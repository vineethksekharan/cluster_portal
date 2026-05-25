import importlib
import os
from pathlib import Path

import pytest

from app import crypto


# --------------------------------------------------------------------------
# Crypto module
# --------------------------------------------------------------------------
def test_encrypt_round_trips():
    token = crypto.encrypt("hello world")
    assert token.startswith("ENC(") and token.endswith(")")
    assert crypto.decrypt(token) == "hello world"


def test_decrypt_passes_plaintext_through():
    assert crypto.decrypt("plain") == "plain"
    assert crypto.decrypt("") == ""


def test_is_encrypted_marker():
    assert crypto.is_encrypted("ENC(abc)") is True
    assert crypto.is_encrypted("plain") is False
    assert crypto.is_encrypted("ENC(missing-suffix") is False


def test_decrypt_invalid_token_raises():
    with pytest.raises(RuntimeError, match="Could not decrypt"):
        crypto.decrypt("ENC(not-a-real-fernet-token)")


def test_decrypt_with_wrong_key_raises(monkeypatch):
    token = crypto.encrypt("secret")
    monkeypatch.setenv(
        "CLUSTER_PORTAL_SECRET_KEY",
        "CSdJs7Z9-Qyuw-GxT1KOPgaWq6V1FgOnIwuyUJ5Rf-U=",  # different valid Fernet key
    )
    with pytest.raises(RuntimeError, match="Could not decrypt"):
        crypto.decrypt(token)


def test_invalid_key_env_raises(monkeypatch):
    monkeypatch.setenv("CLUSTER_PORTAL_SECRET_KEY", "not-a-fernet-key")
    with pytest.raises(RuntimeError, match="not a valid Fernet key"):
        crypto.encrypt("anything")


# --------------------------------------------------------------------------
# Properties loader / profile layering
# --------------------------------------------------------------------------
def test_load_properties_decrypts_enc_values(tmp_path):
    from app.config import load_properties

    props_file = tmp_path / "demo.properties"
    enc = crypto.encrypt("topsecret")
    props_file.write_text(
        "\n".join([
            "# a comment",
            "",
            "plain.key=plainvalue",
            f"secret.key={enc}",
        ]),
        encoding="utf-8",
    )

    loaded = load_properties(str(props_file))
    assert loaded == {"plain.key": "plainvalue", "secret.key": "topsecret"}


def test_load_properties_missing_file_is_empty(tmp_path):
    from app.config import load_properties

    assert load_properties(str(tmp_path / "no_such_file.properties")) == {}


def test_prod_profile_layers_on_top(tmp_path, monkeypatch):
    base = tmp_path / "application.properties"
    base.write_text(
        "db.url=jdbc:postgresql://dev-host/devdb\n"
        "auth.admin.username=admin\n"
        f"auth.admin.password={crypto.encrypt('admin')}\n",
        encoding="utf-8",
    )
    prod = tmp_path / "application-prod.properties"
    prod.write_text(
        "db.url=jdbc:postgresql://prod-host/proddb\n"
        f"db.password={crypto.encrypt('prodsecret')}\n",
        encoding="utf-8",
    )

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("APP_PROFILE", "prod")

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    monkeypatch.delenv("READONLY_PASSWORD", raising=False)
    from app import config as config_mod
    importlib.reload(config_mod)

    s = config_mod.Settings()
    assert s.profile == "prod"
    assert "prod-host/proddb" in s.database_url
    assert s.users["admin"]["password"] == "admin"


def test_default_profile_is_dev_when_unset(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("APP_PROFILE", raising=False)
    from app import config as config_mod
    importlib.reload(config_mod)

    assert config_mod.Settings().profile == "dev"


def teardown_module():
    project_root = Path(__file__).resolve().parents[1]
    os.chdir(project_root)
    from app import config as config_mod
    importlib.reload(config_mod)
