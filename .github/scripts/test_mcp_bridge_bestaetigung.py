#!/usr/bin/env python3
"""Tests für die Bestätigung vor Werkzeugen (BRIDGE_CONFIRM_TOOLS) in common/mcp_bridge.py.

  python3 .github/scripts/test_mcp_bridge_bestaetigung.py common/mcp_bridge.py

Ein Test-Server zählt jeden tools/call auf "senden". Geprüft wird: Rückfrage mit Empfängern und
Betreff, Ausführung nur bei accept mit bestaetigt=true, Ablehnung, falscher Inhalt, Zeitlimit,
Client ohne Rückfrage-Fähigkeit, Aufruf ohne SSE, Alias, fremde Sitzung, getrennter Client und
dass andere Werkzeuge ohne Rückfrage durchlaufen.
"""
from __future__ import annotations

import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BRIDGE = Path(sys.argv[1]).resolve()


def _bruecke_laden():
    import importlib.util
    spec = importlib.util.spec_from_file_location("mcp_bridge_test", BRIDGE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


bruecke = _bruecke_laden()

PROBE = r'''
import json, sys
gesendet = []
def out(m):
    print(json.dumps(m), flush=True)
for line in sys.stdin:
    m = json.loads(line)
    if "method" not in m or "id" not in m:
        continue
    if m["method"] == "initialize":
        out({"jsonrpc": "2.0", "id": m["id"], "result": {"protocolVersion": "2025-06-18",
             "capabilities": {"tools": {}}, "serverInfo": {"name": "probe", "version": "1"}}})
    elif m["method"] == "tools/list":
        out({"jsonrpc": "2.0", "id": m["id"], "result": {"tools": [
            {"name": "senden", "inputSchema": {"type": "object", "properties": {
                "to": {"type": "string"}, "cc": {"type": "string"}, "subject": {"type": "string"},
                "body": {"type": "string"}}}},
            {"name": "senden_alt", "inputSchema": {"type": "object"}},
            {"name": "lesen", "inputSchema": {"type": "object"}},
            {"name": "zaehler", "inputSchema": {"type": "object"}}]}})
    else:
        name = m["params"]["name"]
        if name in ("senden", "senden_alt"):
            gesendet.append(m["params"].get("arguments"))
            text = "gesendet"
        elif name == "zaehler":
            text = json.dumps(len(gesendet))
        else:
            text = "gelesen"
        out({"jsonrpc": "2.0", "id": m["id"], "result": {"content": [{"type": "text", "text": text}]}})
'''

ok = 0
MAIL = {"to": "a@example.com", "cc": "c@example.com", "subject": "Angebot Fass", "body": "Hallo"}


def check(bed, was):
    global ok
    if not bed:
        raise AssertionError(was)
    ok += 1
    print("ok   ", was)


def freier_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Client:
    def __init__(self, port: int, elicitation: bool):
        self.port = port
        self.sitzung = None
        r, h = self.post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "clientInfo": {"name": "test", "version": "1"},
            "capabilities": {"elicitation": {}} if elicitation else {}}})
        r.read()
        self.sitzung = h.get("Mcp-Session-Id")

    def post(self, msg, accept="application/json, text/event-stream"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        kopf = {"Content-Type": "application/json", "Accept": accept}
        if self.sitzung:
            kopf["Mcp-Session-Id"] = self.sitzung
        c.request("POST", "/mcp", json.dumps(msg), kopf)
        r = c.getresponse()
        return r, dict(r.getheaders())

    def aufruf(self, name, args=None, rid=7, accept="application/json, text/event-stream"):
        return self.post({"jsonrpc": "2.0", "id": rid, "method": "tools/call",
                          "params": {"name": name, "arguments": args or {}}}, accept)

    def zaehler(self) -> int:
        r, _ = self.aufruf("zaehler", rid=99, accept="application/json")
        return int(json.loads(r.read())["result"]["content"][0]["text"])


def ereignisse(r):
    daten = []
    while True:
        z = r.fp.readline()
        if not z:
            return
        z = z.decode().rstrip("\n")
        if z.startswith("data: "):
            daten.append(z[6:])
        elif z == "" and daten:
            yield json.loads("\n".join(daten))
            daten = []


def nicht_gesendet(m) -> bool:
    r = m.get("result") or {}
    return r.get("isError") is True and "Nicht gesendet: nicht bestätigt" in r["content"][0]["text"]


def mit_antwort(c, name, args, antwort, rid):
    """Aufruf als Stream, Rückfrage mit `antwort` beantworten; gibt (Rückfrage, Ende) zurück."""
    r, h = c.aufruf(name, args, rid)
    ev = ereignisse(r)
    frage = next(ev)
    c.post({"jsonrpc": "2.0", "id": frage["id"], "result": antwort})[0].read()
    return frage, next(ev)


def main():
    port = freier_port()
    with tempfile.TemporaryDirectory() as d:
        probe = Path(d) / "probe.py"
        probe.write_text(PROBE)
        env = {**os.environ, "BRIDGE_CONFIRM_TOOLS": "senden", "BRIDGE_CONFIRM_TIMEOUT": "2",
               "BRIDGE_ALIASES": "senden_alt=senden"}
        env.pop("BRIDGE_TOKEN", None)
        proc = subprocess.Popen([sys.executable, str(BRIDGE), str(port), "--", sys.executable, str(probe)],
                                env=env, stderr=subprocess.PIPE, text=True)
        try:
            for _ in range(50):
                try:
                    socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                    break
                except OSError:
                    time.sleep(0.1)

            mit = Client(port, elicitation=True)
            ohne = Client(port, elicitation=False)

            # Bestätigt: Rückfrage nennt Empfänger und Betreff, danach führt die App aus
            frage, ende = mit_antwort(mit, "senden", MAIL, {"action": "accept", "content": {"bestaetigt": True}}, 10)
            check(frage.get("method") == "elicitation/create" and str(frage["id"]).startswith("bestaetigung-"),
                  "Rückfrage der Brücke kommt über den Stream")
            text = frage["params"]["message"]
            check(all(x in text for x in ("senden", "a@example.com", "c@example.com", "Angebot Fass")),
                  "Rückfrage nennt Werkzeug, An, Cc und Betreff")
            check("Hallo" not in text, "Rückfrage enthält nicht den Mailtext")
            check("Pfad: dokumente/a.txt" in bruecke.bestaetigung_text("file_trash", {"path": "dokumente/a.txt"}),
                  "Rückfrage nennt den Pfad (file_trash)")
            schema = frage["params"]["requestedSchema"]
            check(schema["properties"]["bestaetigt"]["type"] == "boolean" and schema["required"] == ["bestaetigt"],
                  "Schema verlangt das Feld bestaetigt (boolean)")
            check(ende.get("id") == 10 and ende["result"]["content"][0]["text"] == "gesendet",
                  "accept mit bestaetigt=true: App führt aus, Antwort trägt die Request-ID")
            check(mit.zaehler() == 1, "App hat genau einen Aufruf bekommen")

            # Abgelehnt, falscher Inhalt, accept ohne Feld: nichts ausgeführt
            for antwort, was in (({"action": "decline"}, "decline"),
                                 ({"action": "cancel"}, "cancel"),
                                 ({"action": "accept", "content": {"bestaetigt": False}}, "bestaetigt=false"),
                                 ({"action": "accept", "content": {"bestaetigt": "true"}}, "bestaetigt als Text"),
                                 ({"action": "accept", "content": {}}, "accept ohne Feld")):
                _, ende = mit_antwort(mit, "senden", MAIL, antwort, 11)
                check(nicht_gesendet(ende), f"{was}: Nicht gesendet")
            check(mit.zaehler() == 1, "nach Ablehnungen kein weiterer Aufruf bei der App")

            # Alias auf das bestätigungspflichtige Werkzeug
            frage, ende = mit_antwort(mit, "senden_alt", MAIL, {"action": "decline"}, 12)
            check(frage.get("method") == "elicitation/create" and nicht_gesendet(ende),
                  "Alias fragt ebenfalls nach und sendet ohne Bestätigung nicht")

            # Zeitlimit: keine Antwort
            r, _ = mit.aufruf("senden", MAIL, 13)
            ev = ereignisse(r)
            next(ev)
            t0 = time.monotonic()
            ende = next(ev)
            check(nicht_gesendet(ende) and time.monotonic() - t0 < 10, "keine Antwort im Zeitlimit: Nicht gesendet")

            # Antwort aus fremder Sitzung zählt nicht
            fremd = Client(port, elicitation=True)
            r, _ = mit.aufruf("senden", MAIL, 14)
            ev = ereignisse(r)
            frage = next(ev)
            fremd.post({"jsonrpc": "2.0", "id": frage["id"],
                        "result": {"action": "accept", "content": {"bestaetigt": True}}})[0].read()
            check(nicht_gesendet(next(ev)), "Bestätigung aus fremder Sitzung wird verworfen")

            # Client trennt während der Rückfrage
            r, _ = mit.aufruf("senden", MAIL, 15)
            ev = ereignisse(r)
            next(ev)
            r.close()
            time.sleep(0.3)

            # Client ohne Rückfrage-Fähigkeit und Aufruf ohne SSE: sofort abgelehnt
            r, h = ohne.aufruf("senden", MAIL, 16)
            m = json.loads(r.read())
            check("application/json" in h.get("Content-Type", "") and nicht_gesendet(m),
                  "Client ohne elicitation: Nicht gesendet")
            r, h = mit.aufruf("senden", MAIL, 17, accept="application/json")
            check(nicht_gesendet(json.loads(r.read())), "Aufruf ohne SSE (Accept nur JSON): Nicht gesendet")
            r, _ = ohne.post([{"jsonrpc": "2.0", "id": 18, "method": "tools/call",
                               "params": {"name": "senden", "arguments": MAIL}}])
            check(nicht_gesendet(json.loads(r.read())[0]), "Batch-Aufruf: Nicht gesendet")
            check(mit.zaehler() == 1, "getrennter Client, ohne Fähigkeit, ohne SSE, Batch: App bekam nichts")

            # Andere Werkzeuge laufen ohne Rückfrage durch
            r, h = mit.aufruf("lesen", {}, 19)
            if "text/event-stream" in h.get("Content-Type", ""):
                m = next(ereignisse(r))
            else:
                m = json.loads(r.read())
            check(m.get("id") == 19 and m["result"]["content"][0]["text"] == "gelesen",
                  "anderes Werkzeug (mit Fähigkeit): ohne Rückfrage ausgeführt")
            r, _ = ohne.aufruf("lesen", {}, 20)
            check(json.loads(r.read())["result"]["content"][0]["text"] == "gelesen",
                  "anderes Werkzeug (ohne Fähigkeit): ausgeführt")
        finally:
            proc.terminate()
            log = proc.communicate(timeout=5)[1]
    check("senden: bestätigt, wird ausgeführt" in log and "nicht ausgeführt" in log, "Log nennt Bestätigung und Ablehnung")
    check("a@example.com" not in log, "Log enthält keine Empfänger")
    print(f"\n{ok} Prüfungen bestanden")


if __name__ == "__main__":
    main()
