"""Etiketten auf Supvan/Katasymbol-Druckern drucken."""

from __future__ import annotations

import asyncio
from pathlib import Path

import voluptuous as vol
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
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
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from . import api
from .const import DEFAULT_FONT, DOMAIN, FONTS, MAX_LENGTH_MM
from .manager import EtikettManager, build_preview
from .printer import PrinterError

PLATFORMS = [Platform.IMAGE, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CARD_URL = f"/{DOMAIN}/etikett-card.js"
WAIT_SECONDS = 20

SERVICE_SCHEMA = vol.Schema(
    {
        vol.Optional("text", default=""): vol.All(cv.string, vol.Length(max=500)),
        vol.Optional("qr"): vol.All(cv.string, vol.Length(max=500)),
        vol.Optional("datum", default=False): cv.boolean,
        vol.Optional("schrift", default=DEFAULT_FONT): vol.In(FONTS),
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

type EtikettConfigEntry = ConfigEntry[EtikettManager]


def find_entry(hass: HomeAssistant, wanted: str | None) -> EtikettConfigEntry:
    """Finde den gewünschten oder den einzigen Drucker."""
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


async def _drucken(call: ServiceCall) -> ServiceResponse:
    hass = call.hass
    manager = find_entry(hass, call.data.get("drucker")).runtime_data
    label = {
        key: call.data[key]
        for key in ("text", "qr", "schrift", "laenge", "kopien", "dichte")
        if call.data.get(key)
    }
    label["text"] = call.data["text"].strip()
    if call.data["datum"]:
        today = dt_util.now().strftime("%d.%m.%Y")
        label["text"] = f"{label['text']}\n{today}".strip()
    try:
        png, length = await hass.async_add_executor_job(build_preview, label)
        manager.preview = png
        response = {"laenge_mm": length, "gedruckt": False, "status": "vorschau"}
        if call.data["nur_vorschau"]:
            manager.async_changed()
            return response
        future = await manager.async_submit(label)
    except ValueError as err:
        raise ServiceValidationError(str(err)) from err
    if not manager.printing and not manager.online:
        return {**response, "status": "wartet"}
    try:
        async with asyncio.timeout(WAIT_SECONDS):
            result = await asyncio.shield(future)
    except TimeoutError:
        status = "druckt" if manager.printing else "wartet"
        return {**response, "status": status}
    except PrinterError as err:
        raise HomeAssistantError(f"Druck fehlgeschlagen: {err}") from err
    except asyncio.CancelledError:
        if future.cancelled():
            return {**response, "status": "entfernt"}
        raise
    return {**response, **result, "gedruckt": True, "status": "gedruckt"}


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Registriere Aktion, Befehle und Karte."""
    hass.services.async_register(
        DOMAIN,
        "drucken",
        _drucken,
        schema=SERVICE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    api.async_register(hass)
    card = Path(__file__).parent / "frontend" / "etikett-card.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(card), True)]
    )
    version = (await async_get_integration(hass, DOMAIN)).version
    add_extra_js_url(hass, f"{CARD_URL}?v={version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: EtikettConfigEntry) -> bool:
    """Richte einen Drucker ein."""
    manager = EtikettManager(hass, entry, entry.data[CONF_ADDRESS])
    await manager.async_load()
    entry.runtime_data = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(manager.async_start())
    return True


async def async_unload_entry(hass: HomeAssistant, entry: EtikettConfigEntry) -> bool:
    """Entferne einen Drucker."""
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.async_stop()
    return unloaded
