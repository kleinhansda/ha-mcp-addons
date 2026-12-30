"""Tests der Etikett-Integration mit simuliertem Drucker."""

import asyncio
import json
import lzma
from time import monotonic
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from bleak.exc import BleakError
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from PIL import Image
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.etikett import api
from custom_components.etikett import protocol as p
from custom_components.etikett.const import DOMAIN, FONTS
from custom_components.etikett.printer import Printer, PrinterError
from custom_components.etikett.render import pick_font, render_label, render_qr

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
    columns = p.image_to_columns(render_label(text, None, length))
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
    assert render_label("x", None, 50).size == (400, 88)
    with pytest.raises(ValueError, match="leer"):
        render_label("  \n ")
    with pytest.raises(ValueError, match="passt nicht"):
        render_label("Viel zu langer Text für so wenig Platz", None, 10)
    with pytest.raises(ValueError, match="Bildhöhe"):
        p.image_to_columns(Image.new("L", (10, 20)))


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    return


@pytest.fixture
async def entry(hass, radio):
    hass.config.components.add("bluetooth_adapters")
    hass.http = Mock(async_register_static_paths=AsyncMock())
    entry = MockConfigEntry(
        domain=DOMAIN, title=NAME, unique_id=ADDRESS, data={"address": ADDRESS}
    )
    entry.add_to_hass(hass)
    with (
        patch("homeassistant.setup._async_process_dependencies", return_value=[]),
        patch("custom_components.etikett.add_extra_js_url"),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        yield entry


async def call(hass, **data):
    return await hass.services.async_call(
        DOMAIN, "drucken", data, blocking=True, return_response=True
    )


class Radio:
    """Ersetzt die Bluetooth-Funktionen und zählt Verbindungen."""

    def __init__(self, client) -> None:
        self.client, self.online, self.connects, self.fail = client, True, 0, False

    def info(self, *args, **kwargs):
        age = 0 if self.online else 999
        return SimpleNamespace(source="x", rssi=-60, time=monotonic() - age)

    async def connect(self, *args, **kwargs):
        self.connects += 1
        if self.fail:
            raise BleakError("weg")
        self.client.printing = False
        return self.client


@pytest.fixture
def radio():
    radio = Radio(FakeClient())
    base = "custom_components.etikett.manager"
    with (
        patch(f"{base}.bluetooth.async_ble_device_from_address", return_value=object()),
        patch(f"{base}.bluetooth.async_last_service_info", radio.info),
        patch(
            f"{base}.bluetooth.async_scanner_by_source",
            return_value=SimpleNamespace(name="Proxy"),
        ),
        patch(f"{base}.establish_connection", radio.connect),
    ):
        yield radio


async def test_print_now(hass, radio, entry) -> None:
    result = await call(hass, text="Hallo", nur_vorschau=True)
    assert result["status"] == "vorschau"
    assert radio.connects == 0
    assert hass.states.async_all("image")[0].state != "unknown"

    result = await call(hass, text="Hallo", kopien=2, datum=True)
    assert result["gedruckt"] is True
    assert result["empfaenger"] == "Proxy"
    assert radio.client.disconnected
    manager = entry.runtime_data
    assert manager.queue == []
    assert manager.history[0]["text"].startswith("Hallo\n")
    assert manager.history[0]["fehler"] is None
    assert manager.battery == 3.95

    for bad in ({"text": "  "}, {"text": "x", "drucker": "gibt es nicht"}):
        with pytest.raises(ServiceValidationError):
            await call(hass, **bad)
    assert await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(ServiceValidationError):
        await call(hass, text="x")


async def test_queue_waits_and_survives_restart(hass, radio, entry) -> None:
    radio.online = False
    assert (await call(hass, text="Eins"))["status"] == "wartet"
    assert (await call(hass, text="Zwei"))["status"] == "wartet"
    assert radio.connects == 0
    assert await hass.config_entries.async_reload(entry.entry_id)
    manager = entry.runtime_data
    assert [x["text"] for x in manager.queue] == ["Eins", "Zwei"]

    # Verbindung klappt erst nicht: Aufträge bleiben erhalten
    radio.online = radio.fail = True
    manager._tick(None)
    await manager._worker
    assert len(manager.queue) == 2
    manager._tick(None)
    assert radio.connects == 1  # Pause vor dem nächsten Versuch

    radio.fail, manager._retry_at = False, 0
    manager._tick(None)
    await manager._worker
    assert manager.queue == []
    assert [x["text"] for x in manager.history] == ["Zwei", "Eins"]


async def test_error_is_not_repeated(hass, radio, entry) -> None:
    radio.client.fail_start = True
    with pytest.raises(HomeAssistantError, match="nicht gestartet"):
        await call(hass, text="Hallo")
    manager = entry.runtime_data
    assert manager.queue == []
    assert "nicht gestartet" in manager.history[0]["fehler"]
    manager._tick(None)
    assert radio.connects == 1


async def test_interrupted_job_is_not_repeated(hass, radio, entry) -> None:
    manager = entry.runtime_data
    radio.online = False
    await call(hass, text="Halb")
    manager.queue[0]["begonnen"] = True
    await manager._save()
    assert await hass.config_entries.async_reload(entry.entry_id)
    manager = entry.runtime_data
    assert manager.queue == []
    assert "unterbrochen" in manager.history[0]["fehler"]


async def test_websocket(hass, radio, entry) -> None:
    connection = Mock(subscriptions={})
    manager = entry.runtime_data
    api.ws_subscribe(hass, connection, {"id": 1})
    assert connection.send_message.call_args[0][0]["event"]["online"] is True
    radio.online = False
    await call(hass, text="Weg damit")
    state = connection.send_message.call_args[0][0]["event"]
    assert [x["text"] for x in state["warteschlange"]] == ["Weg damit"]
    assert await manager.async_remove(state["warteschlange"][0]["id"])
    assert not await manager.async_remove("gibt es nicht")
    assert manager.queue == []
    json.dumps(manager.state())
    connection.subscriptions[1]()
    assert connection.send_message.call_count >= 3


@pytest.mark.parametrize("content", ["https://ha.example.org/a/7", "x" * 100])
def test_qr(content) -> None:
    image = render_label("Kiste 7", content)
    assert image.height == 88
    assert render_label("", content).width < image.width
    qr = render_qr(content)
    assert qr.width == qr.height <= 88


@pytest.mark.parametrize("font", FONTS)
def test_fonts(font) -> None:
    assert pick_font(font, "ÄÖÜäöüß 0123456789 .,:;-+/()&€ · x") == font
    image = render_label("Gulasch\n30.12.2026", None, None, font)
    assert image.height == 88
    assert image.convert("L").getextrema() == (0, 255)


def test_font_fallback() -> None:
    assert pick_font("handschrift", "漢") == "klassisch"


def test_qr_limits() -> None:
    with pytest.raises(ValueError, match="zu lang"):
        render_label("", "x" * 500)
    with pytest.raises(ValueError, match="passt nicht"):
        render_label("", "x", 10)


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
