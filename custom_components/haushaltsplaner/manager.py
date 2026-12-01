"""Zentrale Verwaltung: Speicher, Neuberechnung, Benachrichtigungen, NFC, Einkaufsliste."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
import logging
from typing import Any, Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import logic
from .const import (
    CONF_NOTIFY_SERVICES,
    CONF_NOTIFY_TIME,
    CONF_PERSON_NOTIFY,
    CONF_SHOPPING_LIST,
    DEFAULT_NOTIFY_TIME,
    DOMAIN,
    EVENT_TASK_COMPLETED,
    EVENT_TASK_DUE,
    HISTORY_LIMIT,
    NOTIFY_ACTION_PREFIX,
    SIGNAL_TASK_ADDED,
    SIGNAL_UPDATED,
    STATUS_DUE,
    STATUS_LABELS,
    STATUS_OK,
    STATUS_OVERDUE,
    STATUS_PAUSED,
    STATUS_SOON,
    STORAGE_KEY,
    STORAGE_VERSION,
    TRIGGER_SENSOR,
    TRIGGER_USAGE,
)

_LOGGER = logging.getLogger(__name__)


class HaushaltsplanerManager:
    """Hält alle Aufgaben und berechnet ihren Zustand."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store = Store(hass, STORAGE_VERSION, f"{STORAGE_KEY}.{entry.entry_id}")
        self.tasks: dict[str, dict] = {}
        self.vacation: bool = False
        self._unsubs: list[CALLBACK_TYPE] = []
        self._state_unsub: CALLBACK_TYPE | None = None
        self._listeners: list[Callable[[], None]] = []
        self._last_status: dict[str, str] = {}

    # ------------------------------------------------------------ Lebenszyklus

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        today = self.today
        for raw in data.get("tasks", []):
            try:
                task = logic.normalize_task(raw, existing=raw, today=today)
            except logic.TaskError as err:
                _LOGGER.warning("Aufgabe übersprungen (%s): %s", err, raw.get("name"))
                continue
            self.tasks[task["id"]] = task
        self.vacation = bool(data.get("vacation", False))
        self._last_status = {tid: self.state_of(t).status for tid, t in self.tasks.items()}

    async def async_start(self) -> None:
        notify_time = self._notify_time()
        self._unsubs.append(
            async_track_time_change(
                self.hass, self._async_daily_check,
                hour=notify_time.hour, minute=notify_time.minute, second=0,
            )
        )
        self._unsubs.append(
            async_track_time_change(self.hass, self._async_midnight, hour=0, minute=0, second=5)
        )
        self._unsubs.append(
            async_track_time_interval(self.hass, self._async_periodic, timedelta(minutes=15))
        )
        self._unsubs.append(self.hass.bus.async_listen("tag_scanned", self._async_tag_scanned))
        self._unsubs.append(
            self.hass.bus.async_listen("mobile_app_notification_action", self._async_notification_action)
        )
        self._track_entities()

    async def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._state_unsub:
            self._state_unsub()
            self._state_unsub = None

    # ------------------------------------------------------------ Helfer

    @property
    def today(self) -> date:
        return dt_util.now().date()

    def _get_value(self, entity_id: str | None) -> Any:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        return state.state if state else None

    def _notify_time(self) -> time:
        raw = self.entry.options.get(CONF_NOTIFY_TIME, DEFAULT_NOTIFY_TIME)
        try:
            return time.fromisoformat(raw)
        except ValueError:
            return time.fromisoformat(DEFAULT_NOTIFY_TIME)

    def state_of(self, task: dict) -> logic.TaskState:
        return logic.compute_state(task, self.today, self._get_value)

    def find(self, key: str) -> dict | None:
        if key in self.tasks:
            return self.tasks[key]
        key_l = key.strip().lower()
        for task in self.tasks.values():
            if task["name"].lower() == key_l:
                return task
        return None

    @callback
    def add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)

        def remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return remove

    def _person_name(self, entity_id: str | None) -> str | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        return state.name if state else entity_id

    def _area_name(self, area_id: str | None) -> str | None:
        if not area_id:
            return None
        area = ar.async_get(self.hass).async_get_area(area_id)
        return area.name if area else None

    def serialize(self, task: dict) -> dict:
        st = self.state_of(task)
        assignee = logic.current_assignee(task)
        data = {k: v for k, v in task.items() if k != "history"}
        data.update(
            {
                "status": st.status,
                "status_label": STATUS_LABELS[st.status],
                "due_date": st.due_date.isoformat() if st.due_date else None,
                "days": st.days,
                "progress": st.progress,
                "detail": st.detail,
                "area_name": self._area_name(task.get("area_id")),
                "assignee": assignee,
                "assignee_name": self._person_name(assignee),
                "entity_id": self.entity_id_for(task["id"]),
                "history": [
                    {"date": h["date"], "by": h.get("by"), "by_name": self._person_name(h.get("by"))}
                    for h in task.get("history", [])[:10]
                ],
            }
        )
        return data

    def entity_id_for(self, task_id: str) -> str | None:
        return er.async_get(self.hass).async_get_entity_id("sensor", DOMAIN, f"{self.entry.entry_id}_{task_id}")

    def summary(self) -> dict[str, list[dict]]:
        groups: dict[str, list[dict]] = {s: [] for s in STATUS_LABELS}
        for task in self.tasks.values():
            groups[self.state_of(task).status].append(task)
        return groups

    def briefing_text(self) -> str:
        groups = self.summary()
        overdue = [t["name"] for t in groups[STATUS_OVERDUE] if t.get("briefing", True)]
        due = [t["name"] for t in groups[STATUS_DUE] if t.get("briefing", True)]
        soon = [t["name"] for t in groups[STATUS_SOON] if t.get("briefing", True)]
        parts = []
        if due:
            parts.append("Heute steht an: " + _join(due) + ".")
        if overdue:
            parts.append("Überfällig: " + _join(overdue) + ".")
        if soon:
            parts.append("Demnächst: " + _join(soon) + ".")
        return " ".join(parts) or "Im Haushalt ist alles erledigt."

    # ------------------------------------------------------------ Änderungen

    async def _async_save(self) -> None:
        await self._store.async_save({"tasks": list(self.tasks.values()), "vacation": self.vacation})

    @callback
    def _async_changed(self) -> None:
        self._track_entities()
        self._check_transitions()
        async_dispatcher_send(self.hass, f"{SIGNAL_UPDATED}_{self.entry.entry_id}")
        for listener in list(self._listeners):
            listener()

    async def async_save_task(self, data: dict) -> dict:
        existing = self.tasks.get(data.get("id")) if data.get("id") else None
        task = logic.normalize_task(data, existing=existing, today=self.today)
        is_new = existing is None
        self.tasks[task["id"]] = task
        await self._async_save()
        if is_new:
            async_dispatcher_send(self.hass, f"{SIGNAL_TASK_ADDED}_{self.entry.entry_id}", task["id"])
        self._async_changed()
        return task

    async def async_delete_task(self, task_id: str) -> None:
        if self.tasks.pop(task_id, None) is None:
            raise logic.TaskError("Aufgabe nicht gefunden")
        registry = er.async_get(self.hass)
        if entity_id := self.entity_id_for(task_id):
            registry.async_remove(entity_id)
        self._last_status.pop(task_id, None)
        await self._async_save()
        self._async_changed()

    async def async_complete(self, task_id: str, by: str | None = None, when: date | None = None) -> dict:
        task = self._require(task_id)
        logic.complete_task(task, when or self.today, by, self._get_value)
        task["history"] = task["history"][:HISTORY_LIMIT]
        await self._async_save()
        self.hass.bus.async_fire(
            EVENT_TASK_COMPLETED,
            {"task_id": task["id"], "name": task["name"], "by": by, "next_due": task["next_due"]},
        )
        self._dismiss_notification(task)
        self._async_changed()
        return task

    async def async_undo(self, task_id: str) -> dict:
        task = self._require(task_id)
        if not logic.undo_completion(task):
            raise logic.TaskError("Nichts zum Rückgängigmachen")
        await self._async_save()
        self._async_changed()
        return task

    async def async_snooze(self, task_id: str, days: int) -> dict:
        task = self._require(task_id)
        logic.snooze_task(task, self.today, days)
        await self._async_save()
        self._dismiss_notification(task)
        self._async_changed()
        return task

    async def async_set_vacation(self, value: bool) -> None:
        self.vacation = value
        await self._async_save()
        self._async_changed()

    def _require(self, task_id: str) -> dict:
        task = self.find(task_id)
        if task is None:
            raise logic.TaskError(f"Aufgabe '{task_id}' nicht gefunden")
        return task

    # ------------------------------------------------------------ Beobachtung

    @callback
    def _track_entities(self) -> None:
        entities = set()
        for task in self.tasks.values():
            if task["trigger"] == TRIGGER_USAGE and task.get("usage_entity"):
                entities.add(task["usage_entity"])
            if task["trigger"] == TRIGGER_SENSOR and task.get("sensor_entity"):
                entities.add(task["sensor_entity"])
        if self._state_unsub:
            self._state_unsub()
            self._state_unsub = None
        if entities:
            self._state_unsub = async_track_state_change_event(
                self.hass, list(entities), self._async_entity_changed
            )

    @callback
    def _async_entity_changed(self, event: Event) -> None:
        self._check_transitions()
        async_dispatcher_send(self.hass, f"{SIGNAL_UPDATED}_{self.entry.entry_id}")
        for listener in list(self._listeners):
            listener()

    async def _async_periodic(self, _now: datetime) -> None:
        self._async_changed()

    async def _async_midnight(self, _now: datetime) -> None:
        self._async_changed()

    @callback
    def _check_transitions(self) -> None:
        """Erkennt neu fällig gewordene Aufgaben (Event + Einkaufsliste)."""
        for task in self.tasks.values():
            st = self.state_of(task)
            before = self._last_status.get(task["id"])
            self._last_status[task["id"]] = st.status
            active = st.status in (STATUS_SOON, STATUS_DUE, STATUS_OVERDUE)
            if active and before in (None, STATUS_OK, STATUS_PAUSED) and before is not None:
                self.hass.bus.async_fire(
                    EVENT_TASK_DUE, {"task_id": task["id"], "name": task["name"], "status": st.status}
                )
            if active and task.get("shopping_item"):
                cycle = logic.shopping_cycle(task)
                if task.get("shopping_added_cycle") != cycle:
                    task["shopping_added_cycle"] = cycle
                    self.hass.async_create_task(self._async_add_shopping(task["shopping_item"]))
                    self.hass.async_create_task(self._async_save())

    async def _async_add_shopping(self, item: str) -> None:
        target = self.entry.options.get(CONF_SHOPPING_LIST)
        if not target or self.hass.states.get(target) is None:
            return
        try:
            await self.hass.services.async_call(
                "todo", "add_item", {"item": item}, target={"entity_id": target}, blocking=True
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Konnte '%s' nicht zur Einkaufsliste hinzufügen: %s", item, err)

    # ------------------------------------------------------------ Benachrichtigungen

    async def _async_daily_check(self, _now: datetime | None = None) -> None:
        self._async_changed()
        if self.vacation:
            return
        for task in self.tasks.values():
            if not task.get("notify", True):
                continue
            st = self.state_of(task)
            remind = st.status in (STATUS_DUE, STATUS_OVERDUE) or (
                st.status == STATUS_SOON and (st.days is None or st.days == task.get("lead_days"))
            )
            if remind:
                await self.async_notify_task(task, st)

    async def async_send_reminders(self) -> None:
        """Manuell auslösen (Service)."""
        await self._async_daily_check()

    def _targets_for(self, task: dict) -> list[str]:
        person_map: dict = self.entry.options.get(CONF_PERSON_NOTIFY) or {}
        assignee = logic.current_assignee(task)
        if assignee and person_map.get(assignee):
            return [person_map[assignee]]
        return list(self.entry.options.get(CONF_NOTIFY_SERVICES) or [])

    async def async_notify_task(self, task: dict, st: logic.TaskState) -> None:
        targets = self._targets_for(task)
        if not targets:
            return
        title = {
            STATUS_OVERDUE: "Überfällig",
            STATUS_DUE: "Heute fällig",
        }.get(st.status, "Bald fällig")
        message = f"{task['name']} – {st.detail}"
        if task.get("notes"):
            message += f"\n{task['notes'][:160]}"
        tid = task["id"]
        data = {
            "tag": f"{DOMAIN}_{tid}",
            "group": DOMAIN,
            "url": "/lovelace",
            "actions": [
                {"action": f"{NOTIFY_ACTION_PREFIX}_DONE_{tid}", "title": "Erledigt"},
                {"action": f"{NOTIFY_ACTION_PREFIX}_SNOOZE1_{tid}", "title": "Morgen"},
                {"action": f"{NOTIFY_ACTION_PREFIX}_SNOOZE7_{tid}", "title": "Nächste Woche"},
            ],
        }
        if task.get("priority") == "high":
            data["push"] = {"interruption-level": "time-sensitive"}
        for target in targets:
            service = target.removeprefix("notify.")
            if not self.hass.services.has_service("notify", service):
                _LOGGER.debug("Notify-Dienst %s existiert nicht", service)
                continue
            await self.hass.services.async_call(
                "notify", service, {"title": f"🧹 {title}", "message": message, "data": data}
            )

    def _dismiss_notification(self, task: dict) -> None:
        for target in self._targets_for(task):
            service = target.removeprefix("notify.")
            if self.hass.services.has_service("notify", service):
                self.hass.async_create_task(
                    self.hass.services.async_call(
                        "notify", service,
                        {"message": "clear_notification", "data": {"tag": f"{DOMAIN}_{task['id']}"}},
                    )
                )

    async def _async_notification_action(self, event: Event) -> None:
        action = str(event.data.get("action", ""))
        prefix = f"{NOTIFY_ACTION_PREFIX}_"
        if not action.startswith(prefix):
            return
        kind, _, task_id = action[len(prefix):].partition("_")
        if task_id not in self.tasks:
            return
        by = self._person_for_user(event.context.user_id) if event.context else None
        if kind == "DONE":
            await self.async_complete(task_id, by=by)
        elif kind.startswith("SNOOZE"):
            await self.async_snooze(task_id, int(kind.removeprefix("SNOOZE") or 1))

    # ------------------------------------------------------------ NFC

    async def _async_tag_scanned(self, event: Event) -> None:
        tag_id = event.data.get("tag_id")
        if not tag_id:
            return
        by = self._person_for_user(event.context.user_id) if event.context else None
        for task in list(self.tasks.values()):
            if task.get("nfc_tag") == tag_id:
                _LOGGER.info("NFC-Tag %s: '%s' erledigt", tag_id, task["name"])
                await self.async_complete(task["id"], by=by)

    def _person_for_user(self, user_id: str | None) -> str | None:
        if not user_id:
            return None
        for state in self.hass.states.async_all("person"):
            if state.attributes.get("user_id") == user_id:
                return state.entity_id
        return None


def _join(names: list[str]) -> str:
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " und " + names[-1]
