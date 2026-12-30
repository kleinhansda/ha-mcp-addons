"""Rahmen, Rasterung und Kodierung für Supvan/Katasymbol E10 (T15-Familie).

Kein Home-Assistant- und kein Bluetooth-Code, damit alles für sich testbar ist.
Protokoll und Kodierung folgen BLEPrint und supvan-katasymbol-printer-web-ui
(beide MIT), siehe NOTICE.
"""

from __future__ import annotations

import lzma
import struct
from dataclasses import dataclass

from PIL import Image

from .const import HEAD_DOTS, PRINT_DOTS

CMD_BUF_FULL = 0x10
CMD_STATUS = 0x11
CMD_START_PRINT = 0x13
CMD_STOP_PRINT = 0x14
CMD_DATA = 0x5C
CMD_PAPER_BACK = 0xBA
CMD_HEAD_RATE = 0xC9

BYTES_PER_COL = HEAD_DOTS // 8
BUF_LEN = 4000
MAX_COLS = 332
LEAD_COLS = 48
FRAME_LEN = 512
FRAME_PAYLOAD = 500


def command_frame(cmd: int, a: int = 0, b: int = 0) -> bytes:
    """Baue einen 16-Byte-Befehl."""
    frame = bytearray(b"\x7e\x5a\x0c\x00\x10\x01\xaa")
    frame += bytes((cmd, 0, 0, 0, 1)) + struct.pack("<HH", a, b)
    struct.pack_into("<H", frame, 8, sum(frame[10:16]) & 0xFFFF)
    return bytes(frame)


def data_frames(stream: bytes) -> list[bytes]:
    """Teile einen komprimierten Puffer in 512-Byte-Rahmen."""
    chunks = [
        stream[i : i + FRAME_PAYLOAD] for i in range(0, len(stream), FRAME_PAYLOAD)
    ]
    frames = []
    for index, chunk in enumerate(chunks):
        frame = bytearray(FRAME_LEN)
        frame[0:8] = b"\x7e\x5a\xfc\x01\x10\x02\xaa\xbb"
        frame[10], frame[11] = index, len(chunks)
        frame[12 : 12 + len(chunk)] = chunk
        struct.pack_into("<H", frame, 8, sum(frame[10:]) & 0xFFFF)
        frames.append(bytes(frame))
    return frames


def _compress(buf: bytes | bytearray) -> bytes:
    raw = lzma.compress(
        bytes(buf),
        format=lzma.FORMAT_RAW,
        filters=[
            {
                "id": lzma.FILTER_LZMA1,
                "dict_size": 8192,
                "lc": 3,
                "lp": 0,
                "pb": 2,
                "nice_len": 128,
            }
        ],
    )
    return b"\x5d" + struct.pack("<IQ", 8192, len(buf)) + raw


def _compress_safe(buf: bytearray) -> bytes:
    """Komprimiere so, dass kein 128-Byte-Paket mit einer Rahmenkennung beginnt."""
    stream = _compress(buf)
    hits = [
        i
        for i in (0x7A, 0xFA, 0x17A)
        if i + 1 < len(stream)
        and stream[i] == 0xAA
        and stream[i + 1] in (0xBB, 0x06, 0xC7, 0x07)
    ]
    if not hits:
        return stream
    for i in hits:
        buf[i] = (buf[i] + 1) & 0xFF
    return _compress(buf)


def image_to_columns(image: Image.Image) -> list[bytes]:
    """Wandle ein Bild (Breite = Etikettenlänge) in Spalten für den Druckkopf."""
    if image.height != PRINT_DOTS:
        raise ValueError(f"Bildhöhe muss {PRINT_DOTS} sein, ist {image.height}")
    head = Image.new("L", (image.width, HEAD_DOTS), 255)
    head.paste(image.convert("L"), (0, (HEAD_DOTS - PRINT_DOTS) // 2))
    pixels = head.load()
    columns = []
    for x in range(head.width):
        column = bytearray(BYTES_PER_COL)
        for y in range(HEAD_DOTS):
            if pixels[x, y] < 128:
                column[y >> 3] |= 1 << (y & 7)
        columns.append(bytes(column))
    return columns


@dataclass(frozen=True)
class Job:
    """Fertig kodierter Druckauftrag."""

    buffers: list[bytes]
    paper_back: int


def encode_job(labels: list[list[bytes]], density: int = 4) -> Job:
    """Kodiere ein oder mehrere Etiketten als zusammenhängenden Auftrag."""
    buf = bytearray(BUF_LEN)
    buffers: list[bytes] = []
    paper_back = 0
    for number, columns in enumerate(labels):
        last = number == len(labels) - 1
        total = len(columns)
        pos = 0
        first = True
        while pos < total:
            skip = 0
            if first and number == 0:
                blank = 0
                while blank < LEAD_COLS and not (blank < total and any(columns[blank])):
                    blank += 1
                if blank >= LEAD_COLS:
                    skip = LEAD_COLS - 1
                    paper_back = 0
                else:
                    skip = max(0, blank - 1)
                    paper_back = LEAD_COLS - skip
                    if skip >= LEAD_COLS - 1:
                        paper_back = 0
                skip = min(skip, total - 1)
                pos = skip
            count = min(MAX_COLS, total - pos)
            end = pos + count == total
            used = count * BYTES_PER_COL
            buf[14 : 14 + used] = b"".join(columns[pos : pos + count])
            buf[2] = (
                (0x02 if first else 0)
                | (0x04 if end else 0)
                | (0x08 if end and last else 0)
                | (0x10 if last else 0)
            )
            buf[3] = (density << 2) | 0x10
            struct.pack_into("<HB", buf, 4, count, BYTES_PER_COL)
            buf[8:14] = bytes((1, 0, 1, 0, skip, 0))
            checksum = sum(buf[2:14]) + sum(
                buf[k * 256 - 1] for k in range(1, (used + 14) // 256 + 1)
            )
            struct.pack_into("<H", buf, 0, checksum & 0xFFFF)
            buffers.append(_compress_safe(buf))
            pos += count
            first = False
    return Job(buffers, paper_back)


def head_rate(density: int) -> int:
    """Rechne Dichte 1 bis 7 in den Heizwert um."""
    return 80 + 10 * (density - 1)


@dataclass(frozen=True)
class Status:
    """Ausgewertete Statusantwort."""

    buffer_full: bool
    busy: bool
    printing: bool
    battery_v: float | None
    error: str | None


def parse_status(frame: bytes) -> Status:
    """Werte die Antwort auf CMD_STATUS aus."""
    if len(frame) < 20:
        raise ValueError("Statusantwort zu kurz")
    s0, s1, s2, s3 = frame[14:18]
    error = None
    if s2 & 0x08:
        error = "Die Klappe ist offen"
    elif s3 & 0x01 or s0 & 0x02:
        error = "Kein Etikettenband erkannt"
    elif s0 & 0x04:
        error = "Das Etikettenband ist leer"
    elif s0 & 0x10:
        error = "Es ist kein Etikettenband eingelegt"
    battery = None
    if len(frame) >= 26:
        battery = round(int.from_bytes(frame[24:26], "little") / 1000, 2)
    return Status(bool(s0 & 0x01), bool(s1 & 0x04), bool(s2 & 0x40), battery, error)


class FrameReader:
    """Setze Antwortrahmen aus beliebig zerteilten Benachrichtigungen zusammen."""

    def __init__(self) -> None:
        """Starte mit leerem Puffer."""
        self._buf = bytearray()

    def clear(self) -> None:
        """Verwirf angefangene Rahmen."""
        self._buf.clear()

    def feed(self, data: bytes) -> list[bytes]:
        """Nimm Daten auf und gib alle vollständigen Rahmen zurück."""
        self._buf += data
        frames = []
        while True:
            start = self._buf.find(b"\x7e\x5a")
            if start < 0:
                del self._buf[: max(0, len(self._buf) - 1)]
                return frames
            del self._buf[:start]
            if len(self._buf) < 4:
                return frames
            total = int.from_bytes(self._buf[2:4], "little") + 4
            if not 8 <= total <= 2048:
                del self._buf[:2]
                continue
            if len(self._buf) < total:
                return frames
            frames.append(bytes(self._buf[:total]))
            del self._buf[:total]
