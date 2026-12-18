"""Tests for the pure helper functions (no Home Assistant required)."""

import hashlib
import re

from custom_components.typhur.const import (
    APP_DEVICE_SN,
    APP_ID,
    APP_VERSION,
    SIGN_CONSTANT,
)
from custom_components.typhur.util import (
    build_signed_headers,
    cooking_progress_percent,
    fahrenheit_tenths_to_celsius,
    md5_hex,
    timestamp_to_seconds,
)


def test_md5_hex():
    assert md5_hex("password") == hashlib.md5(b"password").hexdigest()


def test_fahrenheit_tenths_to_celsius():
    assert fahrenheit_tenths_to_celsius(32 * 10) == 0.0
    assert fahrenheit_tenths_to_celsius(212 * 10) == 100.0
    assert fahrenheit_tenths_to_celsius(750) == 23.9
    assert fahrenheit_tenths_to_celsius(1470) == 63.9
    assert fahrenheit_tenths_to_celsius(701) == 21.2
    assert fahrenheit_tenths_to_celsius(None) is None


def test_build_signed_headers_structure():
    headers = build_signed_headers("sometoken", "{}", "NO")
    assert headers["x-appId"] == APP_ID
    assert headers["x-appVersion"] == APP_VERSION
    assert headers["x-deviceSn"] == APP_DEVICE_SN
    assert headers["x-lang"] == "en_US"
    assert headers["x-region"] == "NO"
    assert headers["x-token"] == "sometoken"
    assert headers["Content-Type"] == "application/json"
    assert re.fullmatch(r"[0-9a-f]{32}", headers["x-sign"])
    assert re.fullmatch(r"[0-9a-f]{32}", headers["x-nonce"])
    assert headers["x-timestamp"].isdigit()


def test_build_signed_headers_sign_matches_spec():
    body = '{"a":1}'
    headers = build_signed_headers("tok", body, "US")
    parts = ";".join(
        f"{k}={headers[k]}"
        for k in (
            "x-appId",
            "x-appVersion",
            "x-deviceSn",
            "x-lang",
            "x-nonce",
            "x-region",
            "x-timestamp",
            "x-token",
        )
    )
    expected = hashlib.md5(f"{SIGN_CONSTANT}|{parts}|{body}".encode()).hexdigest()
    assert headers["x-sign"] == expected


def test_build_signed_headers_empty_token_omitted():
    headers = build_signed_headers("", "{}", "NO")
    assert "x-token" not in headers


def test_timestamp_to_seconds():
    assert timestamp_to_seconds(1_700_000_000) == 1_700_000_000.0
    assert timestamp_to_seconds(1_700_000_000_000) == 1_700_000_000.0
    assert timestamp_to_seconds("1700000000") == 1_700_000_000.0
    assert timestamp_to_seconds(None) is None
    assert timestamp_to_seconds(0) is None
    assert timestamp_to_seconds(-5) is None
    assert timestamp_to_seconds("not-a-number") is None


def test_cooking_progress_percent():
    start = 1_700_000_000.0
    end = start + 3600.0
    assert cooking_progress_percent(start, end, start) == 0.0
    assert cooking_progress_percent(start, end, start + 1800.0) == 50.0
    assert cooking_progress_percent(start, end, end) == 100.0
    assert cooking_progress_percent(start, end, end + 600.0) == 100.0
    assert cooking_progress_percent(start, end, start - 600.0) == 0.0


def test_cooking_progress_percent_unavailable_without_end_time():
    start = 1_700_000_000.0
    assert cooking_progress_percent(start, None, start + 100.0) is None
    assert cooking_progress_percent(None, start + 3600.0, start + 100.0) is None
    assert cooking_progress_percent(start, start, start + 100.0) is None
    assert cooking_progress_percent(start, start - 10.0, start + 100.0) is None
