"""Haushaltsplaner – wiederkehrende Haushaltsaufgaben in Home Assistant."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import CARD_FILENAME, DOMAIN, FRONTEND_URL, VERSION
from .manager import HaushaltsplanerManager
from .services import async_register_services
from .websocket import async_register_websocket

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.TODO, Platform.CALENDAR, Platform.SWITCH]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type HaushaltsplanerConfigEntry = ConfigEntry[HaushaltsplanerManager]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Frontend-Karte, WebSocket-API und Dienste einmalig registrieren."""
    card = Path(__file__).parent / "frontend" / CARD_FILENAME
    await hass.http.async_register_static_paths(
        [StaticPathConfig(f"{FRONTEND_URL}/{CARD_FILENAME}", str(card), False)]
    )
    add_extra_js_url(hass, f"{FRONTEND_URL}/{CARD_FILENAME}?v={VERSION}")
    async_register_websocket(hass)
    async_register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: HaushaltsplanerConfigEntry) -> bool:
    await _async_register_resource(hass)
    manager = HaushaltsplanerManager(hass, entry)
    await manager.async_load()
    entry.runtime_data = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await manager.async_start()
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HaushaltsplanerConfigEntry) -> bool:
    await entry.runtime_data.async_stop()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def _async_register_resource(hass: HomeAssistant) -> None:
    """Karte zusätzlich als Dashboard-Ressource eintragen (lädt ohne App-Neustart)."""
    url = f"{FRONTEND_URL}/{CARD_FILENAME}?v={VERSION}"
    try:
        from homeassistant.components.lovelace.const import LOVELACE_DATA  # noqa: PLC0415

        data = hass.data.get(LOVELACE_DATA)
        if data is None or getattr(data, "resource_mode", "storage") != "storage":
            return
        resources = data.resources
        if not resources.loaded:
            await resources.async_load()
            resources.loaded = True
        for item in resources.async_items():
            if str(item.get("url", "")).startswith(f"{FRONTEND_URL}/"):
                if item["url"] != url:
                    await resources.async_update_item(item["id"], {"res_type": "module", "url": url})
                return
        await resources.async_create_item({"res_type": "module", "url": url})
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Dashboard-Ressource nicht registriert: %s", err)


def get_manager(hass: HomeAssistant) -> HaushaltsplanerManager:
    """Liefert den Manager des (einzigen) Eintrags."""
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        return entry.runtime_data
    raise LookupError("Haushaltsplaner ist nicht eingerichtet")
