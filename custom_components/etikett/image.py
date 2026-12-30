"""Vorschau des letzten Etiketts."""

from __future__ import annotations

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import EtikettConfigEntry
from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EtikettConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Lege die Vorschau an."""
    async_add_entities([EtikettPreview(hass, entry)])


class EtikettPreview(ImageEntity):
    """Zeigt das zuletzt erzeugte Etikett."""

    _attr_has_entity_name = True
    _attr_translation_key = "vorschau"
    _attr_content_type = "image/png"

    def __init__(self, hass: HomeAssistant, entry: EtikettConfigEntry) -> None:
        """Übernimm den Eintrag."""
        super().__init__(hass)
        self._entry = entry
        address = entry.runtime_data.address
        self._attr_unique_id = f"{address}_vorschau"
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, address)},
            manufacturer="Supvan / Katasymbol",
            name=entry.title,
        )

    async def async_added_to_hass(self) -> None:
        """Höre auf neue Etiketten."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, f"{DOMAIN}_{self._entry.entry_id}", self._updated
            )
        )

    @callback
    def _updated(self) -> None:
        self._attr_image_last_updated = dt_util.utcnow()
        self.async_write_ha_state()

    async def async_image(self) -> bytes | None:
        """Gib das PNG zurück."""
        return self._entry.runtime_data.preview
