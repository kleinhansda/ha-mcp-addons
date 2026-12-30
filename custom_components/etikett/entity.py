"""Gemeinsame Basis der Entitäten."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from . import EtikettConfigEntry


class EtikettEntity(Entity):
    """Entität eines Druckers."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def _setup(self, entry: EtikettConfigEntry, key: str) -> None:
        self.manager = entry.runtime_data
        self._attr_translation_key = key
        self._attr_unique_id = f"{self.manager.address}_{key}"
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, self.manager.address)},
            manufacturer="Supvan / Katasymbol",
            name=entry.title,
        )

    async def async_added_to_hass(self) -> None:
        """Höre auf Änderungen."""
        await super().async_added_to_hass()
        self.async_on_remove(self.manager.async_listen(self._changed))

    def _changed(self) -> None:
        self.async_write_ha_state()
