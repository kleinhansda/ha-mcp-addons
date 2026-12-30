"""Tests der Etikett-Integration mit simuliertem Drucker."""

import asyncio
import lzma
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from PIL import Image
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.etikett import protocol as p
from custom_components.etikett.const import DOMAIN
from custom_components.etikett.printer import Printer, PrinterError
from custom_components.etikett.render import render_text

ADDRESS = "A4:93:40:00:00:01"
NAME = "T0179G000000J001"


class FakeClient:
    """Verhält sich wie der Drucker auf der anderen Seite der Verbindung."""

    def __init__(self, acks=True, mtu=128, error=0, fail_start=False) -> None:
        self.acks, self.error, self.fail_start = acks, error, fail_start
        char = SimpleNamespace(max_write_without_response_size=mtu)
        self.services = SimpleNamespace(get_characteristic=lambda _: char)
        self.commands, self.frames, self.sizes = [], [], []
        self.rx = bytearray()
        self.printing = self.disconnected = False
        self.polls_left = 0

    async def start_notify(self, _, callback) -> None:
        self.notify = callback

    async def disconnect(self) -> None:
        self.disconnected = True

    def reply(self, cmd) -> None:
        body = bytearray(26)
        body[0:8] = b"\x7e\x5a\x16\x00\x00\x03\x55" + bytes((cmd,))
        body[16] = (0x40 if self.printing else 0) | self.error
        body[24:26] = (3950).to_bytes(2, "little")
        # Antworten kommen geteilt an
        self.notify(None, bytearray(body[:20]))
        self.notify(None, bytearray(body[20:]))

    async def write_gatt_char(self, _, data, response) -> None:
        assert response is False
        self.sizes.append(len(data))
        self.rx += data
        size = 16 if self.rx[2] == 0x0C else 512
        if len(self.rx) < size:
            return
        frame, self.rx = bytes(self.rx[:size]), self.rx[size:]
        assert int.from_bytes(frame[8:10], "little") == sum(frame[10:]) & 0xFFFF
        if size == 512:
            self.frames.append(frame)
            if self.acks:
                self.reply(0)
            return
        cmd = frame[7]
        if cmd != p.CMD_STATUS:
            self.commands.append(cmd)
        if cmd == p.CMD_START_PRINT:
            self.printing = not self.fail_start
        elif cmd == p.CMD_STOP_PRINT:
            self.printing = False
        elif cmd == p.CMD_BUF_FULL and self.last_buffer():
            self.polls_left = 3
        elif cmd == p.CMD_STATUS and self.polls_left:
            self.polls_left -= 1
            self.printing = self.polls_left > 0
        self.reply(cmd)

    def buffers(self) -> list[bytes]:
        result, current = [], b""
        for frame in self.frames:
            current += frame[12:]
            if frame[10] == frame[11] - 1:
                result.append(
                    lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(current)
                )
                current = b""
        return result

    def last_buffer(self) -> bool:
        return bool(self.buffers()[-1][2] & 0x08)


def decode(buffers: list[bytes]) -> list[bytes]:
    """Lies die Spalten so zurück, wie der Drucker sie sieht."""
    columns = []
    for buf in buffers:
        columns += [bytes(12)] * buf[12]
        count = int.from_bytes(buf[4:6], "little")
        columns += [buf[14 + i * 12 : 26 + i * 12] for i in range(count)]
    return columns


@pytest.mark.parametrize("acks", [True, False])
@pytest.mark.parametrize("mtu", [20, 128, 512])
@pytest.mark.parametrize(
    ("text", "length"),
    [("Hallo", None), ("Gulasch\nÄÖÜ 30.12.2026", None), ("Ein langer Text " * 6, 120)],
)
async def test_print(acks, mtu, text, length) -> None:
    columns = p.image_to_columns(render_text(text, length))
    client = FakeClient(acks, mtu)
    printer = Printer(client)
    await printer.start()
    result = await printer.print_job(p.encode_job([columns]), 4)
    assert decode(client.buffers()) == columns
    assert client.commands[:3] == [p.CMD_HEAD_RATE, p.CMD_START_PRINT, p.CMD_PAPER_BACK]
    assert p.CMD_STOP_PRINT not in client.commands
    assert max(client.sizes) <= min(128, mtu)
    assert result["rahmen_bestaetigt"] is acks
    assert result["akku_v"] == 3.95


async def test_cover_open() -> None:
    client = FakeClient(error=0x08)
    printer = Printer(client)
    await printer.start()
    with pytest.raises(PrinterError, match="Klappe"):
        await printer.print_job(p.encode_job([[b"\1" * 12] * 80]), 4)
    assert client.commands == []


async def test_no_start_sends_stop() -> None:
    client = FakeClient(fail_start=True)
    printer = Printer(client)
    await printer.start()
    with pytest.raises(PrinterError, match="nicht gestartet"):
        await printer.print_job(p.encode_job([[b"\1" * 12] * 80]), 4)
    assert client.commands[-1] == p.CMD_STOP_PRINT


def test_frame_reader_resync() -> None:
    frame = p.command_frame(0x11)
    reader = p.FrameReader()
    assert reader.feed(b"\x00\x7e" + frame[:5]) == []
    assert reader.feed(frame[5:] + frame) == [frame, frame]


def test_render_limits() -> None:
    assert render_text("x", 50).size == (400, 88)
    with pytest.raises(ValueError, match="leer"):
        render_text("  \n ")
    with pytest.raises(ValueError, match="passt nicht"):
        render_text("Viel zu langer Text für so wenig Platz", 10)
    with pytest.raises(ValueError, match="Bildhöhe"):
        p.image_to_columns(Image.new("L", (10, 20)))


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    return


@pytest.fixture
async def entry(hass):
    hass.config.components.add("bluetooth_adapters")
    hass.http = Mock()
    entry = MockConfigEntry(
        domain=DOMAIN, title=NAME, unique_id=ADDRESS, data={"address": ADDRESS}
    )
    entry.add_to_hass(hass)
    with patch("homeassistant.setup._async_process_dependencies", return_value=[]):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


async def call(hass, **data):
    return await hass.services.async_call(
        DOMAIN, "drucken", data, blocking=True, return_response=True
    )


async def test_action(hass, entry) -> None:
    base = "custom_components.etikett"
    client = FakeClient()

    async def connect(*args, **kwargs):
        return client

    result = await call(hass, text="Hallo", nur_vorschau=True)
    assert result["gedruckt"] is False
    states = hass.states.async_all("image")
    assert len(states) == 1
    assert states[0].state != "unknown"

    info = SimpleNamespace(source="x", rssi=-60)
    with (
        patch(f"{base}.bluetooth.async_ble_device_from_address", return_value=object()),
        patch(f"{base}.bluetooth.async_last_service_info", return_value=info),
        patch(
            f"{base}.bluetooth.async_scanner_by_source",
            return_value=SimpleNamespace(name="Proxy"),
        ),
        patch(f"{base}.establish_connection", connect),
    ):
        result = await call(hass, text="Hallo", kopien=2)
    assert result["gedruckt"] is True
    assert result["empfaenger"] == "Proxy"
    assert client.disconnected
    assert len(client.buffers()) == 2

    with (
        patch(f"{base}.bluetooth.async_ble_device_from_address", return_value=None),
        pytest.raises(HomeAssistantError, match="nicht erreichbar"),
    ):
        await call(hass, text="Hallo")
    with pytest.raises(ServiceValidationError):
        await call(hass, text="   ")
    with pytest.raises(ServiceValidationError):
        await call(hass, text="x", drucker="gibt es nicht")

    assert await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(ServiceValidationError):
        await call(hass, text="x")


@pytest.mark.parametrize(
    ("name", "address", "ok"),
    [(NAME, ADDRESS, True), ("T01xx", "00:11:22:33:44:55", False)],
)
async def test_discovery(hass, name, address, ok) -> None:
    info = SimpleNamespace(name=name, address=address)
    with patch("homeassistant.config_entries._load_integration", return_value=None):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "bluetooth"}, data=info
        )
        if not ok:
            assert result["reason"] == "not_supported"
            return
        assert result["type"] is FlowResultType.FORM
        with patch("custom_components.etikett.async_setup_entry", return_value=True):
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {}
            )
            await asyncio.sleep(0)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == NAME
    assert result["data"] == {"address": ADDRESS}
