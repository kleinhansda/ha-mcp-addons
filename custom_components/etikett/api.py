"""WebSocket-Befehle für die Karte."""

from __future__ import annotations

import base64
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, FONTS, MAX_LENGTH_MM
from .manager import EtikettManager, build_preview

LABEL_FIELDS = {
    vol.Optional("text", default=""): vol.All(str, vol.Length(max=500)),
    vol.Optional("qr"): vol.Any(None, vol.All(str, vol.Length(max=500))),
    vol.Optional("schrift"): vol.Any(None, vol.In(FONTS)),
    vol.Optional("laenge"): vol.Any(
        None, vol.All(vol.Coerce(int), vol.Range(min=10, max=MAX_LENGTH_MM))
    ),
}


@callback
def async_register(hass: HomeAssistant) -> None:
    """Melde die Befehle an."""
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_preview)
    websocket_api.async_register_command(hass, ws_remove)


def _manager(hass: HomeAssistant, wanted: str | None) -> EtikettManager:
    from . import find_entry

    return find_entry(hass, wanted).runtime_data


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/subscribe",
        vol.Optional("drucker"): vol.Any(None, str),
    }
)
@callback
def ws_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Sende den Zustand jetzt und bei jeder Änderung."""
    try:
        manager = _manager(hass, msg.get("drucker"))
    except HomeAssistantError as err:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, str(err))
        return

    @callback
    def send() -> None:
        connection.send_message(websocket_api.event_message(msg["id"], manager.state()))

    connection.subscriptions[msg["id"]] = manager.async_listen(send)
    connection.send_result(msg["id"])
    send()


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/preview", **LABEL_FIELDS}
)
@websocket_api.async_response
async def ws_preview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Erzeuge ein Vorschaubild, ohne etwas zu speichern."""
    try:
        png, length = await hass.async_add_executor_job(build_preview, msg)
    except ValueError as err:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    connection.send_result(
        msg["id"], {"png": base64.b64encode(png).decode(), "laenge_mm": length}
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/remove",
        vol.Required("auftrag"): str,
        vol.Optional("drucker"): vol.Any(None, str),
    }
)
@websocket_api.async_response
async def ws_remove(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Entferne einen Auftrag."""
    try:
        manager = _manager(hass, msg.get("drucker"))
    except HomeAssistantError as err:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, str(err))
        return
    connection.send_result(
        msg["id"], {"entfernt": await manager.async_remove(msg["auftrag"])}
    )
