"""Einrichtung und Optionen."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_NOTIFY_SERVICES,
    CONF_NOTIFY_TIME,
    CONF_PERSON_NOTIFY,
    CONF_SHOPPING_LIST,
    DEFAULT_NOTIFY_TIME,
    DOMAIN,
)


class HaushaltsplanerConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title="Haushaltsplaner", data={}, options=_clean(user_input))
        return self.async_show_form(step_id="user", data_schema=_schema(self.hass, {}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return HaushaltsplanerOptionsFlow()


class HaushaltsplanerOptionsFlow(OptionsFlow):
    def __init__(self) -> None:
        self._base: dict[str, Any] = {}

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._base = _clean(user_input)
            if self.hass.states.async_entity_ids("person"):
                return await self.async_step_persons()
            return self.async_create_entry(data=self._base)
        return self.async_show_form(step_id="init", data_schema=_schema(self.hass, dict(self.config_entry.options)))

    async def async_step_persons(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        persons = sorted(self.hass.states.async_entity_ids("person"))
        if user_input is not None:
            mapping = {p: user_input[p] for p in persons if user_input.get(p)}
            return self.async_create_entry(data={**self._base, CONF_PERSON_NOTIFY: mapping})
        current = self.config_entry.options.get(CONF_PERSON_NOTIFY) or {}
        services = _notify_services(self.hass)
        schema = {}
        for person in persons:
            key = vol.Optional(person, description={"suggested_value": current.get(person)})
            schema[key] = selector.SelectSelector(
                selector.SelectSelectorConfig(options=services, mode=selector.SelectSelectorMode.DROPDOWN)
            )
        return self.async_show_form(
            step_id="persons",
            data_schema=vol.Schema(schema),
            description_placeholders={"persons": ", ".join(self.hass.states.get(p).name for p in persons)},
        )


def _notify_services(hass) -> list[str]:
    return sorted(f"notify.{name}" for name in hass.services.async_services_for_domain("notify") if name not in ("notify", "send_message", "persistent_notification"))


def _clean(user_input: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in user_input.items() if v not in (None, "")}


def _schema(hass, current: dict[str, Any]) -> vol.Schema:
    services = _notify_services(hass)
    default_services = current.get(CONF_NOTIFY_SERVICES)
    if default_services is None:
        default_services = [s for s in services if s.startswith("notify.mobile_app_")]
    return vol.Schema(
        {
            vol.Optional(CONF_NOTIFY_SERVICES, default=default_services): selector.SelectSelector(
                selector.SelectSelectorConfig(options=services, multiple=True, mode=selector.SelectSelectorMode.LIST)
            ),
            vol.Optional(CONF_NOTIFY_TIME, default=current.get(CONF_NOTIFY_TIME, DEFAULT_NOTIFY_TIME)): selector.TimeSelector(),
            vol.Optional(
                CONF_SHOPPING_LIST, description={"suggested_value": current.get(CONF_SHOPPING_LIST)}
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="todo")),
        }
    )
