"""Pure helper functions for the Typhur integration (no HA dependencies)."""

from __future__ import annotations

import hashlib
import time
import uuid

from .const import APP_DEVICE_SN, APP_ID, APP_VERSION, SIGN_CONSTANT


def md5_hex(value: str) -> str:
    """Return the MD5 hex digest of a string."""
    return hashlib.md5(value.encode()).hexdigest()


def fahrenheit_tenths_to_celsius(value: float | int | None) -> float | None:
    """Convert a temperature in tenths of a degree Fahrenheit to whole Celsius."""
    if value is None:
        return None
    return round((float(value) / 10.0 - 32.0) * 5.0 / 9.0)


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
