"""Config flow for Nova Task — handles setup and options UI in HA."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_API_KEY,
    CONF_API_URL,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    MAX_UPDATE_INTERVAL,
    MIN_UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=15)


async def _validate_credentials(hass: Any, api_url: str, api_key: str) -> str | None:
    """Try to call the sync endpoint. Returns an error key or None on success."""
    session = async_get_clientsession(hass)
    url = f"{api_url.rstrip('/')}/api/external/sync"
    try:
        async with session.get(
            url,
            headers={"X-Api-Key": api_key},
            timeout=TIMEOUT,
        ) as response:
            if response.status == 401:
                return "invalid_auth"
            if not response.ok:
                return "cannot_connect"
            data = await response.json()
            if "lists" not in data:
                return "cannot_connect"
    except aiohttp.ClientConnectionError:
        return "cannot_connect"
    except aiohttp.ClientError:
        return "cannot_connect"
    except Exception:  # noqa: BLE001
        return "unknown"
    return None


class NovaTaskConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial configuration flow."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            api_url = user_input[CONF_API_URL].rstrip("/")
            api_key = user_input[CONF_API_KEY].strip()

            error_key = await _validate_credentials(self.hass, api_url, api_key)
            if error_key:
                errors["base"] = error_key
            else:
                # Prevent duplicate entries for the same server
                await self.async_set_unique_id(api_url.lower())
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=_friendly_title(api_url),
                    data={CONF_API_URL: api_url, CONF_API_KEY: api_key},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_API_URL): str,
                    vol.Required(CONF_API_KEY): str,
                }
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle re-authentication when the API key becomes invalid."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        existing_entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])

        if user_input is not None and existing_entry:
            api_url = existing_entry.data[CONF_API_URL]
            api_key = user_input[CONF_API_KEY].strip()

            error_key = await _validate_credentials(self.hass, api_url, api_key)
            if error_key:
                errors["base"] = error_key
            else:
                self.hass.config_entries.async_update_entry(
                    existing_entry,
                    data={**existing_entry.data, CONF_API_KEY: api_key},
                )
                await self.hass.config_entries.async_reload(existing_entry.entry_id)
                return self.async_abort(reason="reauth_successful")

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): str}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return NovaTaskOptionsFlow(config_entry)


class NovaTaskOptionsFlow(OptionsFlow):
    """Handle options (e.g. update interval) after initial setup."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self._entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_interval = self._entry.options.get(
            CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_UPDATE_INTERVAL, default=current_interval): vol.All(
                        int,
                        vol.Range(min=MIN_UPDATE_INTERVAL, max=MAX_UPDATE_INTERVAL),
                    )
                }
            ),
        )


def _friendly_title(api_url: str) -> str:
    """Strip scheme/port to make a readable entry title."""
    try:
        from urllib.parse import urlparse  # noqa: PLC0415

        parsed = urlparse(api_url)
        return parsed.hostname or api_url
    except Exception:  # noqa: BLE001
        return api_url
