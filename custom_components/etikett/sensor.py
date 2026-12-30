"""Sensoren für Warteschlange und Akku."""

from __future__ import annotations

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfElectricPotential
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import EtikettConfigEntry
from .entity import EtikettEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EtikettConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Lege die Sensoren an."""
    async_add_entities([QueueSensor(entry), BatterySensor(entry)])


class QueueSensor(EtikettEntity, SensorEntity):
    """Anzahl wartender Etiketten."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: EtikettConfigEntry) -> None:
        """Übernimm den Eintrag."""
        self._setup(entry, "warteschlange")

    @property
    def native_value(self) -> int:
        """Zähle die Aufträge."""
        return len(self.manager.queue)


class BatterySensor(EtikettEntity, RestoreSensor):
    """Akkuspannung beim letzten Druck."""

    _attr_device_class = SensorDeviceClass.VOLTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfElectricPotential.VOLT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: EtikettConfigEntry) -> None:
        """Übernimm den Eintrag."""
        self._setup(entry, "akku")

    async def async_added_to_hass(self) -> None:
        """Stelle den letzten Wert wieder her."""
        await super().async_added_to_hass()
        if self.manager.battery is None and (
            last := await self.async_get_last_sensor_data()
        ):
            self.manager.battery = last.native_value

    @callback
    def _changed(self) -> None:
        self.async_write_ha_state()

    @property
    def native_value(self) -> float | None:
        """Gib die Spannung zurück."""
        return self.manager.battery
