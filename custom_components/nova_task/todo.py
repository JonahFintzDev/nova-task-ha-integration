"""Todo platform — one TodoListEntity per Nova Task list."""

from __future__ import annotations

import datetime
import logging
from typing import Any

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import NovaTaskCoordinator

_LOGGER = logging.getLogger(__name__)

SUPPORTED_FEATURES = (
    TodoListEntityFeature.CREATE_TODO_ITEM
    | TodoListEntityFeature.UPDATE_TODO_ITEM
    | TodoListEntityFeature.DELETE_TODO_ITEM
    | TodoListEntityFeature.SET_DUE_DATE_ON_ITEM
    | TodoListEntityFeature.SET_DUE_DATETIME_ON_ITEM
    | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up one TodoListEntity for every Nova Task list."""
    coordinator: NovaTaskCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities = [
        NovaTaskTodoList(coordinator, entry, list_data)
        for list_data in coordinator.data.lists
    ]
    async_add_entities(entities, update_before_add=False)


# ---------------------------------------------------------------------------
# Entity
# ---------------------------------------------------------------------------

class NovaTaskTodoList(CoordinatorEntity[NovaTaskCoordinator], TodoListEntity):
    """Represents a single Nova Task list as an HA To-do entity."""

    _attr_supported_features = SUPPORTED_FEATURES
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: NovaTaskCoordinator,
        entry: ConfigEntry,
        list_data: dict[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._list_id: str = list_data["id"]
        self._attr_unique_id = f"{entry.entry_id}_{self._list_id}"
        self._attr_name = list_data["title"]
        self._attr_todo_items = self._build_items()

    # ------------------------------------------------------------------
    # Coordinator update
    # ------------------------------------------------------------------

    def _handle_coordinator_update(self) -> None:
        self._attr_todo_items = self._build_items()
        self.async_write_ha_state()

    def _build_items(self) -> list[TodoItem]:
        """Filter coordinator tasks for this list and convert to TodoItem."""
        if self.coordinator.data is None:
            return []
        return [
            _task_to_todo_item(task)
            for task in self.coordinator.data.tasks
            if task.get("listId") == self._list_id
        ]

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    async def async_create_todo_item(self, item: TodoItem) -> None:
        due_str = _due_to_iso(item.due)
        created = await self.coordinator.async_create_task(
            list_id=self._list_id,
            title=item.summary,
            description=item.description,
            due_date=due_str,
        )
        if created is None:
            raise HomeAssistantError(f"Failed to create task '{item.summary}' in Nova Task.")
        await self.coordinator.async_request_refresh()

    async def async_update_todo_item(self, item: TodoItem) -> None:
        if item.uid is None:
            raise HomeAssistantError("Cannot update a task without a uid.")

        updates: dict[str, Any] = {}

        if item.summary is not None:
            updates["title"] = item.summary
        if item.description is not None:
            updates["description"] = item.description
        if item.due is not None:
            updates["dueDate"] = _due_to_iso(item.due)
        elif item.due is None and hasattr(item, "due"):
            # Explicitly clearing due date
            updates["dueDate"] = None
        if item.status is not None:
            updates["done"] = item.status == TodoItemStatus.COMPLETED

        if not updates:
            return

        result = await self.coordinator.async_update_task(item.uid, updates)
        if result is None:
            raise HomeAssistantError(f"Task '{item.uid}' not found in Nova Task.")
        await self.coordinator.async_request_refresh()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        for uid in uids:
            await self.coordinator.async_delete_task(uid)
        await self.coordinator.async_request_refresh()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _task_to_todo_item(task: dict[str, Any]) -> TodoItem:
    """Convert a Nova Task task dict to a HA TodoItem."""
    status = (
        TodoItemStatus.COMPLETED if task.get("done") else TodoItemStatus.NEEDS_ACTION
    )
    due: datetime.date | None = None
    if task.get("dueDate"):
        due = _parse_due_calendar_date(str(task["dueDate"]))

    return TodoItem(
        uid=task["id"],
        summary=task["title"],
        status=status,
        due=due,
        description=task.get("description") or None,
    )


def _parse_due_calendar_date(due_raw: str) -> datetime.date | None:
    """Calendar date for display in HA, matching the app's local-day semantics.

    The API stores ISO datetimes; taking the first 10 characters is the UTC date and can
    disagree with the calendar day shown in the app (e.g. 19 vs 20).
    """
    s = due_raw.strip()
    try:
        parsed = dt_util.parse_datetime(s)
        if parsed is not None:
            return dt_util.as_local(parsed).date()
    except (ValueError, TypeError, OSError):
        pass
    try:
        return datetime.date.fromisoformat(s[:10])
    except (ValueError, TypeError):
        return None


def _due_to_iso(due: datetime.date | datetime.datetime | None) -> str | None:
    """Convert a date or datetime to an ISO-8601 date string for Nova Task."""
    if due is None:
        return None
    if isinstance(due, datetime.datetime):
        return due.date().isoformat()
    return due.isoformat()
