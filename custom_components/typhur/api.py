"""Async client for the Typhur cloud REST API."""

from __future__ import annotations

import json
import logging
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

_LOGGER = logging.getLogger(__name__)

from .const import (
    API_BASE_URLS,
    DEFAULT_COUNTRY_BY_REGION,
    ENDPOINT_DEVICE_LIST,
    ENDPOINT_LOGIN,
    RESPONSE_CODE_OK,
    RESPONSE_CODE_TOKEN_EXPIRED,
)
from .util import build_signed_headers, md5_hex


class TyphurAuthError(HomeAssistantError):
    """Raised when authentication with the Typhur cloud fails."""


class TyphurConnectionError(HomeAssistantError):
    """Raised when the Typhur cloud cannot be reached."""


class TyphurApiClient:
    """Client for the Typhur cloud API.

    Stores the account credentials so the session token can be refreshed
    automatically when it expires (API response code 52).
    """

    def __init__(
        self,
        hass: HomeAssistant,
        email: str,
        password: str,
        region: str,
        country: str | None = None,
    ) -> None:
        """Initialize the client."""
        self._hass = hass
        self._email = email
        self._password = password
        self._base_url = API_BASE_URLS.get(region, API_BASE_URLS["eu"])
        self._region_code = (country or DEFAULT_COUNTRY_BY_REGION.get(region, "NO")).upper()
        self._token: str | None = None
        self._session: aiohttp.ClientSession | None = None

    @property
    def region_code(self) -> str:
        """Return the x-region country code used for signing."""
        return self._region_code

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def async_close(self) -> None:
        """Close the underlying HTTP session."""
        if self._session is not None and not self._session.closed:
            await self._session.close()

    async def _post(
        self,
        endpoint: str,
        body: dict[str, Any],
        token: str | None,
    ) -> dict[str, Any]:
        session = await self._get_session()
        body_str = json.dumps(body, separators=(",", ":"))
        headers = build_signed_headers(token or "none", body_str, self._region_code)
        try:
            async with session.post(
                f"{self._base_url}{endpoint}",
                headers=headers,
                data=body_str,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status != 200:
                    raise TyphurConnectionError(
                        f"Typhur API returned HTTP {resp.status} for {endpoint}"
                    )
                return await resp.json()
        except aiohttp.ClientError as err:
            raise TyphurConnectionError(
                f"Error communicating with Typhur cloud: {err}"
            ) from err
        except TimeoutError as err:
            raise TyphurConnectionError("Timeout communicating with Typhur cloud") from err

    async def async_login(self) -> str:
        """Log in with email and password, returning a session token."""
        body = {
            "accountName": self._email,
            "accountPassword": md5_hex(self._password),
            "deviceInfo": "HomeAssistant",
        }
        data = await self._post(ENDPOINT_LOGIN, body, "none")
        if data.get("code") != RESPONSE_CODE_OK:
            _LOGGER.warning(
                "Typhur login failed for %s: code=%s msg=%s",
                self._email,
                data.get("code"),
                data.get("msg"),
            )
            raise TyphurAuthError(
                f"Typhur login failed: {data.get('msg')} (code {data.get('code')})"
            )
        self._token = data["data"]["token"]
        return self._token

    async def _ensure_token(self) -> str:
        if self._token is None:
            await self.async_login()
        assert self._token is not None
        return self._token

    async def async_get_devices(self) -> list[dict[str, Any]]:
        """Fetch the list of devices bound to the account.

        Each device includes its latest ``lastStatusCmd`` status payload.
        Re-authenticates once if the token has expired.
        """
        token = await self._ensure_token()
        data = await self._post(ENDPOINT_DEVICE_LIST, {}, token)
        if data.get("code") == RESPONSE_CODE_TOKEN_EXPIRED:
            await self.async_login()
            data = await self._post(ENDPOINT_DEVICE_LIST, {}, self._token)
        if data.get("code") != RESPONSE_CODE_OK:
            _LOGGER.warning(
                "Typhur device list failed: code=%s msg=%s", data.get("code"), data.get("msg")
            )
            if data.get("code") in (RESPONSE_CODE_TOKEN_EXPIRED, "10", "11"):
                raise TyphurAuthError(
                    f"Typhur authentication failed: {data.get('msg')}"
                )
            raise TyphurConnectionError(
                f"Typhur device list failed: {data.get('msg')} (code {data.get('code')})"
            )
        devices = data.get("data") or []
        return [d for d in devices if isinstance(d, dict)]
