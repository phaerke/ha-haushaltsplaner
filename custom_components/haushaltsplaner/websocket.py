"""WebSocket-API für die Dashboard-Karte."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar

from . import logic
from .const import DOMAIN
from .templates import TEMPLATES


def _manager(hass: HomeAssistant):
    from . import get_manager  # noqa: PLC0415  (Zirkularimport vermeiden)

    return get_manager(hass)


def _payload(hass: HomeAssistant) -> dict[str, Any]:
    manager = _manager(hass)
    return {
        "tasks": [manager.serialize(t) for t in manager.tasks.values()],
        "vacation": manager.vacation,
        "briefing": manager.briefing_text(),
        "today": manager.today.isoformat(),
    }


@callback
def async_register_websocket(hass: HomeAssistant) -> None:
    for handler in (ws_subscribe, ws_meta, ws_save, ws_delete, ws_complete, ws_undo, ws_snooze, ws_vacation):
        websocket_api.async_register_command(hass, handler)


def _error(connection, msg_id, err: Exception) -> None:
    connection.send_error(msg_id, "invalid", str(err))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/subscribe"})
@callback
def ws_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    try:
        manager = _manager(hass)
    except LookupError as err:
        _error(connection, msg["id"], err)
        return

    @callback
    def forward() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], _payload(hass)))

    connection.subscriptions[msg["id"]] = manager.add_listener(forward)
    connection.send_result(msg["id"])
    forward()


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/meta"})
@callback
def ws_meta(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    areas = sorted(
        ({"id": a.id, "name": a.name} for a in ar.async_get(hass).async_list_areas()),
        key=lambda a: a["name"].lower(),
    )
    persons = [
        {"id": s.entity_id, "name": s.name, "picture": s.attributes.get("entity_picture")}
        for s in hass.states.async_all("person")
    ]
    connection.send_result(msg["id"], {"areas": areas, "persons": persons, "templates": TEMPLATES})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/save", vol.Required("task"): dict}
)
@websocket_api.async_response
async def ws_save(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    try:
        task = await _manager(hass).async_save_task(msg["task"])
    except (logic.TaskError, LookupError) as err:
        _error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], {"id": task["id"]})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/delete", vol.Required("task_id"): str}
)
@websocket_api.async_response
async def ws_delete(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    try:
        await _manager(hass).async_delete_task(msg["task_id"])
    except (logic.TaskError, LookupError) as err:
        _error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"])


def _person_of(hass: HomeAssistant, connection) -> str | None:
    user = connection.user
    if not user:
        return None
    for state in hass.states.async_all("person"):
        if state.attributes.get("user_id") == user.id:
            return state.entity_id
    return None


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/complete",
        vol.Required("task_id"): str,
        vol.Optional("by"): vol.Any(str, None),
        vol.Optional("date"): vol.Any(str, None),
    }
)
@websocket_api.async_response
async def ws_complete(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    try:
        by = msg.get("by") or _person_of(hass, connection)
        task = await _manager(hass).async_complete(msg["task_id"], by=by, when=logic.parse_date(msg.get("date")))
    except (logic.TaskError, LookupError) as err:
        _error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"], {"next_due": task["next_due"]})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/undo", vol.Required("task_id"): str}
)
@websocket_api.async_response
async def ws_undo(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    try:
        await _manager(hass).async_undo(msg["task_id"])
    except (logic.TaskError, LookupError) as err:
        _error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/snooze", vol.Required("task_id"): str, vol.Required("days"): int}
)
@websocket_api.async_response
async def ws_snooze(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    try:
        await _manager(hass).async_snooze(msg["task_id"], msg["days"])
    except (logic.TaskError, LookupError) as err:
        _error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/vacation", vol.Required("value"): bool}
)
@websocket_api.async_response
async def ws_vacation(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict) -> None:
    try:
        await _manager(hass).async_set_vacation(msg["value"])
    except LookupError as err:
        _error(connection, msg["id"], err)
        return
    connection.send_result(msg["id"])
