"""Argon2id password hashing with parameters supplied by validated settings."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import Settings


class PasswordService:
    def __init__(self, settings: Settings) -> None:
        self.hasher = PasswordHasher(
            time_cost=settings.password_hash_time_cost,
            memory_cost=settings.password_hash_memory_kib,
            parallelism=settings.password_hash_parallelism,
            hash_len=32,
            salt_len=16,
        )
        self._minimum_length = settings.password_min_length
        # Per-process dummy material equalizes the expensive verifier path for unknown users.
        self.dummy_hash = self.hasher.hash("dummy-only-never-valid-authlab-password")

    def hash(self, password: str) -> str:
        self.validate_password(password)
        return self.hasher.hash(password)

    def validate_password(self, password: str) -> None:
        if len(password) < self._minimum_length:
            raise ValueError("Password does not meet the minimum length")

    def verify(self, password: str, encoded_hash: str) -> bool:
        try:
            return self.hasher.verify(encoded_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False

    def needs_rehash(self, encoded_hash: str) -> bool:
        try:
            return self.hasher.check_needs_rehash(encoded_hash)
        except (InvalidHashError, VerificationError):
            return False
