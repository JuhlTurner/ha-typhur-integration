"""Constants for the Typhur integration."""

import hashlib
from typing import Final

DOMAIN: Final = "typhur"

CONF_REGION: Final = "region"
CONF_COUNTRY: Final = "country"

REGION_EU: Final = "eu"
REGION_US: Final = "us"

API_BASE_URLS: Final[dict[str, str]] = {
    REGION_EU: "https://api.iot.typhur.de",
    REGION_US: "https://api.iot.typhur.com",
}

# Default ISO country code (x-region header) per region. The Typhur API
# validates x-region against the endpoint's region set, so it must match the
# account's country.
DEFAULT_COUNTRY_BY_REGION: Final[dict[str, str]] = {
    REGION_EU: "NO",
    REGION_US: "US",
}

# Public signing constants extracted from the Typhur app — not secrets.
SIGN_CONSTANT: Final = "7d02d81bd7f4483a9a0ac580f2b6ad44"
APP_ID: Final = "ap206cba3069ed4a11"
APP_VERSION: Final = "4200"
# The API validates x-deviceSn as a 32-char hex device serial, so send an
# MD5 hex digest like the Typhur app does.
APP_DEVICE_SN: Final = hashlib.md5(b"ha_typhur_integration_v1").hexdigest()

ENDPOINT_LOGIN: Final = "/app/account/login"
ENDPOINT_DEVICE_LIST: Final = "/app/device/bind/list"

# API response codes.
RESPONSE_CODE_OK: Final = "0"
RESPONSE_CODE_TOKEN_EXPIRED: Final = "52"

DEFAULT_SCAN_INTERVAL_SECONDS: Final = 30

MANUFACTURER: Final = "Typhur"
