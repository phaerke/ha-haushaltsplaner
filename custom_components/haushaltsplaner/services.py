"""Dienste für Automationen, Skripte und Sprachassistenten."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from . import logic
from .const import DOMAIN

TASK = "task"

SCHEMA_COMPLETE = vol.Schema(
    {vol.Required(TASK): cv.string, vol.Optional("by"): cv.entity_id, vol.Optional("date"): cv.date}
)
SCHEMA_SNOOZE = vol.Schema({vol.Required(TASK): cv.string, vol.Optional("days", default=1): vol.All(int, vol.Range(min=1, max=365))})
SCHEMA_ADD = vol.Schema(
    {
        vol.Required("name"): cv.string,
        vol.Optional("icon"): cv.icon,
        vol.Optional("interval_value", default=1): vol.All(int, vol.Range(min=1)),
        vol.Optional("interval_unit", default="months"): vol.In(["days", "weeks", "months", "years"]),
        vol.Optional("next_due"): cv.date,
        vol.Optional("lead_days", default=3): vol.All(int, vol.Range(min=0)),
        vol.Optional("area_id"): cv.string,
        vol.Optional("notes"): cv.string,
        vol.Optional("assignees"): vol.All(cv.ensure_list, [cv.entity_id]),
    }
)


def _manager(hass: HomeAssistant):
    from . import get_manager  # noqa: PLC0415

    try:
        return get_manager(hass)
    except LookupError as err:
        raise ServiceValidationError(str(err)) from err


@callback
def async_register_services(hass: HomeAssistant) -> None:
    async def complete(call: ServiceCall) -> None:
        manager = _manager(hass)
        task = manager.find(call.data[TASK])
        if task is None:
            raise ServiceValidationError(f"Aufgabe '{call.data[TASK]}' nicht gefunden")
        await manager.async_complete(task["id"], by=call.data.get("by"), when=call.data.get("date"))

    async def snooze(call: ServiceCall) -> None:
        manager = _manager(hass)
        task = manager.find(call.data[TASK])
        if task is None:
            raise ServiceValidationError(f"Aufgabe '{call.data[TASK]}' nicht gefunden")
        await manager.async_snooze(task["id"], call.data["days"])

    async def add(call: ServiceCall) -> ServiceResponse:
        data = dict(call.data)
        if "next_due" in data:
            data["next_due"] = data["next_due"].isoformat()
        try:
            task = await _manager(hass).async_save_task(data)
        except logic.TaskError as err:
            raise ServiceValidationError(str(err)) from err
        return {"id": task["id"], "next_due": task["next_due"]}

    async def send_reminders(call: ServiceCall) -> None:
        await _manager(hass).async_send_reminders()

    async def briefing(call: ServiceCall) -> ServiceResponse:
        manager = _manager(hass)
        groups = manager.summary()
        return {
            "text": manager.briefing_text(),
            **{status: [t["name"] for t in tasks] for status, tasks in groups.items()},
        }

    hass.services.async_register(DOMAIN, "complete_task", complete, SCHEMA_COMPLETE)
    hass.services.async_register(DOMAIN, "snooze_task", snooze, SCHEMA_SNOOZE)
    hass.services.async_register(DOMAIN, "add_task", add, SCHEMA_ADD, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "send_reminders", send_reminders)
    hass.services.async_register(DOMAIN, "get_briefing", briefing, supports_response=SupportsResponse.ONLY)
