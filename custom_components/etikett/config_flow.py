"""Einrichtung über Bluetooth-Erkennung oder von Hand."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_ADDRESS

from .const import DOMAIN, MAC_PREFIX, NAME_PREFIX


def _supported(info: BluetoothServiceInfoBleak) -> bool:
    return info.name.startswith(NAME_PREFIX) and info.address.startswith(MAC_PREFIX)


class EtikettConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config-Flow."""

    VERSION = 1

    def __init__(self) -> None:
        """Starte ohne Gerät."""
        self._name = ""
        self._address = ""

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Ein Gerät wurde erkannt."""
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        if not _supported(discovery_info):
            return self.async_abort(reason="not_supported")
        self._name, self._address = discovery_info.name, discovery_info.address
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Bestätige das erkannte Gerät."""
        if user_input is not None:
            return self.async_create_entry(
                title=self._name, data={CONF_ADDRESS: self._address}
            )
        self._set_confirm_only()
        return self.async_show_form(
            step_id="confirm", description_placeholders={"name": self._name}
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Wähle ein sichtbares Gerät aus."""
        configured = self._async_current_ids(include_ignore=False)
        found = {
            info.address: info.name
            for info in async_discovered_service_info(self.hass, connectable=True)
            if _supported(info) and info.address not in configured
        }
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=found.get(address, address), data={CONF_ADDRESS: address}
            )
        if not found:
            return self.async_abort(reason="no_devices_found")
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): vol.In(found)}),
        )
