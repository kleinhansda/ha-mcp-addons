"""Vorschau des letzten Etiketts."""

from __future__ import annotations

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import EtikettConfigEntry
from .entity import EtikettEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EtikettConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Lege die Vorschau an."""
    async_add_entities([EtikettPreview(hass, entry)])


class EtikettPreview(EtikettEntity, ImageEntity):
    """Zeigt das zuletzt erzeugte Etikett."""

    _attr_content_type = "image/png"

    def __init__(self, hass: HomeAssistant, entry: EtikettConfigEntry) -> None:
        """Übernimm den Eintrag."""
        super().__init__(hass)
        self._setup(entry, "vorschau")
        self._shown: bytes | None = None

    @callback
    def _changed(self) -> None:
        if self.manager.preview is self._shown:
            return
        self._shown = self.manager.preview
        self._attr_image_last_updated = dt_util.utcnow()
        self.async_write_ha_state()

    async def async_image(self) -> bytes | None:
        """Gib das PNG zurück."""
        return self.manager.preview
