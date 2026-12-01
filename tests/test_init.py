from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.haushaltsplaner.const import DOMAIN


async def setup(hass, options=None):
    entry = MockConfigEntry(domain=DOMAIN, title="Haushaltsplaner", data={}, options=options or {}, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_full_flow(hass: HomeAssistant, hass_ws_client, no_frontend):
    notify_calls = async_mock_service(hass, "notify", "mobile_app_test")
    hass.states.async_set("todo.einkauf", "0")
    entry = await setup(hass, {"notify_services": ["notify.mobile_app_test"], "shopping_list": "todo.einkauf"})
    shop_calls = async_mock_service(hass, "todo", "add_item")
    no_frontend.assert_called_once()

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/subscribe"})
    msg = await client.receive_json()
    assert msg["success"]
    msg = await client.receive_json()
    assert msg["event"]["tasks"] == []

    await client.send_json({"id": 2, "type": f"{DOMAIN}/meta"})
    msg = await client.receive_json()
    assert len(msg["result"]["templates"]) > 20

    today = dt_util.now().date()
    past = (today - timedelta(days=3)).isoformat()
    await client.send_json({"id": 3, "type": f"{DOMAIN}/save", "task": {
        "name": "Rückspülfilter spülen", "interval_value": 2, "interval_unit": "months",
        "next_due": past, "shopping_item": "Dichtung"}})
    msg = await client.receive_json()
    while msg.get("type") == "event":
        msg = await client.receive_json()
    assert msg["success"], msg
    task_id = msg["result"]["id"]
    await hass.async_block_till_done()

    state = hass.states.get("sensor.haushaltsplaner_ruckspulfilter_spulen")
    assert state is not None, [s.entity_id for s in hass.states.async_all()]
    assert state.state == "overdue"
    assert hass.states.get("sensor.haushaltsplaner_uberfallig").state == "1"
    assert "Überfällig" in hass.states.get("sensor.haushaltsplaner_briefing").state
    assert len(shop_calls) == 1 and shop_calls[0].data["item"] == "Dichtung"

    # To-do & Kalender
    todo = hass.states.get("todo.haushaltsplaner_fallige_aufgaben")
    assert todo.state == "1"
    assert hass.states.get("calendar.haushaltsplaner_termine") is not None

    # Erinnerungen
    await hass.services.async_call(DOMAIN, "send_reminders", blocking=True)
    assert len(notify_calls) == 1
    assert notify_calls[0].data["data"]["actions"][0]["action"] == f"HHP_DONE_{task_id}"

    # Aktion aus der Mitteilung
    hass.bus.async_fire("mobile_app_notification_action", {"action": f"HHP_DONE_{task_id}"})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.haushaltsplaner_ruckspulfilter_spulen").state == "ok"

    # Rückgängig
    await client.send_json({"id": 4, "type": f"{DOMAIN}/undo", "task_id": task_id})
    msg = await client.receive_json()
    while msg.get("type") == "event":
        msg = await client.receive_json()
    assert msg["success"]
    await hass.async_block_till_done()
    assert hass.states.get("sensor.haushaltsplaner_ruckspulfilter_spulen").state == "overdue"

    # NFC
    await client.send_json({"id": 5, "type": f"{DOMAIN}/save", "task": {"id": task_id, "nfc_tag": "abc-123"}})
    msg = await client.receive_json()
    while msg.get("type") == "event":
        msg = await client.receive_json()
    hass.bus.async_fire("tag_scanned", {"tag_id": "abc-123"})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.haushaltsplaner_ruckspulfilter_spulen").state == "ok"

    # Dienste
    resp = await hass.services.async_call(DOMAIN, "add_task", {"name": "Rauchmelder testen", "interval_value": 1, "interval_unit": "years"}, blocking=True, return_response=True)
    assert resp["id"]
    await hass.services.async_call(DOMAIN, "snooze_task", {"task": "Rauchmelder testen", "days": 2}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.haushaltsplaner_rauchmelder_testen").state == "ok"
    br = await hass.services.async_call(DOMAIN, "get_briefing", {}, blocking=True, return_response=True)
    assert "text" in br

    # Urlaubsmodus
    await hass.services.async_call("switch", "turn_on", {"entity_id": "switch.haushaltsplaner_urlaubsmodus"}, blocking=True)
    assert hass.states.get("switch.haushaltsplaner_urlaubsmodus").state == "on"

    # Löschen
    await client.send_json({"id": 6, "type": f"{DOMAIN}/delete", "task_id": task_id})
    msg = await client.receive_json()
    while msg.get("type") == "event":
        msg = await client.receive_json()
    assert msg["success"]
    await hass.async_block_till_done()
    assert hass.states.get("sensor.haushaltsplaner_ruckspulfilter_spulen") is None

    # Neustart: Daten bleiben
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.haushaltsplaner_rauchmelder_testen") is not None
    assert hass.states.get("switch.haushaltsplaner_urlaubsmodus").state == "on"


async def test_config_flow(hass: HomeAssistant, no_frontend):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"notify_time": "08:00:00"})
    assert result["type"] == "create_entry"
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "abort"


async def test_dashboard_resource(hass: HomeAssistant, no_frontend):
    assert await async_setup_component(hass, "lovelace", {})
    await setup(hass)
    from homeassistant.components.lovelace.const import LOVELACE_DATA

    items = hass.data[LOVELACE_DATA].resources.async_items()
    assert [i["url"] for i in items] == ["/haushaltsplaner_static/haushaltsplaner-card.js?v=0.1.0"]
