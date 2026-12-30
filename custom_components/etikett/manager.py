"""Warteschlange, Verlauf und Druck eines Druckers."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import timedelta
from time import monotonic
from typing import Any

from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.ulid import ulid_now
from PIL import Image

from .const import DOMAIN, DOTS_PER_MM
from .printer import Printer, PrinterError
from .protocol import Job, encode_job, image_to_columns
from .render import render_label, to_png

_LOGGER = logging.getLogger(__name__)

FRESH_SECONDS = 45
POLL = timedelta(seconds=5)
RETRY_SECONDS = 15
HISTORY = 30
MAX_QUEUE = 50

type Label = dict[str, Any]


class Unreachable(Exception):
    """Der Drucker ist aus oder außer Reichweite. Es wurde nichts gedruckt."""


def _render(label: Label) -> Image.Image:
    return render_label(
        label["text"], label.get("qr"), label.get("laenge"), label.get("schrift")
    )


def build_preview(label: Label) -> tuple[bytes, float]:
    """Erzeuge PNG und Länge in Millimetern."""
    image = _render(label)
    return to_png(image), round(image.width / DOTS_PER_MM, 1)


def build_job(label: Label) -> Job:
    """Kodiere ein Etikett für den Drucker."""
    image = _render(label)
    columns = image_to_columns(image)
    return encode_job([columns] * label.get("kopien", 1), label.get("dichte", 4))


class EtikettManager:
    """Verwaltet die Aufträge eines Druckers."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, address: str) -> None:
        """Lege den Manager an."""
        self.hass = hass
        self.entry = entry
        self.address = address
        self.preview: bytes | None = None
        self.battery: float | None = None
        self.printing: str | None = None
        self.queue: list[Label] = []
        self.history: list[Label] = []
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.{entry.entry_id}"
        )
        self._futures: dict[str, asyncio.Future[dict[str, Any]]] = {}
        self._listeners: list[CALLBACK_TYPE] = []
        self._worker: asyncio.Task[None] | None = None
        self._retry_at = 0.0
        self._was_online = False

    async def async_load(self) -> None:
        """Lade gespeicherte Aufträge."""
        data = await self._store.async_load() or {}
        self.history = data.get("verlauf", [])
        for label in data.get("warteschlange", []):
            if label.pop("begonnen", False):
                # Unklar, ob das Etikett gedruckt wurde: nie von selbst wiederholen.
                self._archive(label, "Durch einen Neustart unterbrochen")
            else:
                self.queue.append(label)

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Prüfe regelmäßig, ob der Drucker da ist."""
        self._was_online = self.online
        return async_track_time_interval(self.hass, self._tick, POLL)

    async def async_stop(self) -> None:
        """Beende den laufenden Druck."""
        if self._worker:
            self._worker.cancel()
            await asyncio.gather(self._worker, return_exceptions=True)
        for future in self._futures.values():
            future.cancel()

    @property
    def online(self) -> bool:
        """Ob der Drucker gerade sendet oder druckt."""
        if self.printing:
            return True
        seen = [
            info.time
            for connectable in (True, False)
            if (
                info := bluetooth.async_last_service_info(
                    self.hass, self.address, connectable=connectable
                )
            )
        ]
        return bool(seen) and monotonic() - max(seen) < FRESH_SECONDS

    def state(self) -> dict[str, Any]:
        """Beschreibe den Zustand für die Karte."""
        return {
            "name": self.entry.title,
            "online": self.online,
            "akku_v": self.battery,
            "druckt": self.printing,
            "warteschlange": self.queue,
            "verlauf": self.history,
        }

    @callback
    def async_listen(self, listener: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Melde Änderungen."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def async_changed(self) -> None:
        """Benachrichtige alle Zuhörer."""
        for listener in list(self._listeners):
            listener()

    async def _save(self) -> None:
        await self._store.async_save(
            {"warteschlange": self.queue, "verlauf": self.history}
        )

    def _archive(self, label: Label, error: str | None = None) -> None:
        label = {k: v for k, v in label.items() if k != "begonnen"}
        label["zeit"] = dt_util.utcnow().isoformat()
        label["fehler"] = error
        self.history = [label, *self.history][:HISTORY]

    async def async_submit(self, label: Label) -> asyncio.Future[dict[str, Any]]:
        """Nimm einen Auftrag an. Das Ergebnis kommt, sobald gedruckt wurde."""
        if len(self.queue) >= MAX_QUEUE:
            raise ValueError("Die Warteschlange ist voll")
        label = {**label, "id": ulid_now(), "zeit": dt_util.utcnow().isoformat()}
        future: asyncio.Future[dict[str, Any]] = self.hass.loop.create_future()
        # Niemand muss auf das Ergebnis warten.
        future.add_done_callback(lambda f: f.cancelled() or f.exception())
        self._futures[label["id"]] = future
        self.queue.append(label)
        await self._save()
        self.async_changed()
        self._retry_at = 0.0
        self._kick()
        return future

    async def async_remove(self, label_id: str) -> bool:
        """Entferne einen Auftrag aus Warteschlange oder Verlauf."""
        if label_id == self.printing:
            return False
        before = len(self.queue) + len(self.history)
        self.queue = [x for x in self.queue if x["id"] != label_id]
        self.history = [x for x in self.history if x["id"] != label_id]
        if future := self._futures.pop(label_id, None):
            future.cancel()
        if len(self.queue) + len(self.history) == before:
            return False
        await self._save()
        self.async_changed()
        return True

    @callback
    def _tick(self, _: Any) -> None:
        if (online := self.online) != self._was_online:
            self._was_online = online
            self.async_changed()
        self._kick()

    @callback
    def _kick(self) -> None:
        if (
            self.queue
            and (self._worker is None or self._worker.done())
            and monotonic() >= self._retry_at
            and self.online
        ):
            self._worker = self.entry.async_create_background_task(
                self.hass, self._work(), "etikett_druck"
            )

    async def _work(self) -> None:
        while self.queue:
            label = self.queue[0]
            self.printing = label["id"]
            self.async_changed()
            result: dict[str, Any] = {}
            error: str | None = None
            try:
                job = await self.hass.async_add_executor_job(build_job, label)
                result = await self._print(job, label)
            except Unreachable as err:
                _LOGGER.debug("Drucker nicht erreichbar, Auftrag wartet: %s", err)
                self._retry_at = monotonic() + RETRY_SECONDS
                return
            except (BleakError, TimeoutError, PrinterError, ValueError) as err:
                error = str(err) or type(err).__name__
                _LOGGER.warning("Etikett nicht gedruckt: %s", error)
            except Exception:
                _LOGGER.exception("Unerwarteter Fehler beim Drucken")
                error = "Unerwarteter Fehler, siehe Log"
            finally:
                self.printing = None
                self.async_changed()
            self.queue = [x for x in self.queue if x["id"] != label["id"]]
            self._archive(label, error)
            await self._save()
            self.async_changed()
            future = self._futures.pop(label["id"], None)
            if future is None or future.done():
                continue
            if error:
                future.set_exception(PrinterError(error))
            else:
                future.set_result(result)

    async def _print(self, job: Job, label: Label) -> dict[str, Any]:
        device = bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )
        if device is None:
            raise Unreachable("kein Empfänger mit freier Verbindung")
        info = bluetooth.async_last_service_info(
            self.hass, self.address, connectable=True
        )
        scanner = (
            bluetooth.async_scanner_by_source(self.hass, info.source) if info else None
        )
        begin = monotonic()
        client = None
        try:
            try:
                client = await establish_connection(
                    BleakClientWithServiceCache,
                    device,
                    self.entry.title,
                    max_attempts=2,
                )
                printer = Printer(client)
                await printer.start()
            except (BleakError, TimeoutError) as err:
                raise Unreachable(str(err)) from err
            connected = monotonic() - begin
            result = await printer.print_job(
                job, label.get("dichte", 4), self._mark_started(label)
            )
        finally:
            if client is not None:
                try:
                    await client.disconnect()
                except (BleakError, TimeoutError) as err:
                    _LOGGER.debug("Trennen fehlgeschlagen: %s", err)
        self.battery = result["akku_v"]
        return {
            **result,
            "sekunden_verbinden": round(connected, 2),
            "empfaenger": scanner.name if scanner else None,
            "rssi": info.rssi if info else None,
        }

    def _mark_started(self, label: Label) -> Callable[[], Any]:
        async def mark() -> None:
            label["begonnen"] = True
            await self._save()

        return mark
