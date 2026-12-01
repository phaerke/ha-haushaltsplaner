"""Sensoren: eine pro Aufgabe plus Übersicht."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HaushaltsplanerConfigEntry
from .const import (
    SIGNAL_TASK_ADDED,
    STATUS_DUE,
    STATUS_OVERDUE,
    STATUS_SOON,
    STATUSES,
)
from .entity import HaushaltsplanerEntity
from .manager import HaushaltsplanerManager


async def async_setup_entry(
    hass: HomeAssistant, entry: HaushaltsplanerConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    manager = entry.runtime_data
    entities: list[SensorEntity] = [
        CountSensor(manager, "overdue", (STATUS_OVERDUE,), "mdi:alert-circle-outline"),
        CountSensor(manager, "due_soon", (STATUS_DUE, STATUS_SOON), "mdi:calendar-clock"),
        BriefingSensor(manager),
    ]
    entities += [TaskSensor(manager, tid) for tid in manager.tasks]
    async_add_entities(entities)

    @callback
    def add_task(task_id: str) -> None:
        async_add_entities([TaskSensor(manager, task_id)])

    entry.async_on_unload(async_dispatcher_connect(hass, f"{SIGNAL_TASK_ADDED}_{entry.entry_id}", add_task))


class TaskSensor(HaushaltsplanerEntity, SensorEntity):
    """Status einer einzelnen Aufgabe."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUSES
    _attr_translation_key = "task"

    def __init__(self, manager: HaushaltsplanerManager, task_id: str) -> None:
        super().__init__(manager)
        self.task_id = task_id
        self._attr_unique_id = f"{manager.entry.entry_id}_{task_id}"

    @property
    def available(self) -> bool:
        return self.task_id in self.manager.tasks

    @property
    def _task(self) -> dict | None:
        return self.manager.tasks.get(self.task_id)

    @property
    def name(self) -> str | None:
        return self._task["name"] if self._task else None

    @property
    def icon(self) -> str | None:
        return self._task["icon"] if self._task else None

    @property
    def native_value(self) -> str | None:
        return self.manager.state_of(self._task).status if self._task else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        task = self._task
        if not task:
            return {}
        data = self.manager.serialize(task)
        return {
            "task_id": task["id"],
            "due_date": data["due_date"],
            "days": data["days"],
            "progress": round(data["progress"], 2) if data["progress"] is not None else None,
            "detail": data["detail"],
            "last_done": task.get("last_done"),
            "interval": f"{task['interval_value']} {task['interval_unit']}",
            "trigger": task["trigger"],
            "area": data["area_name"],
            "assignee": data["assignee"],
            "priority": task["priority"],
            "notes": task.get("notes"),
        }


class CountSensor(HaushaltsplanerEntity, SensorEntity):
    _attr_native_unit_of_measurement = "Aufgaben"

    def __init__(self, manager: HaushaltsplanerManager, key: str, statuses: tuple[str, ...], icon: str) -> None:
        super().__init__(manager)
        self._statuses = statuses
        self._attr_translation_key = key
        self._attr_icon = icon
        self._attr_unique_id = f"{manager.entry.entry_id}_{key}"

    def _matching(self) -> list[dict]:
        return [t for t in self.manager.tasks.values() if self.manager.state_of(t).status in self._statuses]

    @property
    def native_value(self) -> int:
        return len(self._matching())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"tasks": [t["name"] for t in self._matching()]}


class BriefingSensor(HaushaltsplanerEntity, SensorEntity):
    """Kurztext für Sprachansagen (z. B. Morgen-Briefing über Sonos)."""

    _attr_translation_key = "briefing"
    _attr_icon = "mdi:account-voice"

    def __init__(self, manager: HaushaltsplanerManager) -> None:
        super().__init__(manager)
        self._attr_unique_id = f"{manager.entry.entry_id}_briefing"

    @property
    def native_value(self) -> str:
        text = self.manager.briefing_text()
        return text if len(text) <= 255 else text[:252] + "…"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"text": self.manager.briefing_text()}
