import hashlib
import secrets


def generate_api_key(prefix: str = "sk-cr-") -> tuple[str, str, str]:
    """
    Generate a secure random API key.
    Returns: (raw_key, key_prefix, key_hash)
    - raw_key: Shown to the user ONLY once (e.g. sk-cr-8f92a7d1...)
    - key_prefix: First 12 chars for display purposes (e.g. sk-cr-8f92a7d1)
    - key_hash: SHA-256 hash stored in database
    """
    random_part = secrets.token_hex(16)
    raw_key = f"{prefix}{random_part}"
    key_prefix = raw_key[:12]
    key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    return raw_key, key_prefix, key_hash


def hash_api_key(raw_key: str) -> str:
    """Hash an API key using SHA-256 for database lookup."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
