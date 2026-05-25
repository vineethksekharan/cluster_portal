import os
from pathlib import Path

from .constants import PROFILE_ADMIN, PROFILE_READONLY
from .crypto import decrypt

DEFAULT_PROFILE = "dev"
PROFILE_ENV_VAR = "APP_PROFILE"

BASE_PROPERTIES = "application.properties"
PROFILE_PROPERTIES_TEMPLATE = "application-{profile}.properties"


def load_properties(path: str) -> dict[str, str]:
    props: dict[str, str] = {}

    file_path = Path(path)
    if not file_path.exists():
        return props

    for line in file_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if not line or line.startswith("#"):
            continue

        if "=" in line:
            key, value = line.split("=", 1)
            props[key.strip()] = decrypt(value.strip())

    return props


def load_layered_properties() -> dict[str, str]:
    merged = load_properties(BASE_PROPERTIES)

    profile = os.getenv(PROFILE_ENV_VAR, DEFAULT_PROFILE).strip().lower()
    if profile and profile != "dev":
        overlay = load_properties(
            PROFILE_PROPERTIES_TEMPLATE.format(profile=profile)
        )
        merged.update(overlay)

    return merged


class Settings:
    def __init__(self) -> None:
        props = load_layered_properties()

        self.profile = os.getenv(PROFILE_ENV_VAR, DEFAULT_PROFILE).strip().lower()
        self.database_url = self._build_database_url(props)

        admin_user = props.get("auth.admin.username", "admin")
        readonly_user = props.get("auth.readonly.username", "readonly")

        self.users = {
            admin_user: {
                "password": os.getenv(
                    "ADMIN_PASSWORD",
                    props.get("auth.admin.password", "admin"),
                ),
                "profile": PROFILE_ADMIN,
            },
            readonly_user: {
                "password": os.getenv(
                    "READONLY_PASSWORD",
                    props.get("auth.readonly.password", "readonly"),
                ),
                "profile": PROFILE_READONLY,
            },
        }

    @staticmethod
    def _build_database_url(props: dict[str, str]) -> str:
        raw = os.getenv(
            "DATABASE_URL",
            props.get("db.url", "sqlite:///./clusters.db"),
        ).strip()

        if raw.startswith("sqlite"):
            return raw

        url = raw[5:] if raw.startswith("jdbc:") else raw

        for scheme in ("postgresql://", "postgres://"):
            if url.startswith(scheme):
                host_part = url[len(scheme):]
                break
        else:
            return url

        if "@" in host_part:
            return f"postgresql+psycopg://{host_part}"

        user = os.getenv("DB_USER", props.get("db.user", ""))
        password = os.getenv("DB_PASSWORD", props.get("db.password", ""))
        return f"postgresql+psycopg://{user}:{password}@{host_part}"


settings = Settings()
