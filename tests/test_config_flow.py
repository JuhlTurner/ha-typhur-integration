"""Tests for the Typhur config flow."""

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.typhur.api import TyphurAuthError, TyphurConnectionError
from custom_components.typhur.const import CONF_COUNTRY, CONF_REGION, DOMAIN

USER_INPUT = {
    CONF_EMAIL: "user@example.com",
    CONF_PASSWORD: "secret",
    CONF_REGION: "eu",
    CONF_COUNTRY: "",
}


async def test_user_flow_creates_entry(hass: HomeAssistant) -> None:
    """Test a successful user flow creates a config entry."""
    with patch(
        "custom_components.typhur.config_flow.TyphurApiClient"
    ) as mock_client_cls:
        client = mock_client_cls.return_value
        client.async_login = AsyncMock(return_value="token")
        client.async_get_devices = AsyncMock(return_value=[{"deviceId": 123}])
        client.async_close = AsyncMock()

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
        )

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["title"] == "user@example.com"
    assert result["data"][CONF_EMAIL] == "user@example.com"
    assert result["data"][CONF_REGION] == "eu"


async def test_user_flow_invalid_auth(hass: HomeAssistant) -> None:
    """Test invalid credentials show an error."""
    with patch(
        "custom_components.typhur.config_flow.TyphurApiClient"
    ) as mock_client_cls:
        client = mock_client_cls.return_value
        client.async_login = AsyncMock(side_effect=TyphurAuthError("bad login"))
        client.async_close = AsyncMock()

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
        )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_flow_cannot_connect(hass: HomeAssistant) -> None:
    """Test a connection failure shows an error."""
    with patch(
        "custom_components.typhur.config_flow.TyphurApiClient"
    ) as mock_client_cls:
        client = mock_client_cls.return_value
        client.async_login = AsyncMock(side_effect=TyphurConnectionError("down"))
        client.async_close = AsyncMock()

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
        )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_duplicate_aborts(hass: HomeAssistant) -> None:
    """Test the same account cannot be configured twice."""
    with patch(
        "custom_components.typhur.config_flow.TyphurApiClient"
    ) as mock_client_cls:
        client = mock_client_cls.return_value
        client.async_login = AsyncMock(return_value="token")
        client.async_get_devices = AsyncMock(return_value=[])
        client.async_close = AsyncMock()

        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
        )
        assert result["type"] == FlowResultType.CREATE_ENTRY

        result2 = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}, data=USER_INPUT
        )
    assert result2["type"] == FlowResultType.ABORT
    assert result2["reason"] == "already_configured"
