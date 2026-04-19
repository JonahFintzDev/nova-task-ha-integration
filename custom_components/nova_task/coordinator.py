"""DataUpdateCoordinator and API client for Nova Task."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_API_KEY, CONF_API_URL, CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=30)


@dataclass
class NovaTaskData:
    """Snapshot of all lists and tasks fetched from Nova Task."""

    lists: list[dict[str, Any]]
    tasks: list[dict[str, Any]]


class NovaTaskCoordinator(DataUpdateCoordinator[NovaTaskData]):
    """Coordinator that polls Nova Task and exposes CRUD helpers to entities."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        interval = timedelta(
            minutes=entry.options.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
        )
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=interval,
        )
        self._api_url: str = entry.data[CONF_API_URL].rstrip("/")
        self._api_key: str = entry.data[CONF_API_KEY]
        self._session = async_get_clientsession(hass)

    @property
    def api_url(self) -> str:
        return self._api_url

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _headers(self) -> dict[str, str]:
        return {"X-Api-Key": self._api_key}

    async def _request(
        self,
        method: str,
        path: str,
        json: dict[str, Any] | None = None,
    ) -> Any:
        url = f"{self._api_url}{path}"
        try:
            async with self._session.request(
                method,
                url,
                headers=self._headers(),
                json=json,
                timeout=TIMEOUT,
            ) as response:
                if response.status == 401:
                    raise UpdateFailed("Invalid Nova Task API key — re-configure the integration.")
                if response.status == 404:
                    return None
                response.raise_for_status()
                if response.content_type == "application/json":
                    return await response.json()
                return None
        except aiohttp.ClientError as err:
            raise UpdateFailed(f"Cannot reach Nova Task at {self._api_url}: {err}") from err

    # ------------------------------------------------------------------
    # Coordinator update
    # ------------------------------------------------------------------

    async def _async_update_data(self) -> NovaTaskData:
        data = await self._request("GET", "/api/external/sync")
        if data is None:
            raise UpdateFailed("Empty response from Nova Task sync endpoint.")
        return NovaTaskData(
            lists=data.get("lists", []),
            tasks=data.get("tasks", []),
        )

    # ------------------------------------------------------------------
    # CRUD helpers called by TodoListEntity
    # ------------------------------------------------------------------

    async def async_create_task(
        self,
        list_id: str,
        title: str,
        description: str | None = None,
        due_date: str | None = None,
    ) -> dict[str, Any] | None:
        """Create a task in the given list and return the created task."""
        payload: dict[str, Any] = {"listId": list_id, "title": title}
        if description is not None:
            payload["description"] = description
        if due_date is not None:
            payload["dueDate"] = due_date
        return await self._request("POST", "/api/external/tasks", json=payload)

    async def async_update_task(
        self,
        task_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Patch a task by ID."""
        return await self._request("PATCH", f"/api/external/tasks/{task_id}", json=updates)

    async def async_delete_task(self, task_id: str) -> None:
        """Delete a task by ID."""
        await self._request("DELETE", f"/api/external/tasks/{task_id}")
