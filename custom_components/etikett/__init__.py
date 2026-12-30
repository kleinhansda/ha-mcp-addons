"""Etiketten auf Supvan/Katasymbol-Druckern drucken."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from time import monotonic
from typing import Any

import voluptuous as vol
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, DOTS_PER_MM, MAX_LENGTH_MM
from .printer import Printer, PrinterError
from .protocol import Job, encode_job, image_to_columns
from .render import render_text, to_png

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.IMAGE]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_SCHEMA = vol.Schema(
    {
        vol.Required("text"): vol.All(cv.string, vol.Length(min=1, max=500)),
        vol.Optional("laenge"): vol.All(
            vol.Coerce(int), vol.Range(min=10, max=MAX_LENGTH_MM)
        ),
        vol.Optional("kopien", default=1): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=20)
        ),
        vol.Optional("dichte", default=4): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=7)
        ),
        vol.Optional("nur_vorschau", default=False): cv.boolean,
        vol.Optional("drucker"): cv.string,
    }
)


@dataclass
class EtikettData:
    """Laufzeitdaten eines Druckers."""

    address: str
    preview: bytes | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


type EtikettConfigEntry = ConfigEntry[EtikettData]


def _build(
    text: str, length: int | None, copies: int, density: int
) -> tuple[bytes, float, Job]:
    image = render_text(text, length)
    columns = image_to_columns(image)
    job = encode_job([columns] * copies, density)
    return to_png(image), image.width / DOTS_PER_MM, job


async def _print(
    hass: HomeAssistant, address: str, name: str, job: Job, density: int
) -> dict[str, Any]:
    device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
    if device is None:
        raise HomeAssistantError(
            f"{name} ist nicht erreichbar. Ist der Drucker eingeschaltet, in "
            "Reichweite eines Bluetooth-Proxys und nicht mit dem Handy verbunden?"
        )
    info = bluetooth.async_last_service_info(hass, address, connectable=True)
    scanner = bluetooth.async_scanner_by_source(hass, info.source) if info else None
    begin = monotonic()
    client = None
    try:
        client = await establish_connection(
            BleakClientWithServiceCache, device, name, max_attempts=3
        )
        connected = monotonic() - begin
        printer = Printer(client)
        await printer.start()
        result = await printer.print_job(job, density)
    except (BleakError, TimeoutError, PrinterError) as err:
        raise HomeAssistantError(f"Druck fehlgeschlagen: {err}") from err
    finally:
        if client is not None:
            try:
                await client.disconnect()
            except (BleakError, TimeoutError) as err:
                _LOGGER.debug("Trennen fehlgeschlagen: %s", err)
    return {
        **result,
        "sekunden_verbinden": round(connected, 2),
        "empfaenger": scanner.name if scanner else None,
        "rssi": info.rssi if info else None,
    }


def _entry_for(hass: HomeAssistant, wanted: str | None) -> EtikettConfigEntry:
    entries = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
        and (not wanted or wanted in (entry.entry_id, entry.title, entry.unique_id))
    ]
    if not entries:
        raise ServiceValidationError("Kein passender Drucker eingerichtet")
    if len(entries) > 1:
        raise ServiceValidationError("Mehrere Drucker: bitte das Feld drucker angeben")
    return entries[0]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Registriere die Aktion."""

    async def drucken(call: ServiceCall) -> ServiceResponse:
        entry = _entry_for(hass, call.data.get("drucker"))
        data = entry.runtime_data
        density = call.data["dichte"]
        try:
            png, length, job = await hass.async_add_executor_job(
                _build,
                call.data["text"],
                call.data.get("laenge"),
                call.data["kopien"],
                density,
            )
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        data.preview = png
        async_dispatcher_send(hass, f"{DOMAIN}_{entry.entry_id}")
        response = {"laenge_mm": round(length, 1), "gedruckt": False}
        if call.data["nur_vorschau"]:
            return response
        async with data.lock:
            result = await _print(hass, data.address, entry.title, job, density)
        return {**response, **result, "gedruckt": True}

    hass.services.async_register(
        DOMAIN,
        "drucken",
        drucken,
        schema=SERVICE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: EtikettConfigEntry) -> bool:
    """Richte einen Drucker ein."""
    entry.runtime_data = EtikettData(entry.data[CONF_ADDRESS])
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: EtikettConfigEntry) -> bool:
    """Entferne einen Drucker."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
