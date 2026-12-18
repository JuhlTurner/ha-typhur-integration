"""Pure helper functions for the Typhur integration (no HA dependencies)."""

from __future__ import annotations

import hashlib
import time
import uuid
from typing import Any

from .const import APP_DEVICE_SN, APP_ID, APP_VERSION, SIGN_CONSTANT


def md5_hex(value: str) -> str:
    """Return the MD5 hex digest of a string."""
    return hashlib.md5(value.encode()).hexdigest()


def fahrenheit_tenths_to_celsius(value: float | int | None) -> float | None:
    """Convert a temperature in tenths of a degree Fahrenheit to Celsius.

    Rounded to one decimal to avoid floating point noise while keeping
    the precision of the source value (0.1 F ~ 0.06 C).
    """
    if value is None:
        return None
    return round((float(value) / 10.0 - 32.0) * 5.0 / 9.0, 1)


def timestamp_to_seconds(value: Any) -> float | None:
    """Normalize an epoch timestamp (seconds or milliseconds) to seconds."""
    if value is None:
        return None
    try:
        ts = float(value)
    except (TypeError, ValueError):
        return None
    if ts <= 0:
        return None
    if ts >= 1e11:
        ts /= 1000.0
    return ts


def cooking_progress_percent(
    start: float | None, end: float | None, now: float
) -> float | None:
    """Return progress from start to end as a percentage (0-100).

    Returns None when the end time is missing or not after the start time,
    so the sensor stays unknown until an end time is available.
    """
    if start is None or end is None or end <= start:
        return None
    percent = (now - start) / (end - start) * 100.0
    return round(min(100.0, max(0.0, percent)), 1)


def build_signed_headers(token: str, body: str, region_code: str) -> dict[str, str]:
    """Build the signed request headers used by every Typhur API call.

    sign = MD5(SIGN_CONSTANT | "x-appId=...;...;x-token=..." | BODY)
    """
    nonce = uuid.uuid4().hex
    timestamp = str(int(time.time() * 1000))
    headers_sorted = [
        ("x-appId", APP_ID),
        ("x-appVersion", APP_VERSION),
        ("x-deviceSn", APP_DEVICE_SN),
        ("x-lang", "en_US"),
        ("x-nonce", nonce),
        ("x-region", region_code),
        ("x-timestamp", timestamp),
        ("x-token", token),
    ]
    parts = ";".join(f"{key}={value}" for key, value in headers_sorted)
    sign = md5_hex(f"{SIGN_CONSTANT}|{parts}|{body}")
    headers = {key: value for key, value in headers_sorted if value}
    headers["x-sign"] = sign
    headers["Content-Type"] = "application/json"
    return headers
