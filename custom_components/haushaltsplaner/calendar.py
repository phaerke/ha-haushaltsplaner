"""Kalender mit allen zeitbasierten Fälligkeiten (inkl. Vorschau der Folgetermine)."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import HaushaltsplanerConfigEntry
from .const import STATUS_PAUSED, TRIGGER_TIME
from .entity import HaushaltsplanerEntity
from .logic import add_interval, in_season


async def async_setup_entry(
    hass: HomeAssistant, entry: HaushaltsplanerConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([HaushaltsplanerCalendar(entry.runtime_data)])


class HaushaltsplanerCalendar(HaushaltsplanerEntity, CalendarEntity):
    _attr_translation_key = "calendar"

    def __init__(self, manager) -> None:
        super().__init__(manager)
        self._attr_unique_id = f"{manager.entry.entry_id}_calendar"

    def _occurrences(self, start: date, end: date) -> list[CalendarEvent]:
        events: list[CalendarEvent] = []
        today = self.manager.today
        for task in self.manager.tasks.values():
            if task["trigger"] != TRIGGER_TIME:
                continue
            st = self.manager.state_of(task)
            if st.status == STATUS_PAUSED or st.due_date is None:
                continue
            # Überfälliges erscheint heute
            current = max(st.due_date, today)
            for _ in range(60):
                if current > end:
                    break
                if current >= start and (not task.get("season_months") or in_season(task, current)):
                    events.append(
                        CalendarEvent(
                            start=current,
                            end=current + timedelta(days=1),
                            summary=task["name"],
                            description=task.get("notes") or None,
                            uid=f"{task['id']}_{current.isoformat()}",
                        )
                    )
                current = add_interval(current, task["interval_value"], task["interval_unit"])
        events.sort(key=lambda e: e.start)
        return events

    @property
    def event(self) -> CalendarEvent | None:
        today = self.manager.today
        upcoming = self._occurrences(today, today + timedelta(days=400))
        return upcoming[0] if upcoming else None

    async def async_get_events(self, hass: HomeAssistant, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        return self._occurrences(start_date.date(), end_date.date())
