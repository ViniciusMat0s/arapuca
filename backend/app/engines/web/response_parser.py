"""Lossy normalization: never persist raw headers, strings, keys or JSON payloads."""

import json
from typing import Literal

from app.engines.web.models import SafeResponse


def numeric(value: bytes | None, ceiling: int) -> int | None:
    if value is None or len(value) > 8 or not value.isdigit():
        return None
    result = int(value)
    return result if result <= ceiling else None


def normalize(status: int, headers: list[tuple[bytes, bytes]], body: bytes) -> SafeResponse:
    # Duplicates of otherwise safe headers are ambiguous: discard their values.
    allowed = {b"content-type", b"retry-after", b"ratelimit-remaining"}
    values: dict[bytes, bytes | None] = {}
    for key, value in headers:
        key = key.lower()
        if key in allowed:
            values[key] = value if key not in values else None
    content = (values.get(b"content-type") or b"").split(b";", 1)[0].strip().lower()
    media: Literal["json", "html", "text", "other"] = "other"
    if content == b"application/json":
        media = "json"
    elif content == b"text/html":
        media = "html"
    elif content == b"text/plain":
        media = "text"
    kind: Literal["not_json", "object", "array", "scalar", "invalid"] = "not_json"
    members = 0
    authenticated: bool | None = None
    protection: bool | None = None
    if media == "json":
        try:
            data = json.loads(body)
            kind = (
                "object"
                if isinstance(data, dict)
                else "array"
                if isinstance(data, list)
                else "scalar"
            )
            if isinstance(data, (dict, list)):
                members = min(len(data), 128)
            # Only exact booleans, never truthiness of strings, passwords or nested values.
            if isinstance(data, dict):
                if type(data.get("authenticated")) is bool:
                    authenticated = data["authenticated"]
                if type(data.get("protection_active")) is bool:
                    protection = data["protection_active"]
        except (ValueError, UnicodeError, RecursionError):
            kind = "invalid"
    return SafeResponse(
        status=status,
        received_bytes=len(body),
        media_type=media,
        retry_after_seconds=numeric(values.get(b"retry-after"), 3600),
        rate_limit_remaining=numeric(values.get(b"ratelimit-remaining"), 1000000),
        json_kind=kind,
        json_members=members,
        authenticated=authenticated,
        protection_signaled=protection,
        session_cookie_observed=any(key.lower() == b"set-cookie" for key, _ in headers),
    )
