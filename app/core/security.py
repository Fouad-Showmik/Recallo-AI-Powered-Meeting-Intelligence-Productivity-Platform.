import hashlib
import hmac

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


def get_fernet():
    key = settings.token_encryption_key.get_secret_value()

    if not key:
        raise RuntimeError(
            "TOKEN_ENCRYPTION_KEY is not configured."
        )

    try:
        return Fernet(key.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise RuntimeError(
            "TOKEN_ENCRYPTION_KEY is not a valid Fernet key."
        ) from exc


def encrypt_secret(value: str) -> str:
    if not value:
        raise ValueError("Cannot encrypt an empty value.")

    encrypted = get_fernet().encrypt(
        value.encode("utf-8")
    )

    return encrypted.decode("utf-8")


def decrypt_secret(value: str) -> str:
    if not value:
        raise ValueError("Encrypted value is empty.")

    try:
        decrypted = get_fernet().decrypt(
            value.encode("utf-8")
        )

        return decrypted.decode("utf-8")

    except InvalidToken as exc:
        raise ValueError(
            "Unable to decrypt the stored credential."
        ) from exc


def hash_secret(value: str) -> str:
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def verify_secret(
    supplied_value: str,
    stored_hash: str,
) -> bool:
    supplied_hash = hash_secret(supplied_value)

    return hmac.compare_digest(
        supplied_hash,
        stored_hash,
    )