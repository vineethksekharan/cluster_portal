import os
import sys

from cryptography.fernet import Fernet, InvalidToken

DEFAULT_KEY = "iUm8tsM2GmueVhU7dP5dMQwmuUksbJ9CfyvZiXiG-OA="

_ENC_PREFIX = "ENC("
_ENC_SUFFIX = ")"


def _fernet() -> Fernet:
    key = os.getenv("CLUSTER_PORTAL_SECRET_KEY", DEFAULT_KEY).strip()
    try:
        return Fernet(key.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise RuntimeError(
            "CLUSTER_PORTAL_SECRET_KEY is not a valid Fernet key. "
            "Generate one with: python -c "
            "'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'"
        ) from exc


def is_encrypted(value: str) -> bool:
    return value.startswith(_ENC_PREFIX) and value.endswith(_ENC_SUFFIX)


def encrypt(plaintext: str) -> str:
    token = _fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")
    return f"{_ENC_PREFIX}{token}{_ENC_SUFFIX}"


def decrypt(value: str) -> str:
    if not is_encrypted(value):
        return value

    token = value[len(_ENC_PREFIX) : -len(_ENC_SUFFIX)]
    try:
        return _fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise RuntimeError(
            "Could not decrypt an ENC(...) value with the current key. "
            "Check CLUSTER_PORTAL_SECRET_KEY matches the key the value "
            "was encrypted with."
        ) from exc


def _cli(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in {"encrypt", "decrypt"}:
        print(
            "Usage:\n"
            "  python -m app.crypto encrypt <plaintext>\n"
            "  python -m app.crypto decrypt ENC(<ciphertext>)",
            file=sys.stderr,
        )
        return 2

    action, value = argv
    print(encrypt(value) if action == "encrypt" else decrypt(value))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv[1:]))
