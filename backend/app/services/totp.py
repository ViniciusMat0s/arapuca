"""Small RFC 6238 TOTP and AES-GCM helpers for administrative MFA."""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import Settings

TOTP_PERIOD_SECONDS = 30
TOTP_DIGITS = 6


def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _secret_bytes(secret: str) -> bytes:
    padded = secret.upper() + "=" * ((8 - len(secret) % 8) % 8)
    return base64.b32decode(padded, casefold=True)


def totp_for_step(secret: str, step: int) -> str:
    digest = hmac.digest(_secret_bytes(secret), struct.pack(">Q", step), hashlib.sha1)
    offset = digest[-1] & 0x0F
    binary = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(binary % (10**TOTP_DIGITS)).zfill(TOTP_DIGITS)


def matching_totp_step(secret: str, code: str, *, now: float | None = None) -> int | None:
    if len(code) != TOTP_DIGITS or not code.isascii() or not code.isdigit():
        return None
    current_step = int((time.time() if now is None else now) // TOTP_PERIOD_SECONDS)
    for step in (current_step - 1, current_step, current_step + 1):
        if hmac.compare_digest(totp_for_step(secret, step), code):
            return step
    return None


def encrypt_totp_secret(settings: Settings, secret: str) -> bytes:
    if settings.auth_encryption_key is None:
        raise RuntimeError("MFA encryption key is not configured")
    key = base64.urlsafe_b64decode(settings.auth_encryption_key.get_secret_value())
    nonce = secrets.token_bytes(12)
    ciphertext = AESGCM(key).encrypt(nonce, secret.encode("ascii"), b"authlab-totp-v1")
    return nonce + ciphertext


def decrypt_totp_secret(settings: Settings, ciphertext: bytes) -> str:
    if settings.auth_encryption_key is None or len(ciphertext) < 29:
        raise RuntimeError("MFA credential cannot be decrypted")
    key = base64.urlsafe_b64decode(settings.auth_encryption_key.get_secret_value())
    return AESGCM(key).decrypt(ciphertext[:12], ciphertext[12:], b"authlab-totp-v1").decode("ascii")


def provisioning_uri(secret: str, account_name: str, issuer: str = "Distributed AuthLab") -> str:
    label = quote(f"{issuer}:{account_name}", safe="")
    return (
        f"otpauth://totp/{label}?secret={quote(secret)}&issuer={quote(issuer)}"
        f"&algorithm=SHA1&digits={TOTP_DIGITS}&period={TOTP_PERIOD_SECONDS}"
    )
