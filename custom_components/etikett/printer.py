"""Druckablauf über eine Bluetooth-LE-Verbindung."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from time import monotonic
from typing import Any

from bleak.exc import BleakError

from . import protocol as p

_LOGGER = logging.getLogger(__name__)

WRITE_UUID = "0000ffe9-0000-1000-8000-00805f9b34fb"
NOTIFY_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
PACKET = 128


class PrinterError(Exception):
    """Der Druck ist fehlgeschlagen."""


class Printer:
    """Spricht mit einem bereits verbundenen Drucker."""

    def __init__(self, client: Any) -> None:
        """Übernimm die Verbindung."""
        self._client = client
        self._reader = p.FrameReader()
        self._frames: asyncio.Queue[bytes] = asyncio.Queue()
        self._received = asyncio.Event()
        self._acks: bool | None = None
        self._packet = PACKET

    async def start(self) -> None:
        """Schalte Benachrichtigungen ein."""
        char = self._client.services.get_characteristic(WRITE_UUID)
        if char is None:
            raise PrinterError("Das Gerät hat keinen passenden Druckdienst")
        self._packet = max(20, min(PACKET, char.max_write_without_response_size))
        await self._client.start_notify(NOTIFY_UUID, self._on_data)

    def _on_data(self, _: Any, data: bytearray) -> None:
        self._received.set()
        for frame in self._reader.feed(bytes(data)):
            self._frames.put_nowait(frame)

    def _reset(self) -> None:
        self._reader.clear()
        self._received.clear()
        while not self._frames.empty():
            self._frames.get_nowait()

    async def _write(self, data: bytes) -> None:
        await self._client.write_gatt_char(WRITE_UUID, data, response=False)

    async def command(
        self, cmd: int, a: int = 0, b: int = 0, wait: float = 4.0
    ) -> bytes:
        """Sende einen Befehl und warte auf die passende Antwort."""
        self._reset()
        await self._write(p.command_frame(cmd, a, b))
        try:
            async with asyncio.timeout(wait):
                while True:
                    frame = await self._frames.get()
                    if frame[7] == cmd:
                        return frame
        except TimeoutError as err:
            raise PrinterError(f"Keine Antwort auf Befehl 0x{cmd:02X}") from err

    async def status(self) -> p.Status:
        """Lies den Status, bei Funkaussetzern mit einem zweiten Versuch."""
        try:
            frame = await self.command(p.CMD_STATUS, wait=2.0)
        except PrinterError:
            frame = await self.command(p.CMD_STATUS)
        try:
            return p.parse_status(frame)
        except ValueError as err:
            raise PrinterError(str(err)) from err

    async def _wait(
        self,
        check: Callable[[p.Status], bool],
        limit: float,
        interval: float,
        message: str,
    ) -> p.Status:
        end = monotonic() + limit
        while True:
            status = await self.status()
            if status.error:
                raise PrinterError(status.error)
            if check(status):
                return status
            if monotonic() > end:
                raise PrinterError(message)
            await asyncio.sleep(interval)

    async def _send_buffer(self, stream: bytes) -> None:
        frames = p.data_frames(stream)
        await self.command(p.CMD_DATA, p.FRAME_LEN, len(frames))
        for frame in frames:
            self._reset()
            for offset in range(0, len(frame), self._packet):
                await self._write(frame[offset : offset + self._packet])
                await asyncio.sleep(0.01)
            await self._await_ack()
        await asyncio.sleep(0.05)
        await self.command(p.CMD_BUF_FULL)

    async def _await_ack(self) -> None:
        """Manche Geräte bestätigen jeden Rahmen, andere keinen."""
        if self._acks is False:
            return
        try:
            async with asyncio.timeout(2.0 if self._acks else 0.4):
                await self._received.wait()
            self._acks = True
        except TimeoutError as err:
            if self._acks:
                raise PrinterError(
                    "Der Drucker hat Druckdaten nicht bestätigt"
                ) from err
            self._acks = False

    async def print_job(
        self,
        job: p.Job,
        density: int,
        before_start: Callable[[], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        """Drucke einen Auftrag und gib Messwerte zurück."""
        begin = monotonic()
        status = await self._wait(
            lambda s: not s.busy and not s.printing,
            6,
            0.2,
            "Der Drucker ist beschäftigt",
        )
        battery = status.battery_v
        await self.command(p.CMD_HEAD_RATE, p.head_rate(density))
        if before_start:
            await before_start()
        started = monotonic()
        first_data = 0.0
        try:
            await self.command(p.CMD_START_PRINT)
            await self._wait(
                lambda s: s.printing, 5, 0.05, "Der Drucker hat nicht gestartet"
            )
            await self.command(p.CMD_PAPER_BACK, job.paper_back)
            for index, buffer in enumerate(job.buffers):
                await self._wait(
                    self._buffer_ready, 20, 0.02, "Der Druckpuffer wird nicht frei"
                )
                if index == 0:
                    first_data = monotonic() - started
                await self._send_buffer(buffer)
            await self._wait(
                lambda s: not s.printing and not s.busy,
                60,
                0.2,
                "Der Drucker meldet kein Druckende",
            )
        except (PrinterError, BleakError, asyncio.CancelledError):
            try:
                await self.command(p.CMD_STOP_PRINT, wait=2.0)
            except (PrinterError, BleakError) as err:
                _LOGGER.debug("Abbruchbefehl ohne Antwort: %s", err)
            raise
        return {
            "akku_v": battery,
            "sekunden_bis_daten": round(first_data, 2),
            "sekunden_druck": round(monotonic() - begin, 2),
            "paketgroesse": self._packet,
            "rahmen_bestaetigt": bool(self._acks),
        }

    @staticmethod
    def _buffer_ready(status: p.Status) -> bool:
        if not status.busy and not status.printing:
            raise PrinterError("Der Drucker hat den Druck abgebrochen")
        return not status.buffer_full
