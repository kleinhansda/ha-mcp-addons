#!/usr/bin/env python3
"""Tests für den Gmail-Weg und Anhänge in mail_senden_tool.py gegen die echte Brücke (common/mcp_bridge.py) mit
„Bestätigung vor Werkzeugen“ für send_gmail_message, wie in der App Google Workspace MCP.

  python3 homeassistant/openwebui/tests/test_mail_senden_gmail.py
"""
import asyncio
import importlib.util
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BRIDGE = REPO / "common" / "mcp_bridge.py"

# Test-Server wie workspace-mcp: send_gmail_message sendet sofort (die Rückfrage stellt die Brücke)
PROBE = r'''
import json, sys
def out(m): print(json.dumps(m), flush=True)
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m or "method" not in m: continue
    if m["method"] == "initialize":
        out({"jsonrpc": "2.0", "id": m["id"], "result": {"protocolVersion": "2025-06-18",
             "capabilities": {"tools": {}}, "serverInfo": {"name": "gmail-probe", "version": "1"}}})
    elif m["method"] == "tools/list":
        out({"jsonrpc": "2.0", "id": m["id"], "result": {"tools": [{"name": "send_gmail_message",
             "inputSchema": {"type": "object", "properties": {"to": {"type": "string"}, "subject": {"type": "string"},
             "body": {"type": "string"}, "attachments": {"type": "array"}}}}]}})
    else:
        args = m["params"]["arguments"]
        print(json.dumps({"gesendet": args}), file=sys.stderr, flush=True)
        out({"jsonrpc": "2.0", "id": m["id"], "result": {"content": [{"type": "text", "text": "Email sent! Message ID: abc"}]}})
'''

ok = 0


def check(bed, was):
    global ok
    if not bed:
        raise AssertionError(was)
    ok += 1
    print("ok   ", was)


def lade_tool():
    spec = importlib.util.spec_from_file_location("mail_senden", REPO / "homeassistant/openwebui/mail_senden_tool.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


TEXT = "Hallo Papa,\n\nanbei das Etikett v14 für das Helle.\n\nGruß\nDavid"
PDF = "/share/hannesbraeu/druck/2026-12-07_etikett_helles_blanko_v14.pdf"
PNG = "/share/hannesbraeu/druck/v14_style.png"
GEZEIGT = ("**Von:** info@hannesbraeu.de\n**An:** info@hannesbraeu.de\n**Betreff:** Blanko-Etikett Helles v14\n**Anhänge:** "
           "2026-12-07_etikett_helles_blanko_v14.pdf, v14_style.png\n\n" + TEXT + "\n\nSenden?")


def verlauf(freigabe, gezeigt=GEZEIGT):
    return [{"role": "user", "content": "Schick das Etikett an info@"}, {"role": "assistant", "content": gezeigt},
            {"role": "user", "content": freigabe}]


async def main(port):
    mod = lade_tool()
    t = mod.Tools()
    t.valves.gmail_url = f"http://127.0.0.1:{port}/mcp"
    t.valves.gmail_token = "geheim"
    t.valves.brucke_url = "http://127.0.0.1:9/mcp"   # mailbox.org darf in diesen Tests nie angefragt werden
    t.valves.imap_url = ""
    HB = {"id": "hb-designer"}
    kw = dict(an=["info@hannesbraeu.de"], betreff="Blanko-Etikett Helles v14", text=TEXT, anhaenge=[PDF, PNG])

    r = await t.mail_senden(**kw, __messages__=verlauf("Ändere noch den Gruß"), __model__=HB, __metadata__={"chat_id": "c1"})
    check(r.startswith("Nicht gesendet") and "Freigabe" in r, "ohne Freigabe nicht gesendet")

    r = await t.mail_senden(**dict(kw, anhaenge=[PDF, "/share/hannesbraeu/druck/geheim.pdf"]),
                             __messages__=verlauf("ja"), __model__=HB, __metadata__={"chat_id": "c1"})
    check(r.startswith("Nicht gesendet") and "geheim.pdf" in r, "nicht gezeigter Anhang: nicht gesendet: " + r)

    r = await t.mail_senden(**dict(kw, anhaenge=["/config/secrets.yaml"]), __messages__=verlauf("ja"), __model__=HB, __metadata__={"chat_id": "c1"})
    check(r.startswith("Nicht gesendet") and "/share/" in r, "Anhang außerhalb /share: nicht gesendet")

    r = await t.mail_senden(**dict(kw, an=["boese@example.net"]), __messages__=verlauf("ja"), __model__=HB, __metadata__={"chat_id": "c1"})
    check(r.startswith("Nicht gesendet") and "boese@example.net" in r, "anderer Empfänger nicht gesendet")

    r = await t.mail_senden(**kw, __messages__=verlauf("ja, senden"), __model__=HB, __metadata__={"chat_id": "c1"})
    check(r.startswith("Gesendet von info@hannesbraeu.de (Gmail) an info@hannesbraeu.de mit 2"), "mit Freigabe und Rückfrage der Brücke über Gmail gesendet: " + r)

    r = await t.mail_senden(**kw, __messages__=verlauf("ja, senden"), __model__=HB, __metadata__={"chat_id": "c1"})
    check("schon verwendet" in r, "dieselbe Freigabe kein zweites Mal")

    ohne = dict(kw, anhaenge=None)
    r = await t.mail_senden(**ohne, __messages__=verlauf("senden"), __model__=HB, __metadata__={"chat_id": "c2"})
    check(r.startswith("Gesendet von info@hannesbraeu.de (Gmail) an info@hannesbraeu.de.") and "Anh" not in r.split(". ")[0], "ohne Anhänge gesendet: " + r)

    # Nur Hannesbräu-Modelle dürfen über Gmail senden
    r = await t.mail_senden(**kw, __messages__=verlauf("ja"), __model__={"id": "didi-assist"}, __metadata__={"chat_id": "c3"})
    check(r.startswith("Nicht gesendet") and "Modell" in r, "anderes Modell: nicht über Gmail: " + r)

    # mailbox.org: Anhänge nur aus dem outbox-Ordner
    t.valves.mbox_outbox = "/share/mbox/outbox"
    r = await t.mail_senden(**dict(kw, anhaenge=[PDF]), absender="mail@ddsk.cloud",
                            __messages__=verlauf("ja", GEZEIGT.replace("info@hannesbraeu.de\n**An", "mail@ddsk.cloud\n**An")),
                            __model__={"id": "didi-assist"}, __metadata__={"chat_id": "c5"})
    check(r.startswith("Nicht gesendet") and "/share/mbox/outbox" in r, "mailbox.org: Anhang außerhalb outbox abgelehnt: " + r)

    # Rückfrage, die den Empfänger nicht nennt, wird abgelehnt
    # Token aus der Werkzeug-Server-Verbindung, wenn das Ventil leer ist
    class _Cfg: TOOL_SERVER_CONNECTIONS = [{"url": t.valves.gmail_url + "/", "auth_type": "bearer", "key": "geheim"},
                                           {"url": "http://andere/mcp", "auth_type": "bearer", "key": "falsch"}]
    class _App: state = type("S", (), {"config": _Cfg})()
    class _Req: app = _App()
    check(mod.token_aus_verbindung(_Req(), t.valves.gmail_url) == "geheim", "Token aus passender Verbindung gelesen")
    check(mod.token_aus_verbindung(None, t.valves.gmail_url) == "", "ohne Request kein Token")
    t.valves.gmail_token = ""
    r = await t.mail_senden(**kw, __messages__=verlauf("ja"), __model__=HB, __metadata__={"chat_id": "c6"}, __request__=_Req())
    check(r.startswith("Gesendet von info@hannesbraeu.de (Gmail)"), "leeres Ventil: Token aus der Verbindung genutzt: " + r)

    t.valves.gmail_token = "falsch"
    r = await t.mail_senden(**kw, __messages__=verlauf("ja"), __model__=HB, __metadata__={"chat_id": "c4"})
    check(r.startswith("Nicht gesendet") and "401" in r, "falscher Token: nicht gesendet")


def freier_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run():
    port = freier_port()
    with tempfile.TemporaryDirectory() as d:
        probe = Path(d) / "probe.py"
        probe.write_text(PROBE)
        proc = subprocess.Popen([sys.executable, str(BRIDGE), str(port), "--", sys.executable, str(probe)],
                                env={**os.environ, "BRIDGE_TOKEN": "geheim", "BRIDGE_CONFIRM_TOOLS": "send_gmail_message"},
                                stderr=subprocess.PIPE, text=True)
        for _ in range(50):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        try:
            asyncio.run(main(port))
        finally:
            proc.terminate()
            log = proc.communicate(timeout=5)[1]
    gesendet = [json.loads(z)["gesendet"] for z in log.splitlines() if z.startswith('{"gesendet"')]
    check(len(gesendet) == 3, f"genau drei Mails beim Server angekommen ({len(gesendet)})")
    check(gesendet[0]["attachments"] == [{"path": PDF}, {"path": PNG}] and gesendet[0]["body"] == TEXT,
          "Anhänge als path, Text unverändert")
    check("attachments" not in gesendet[1], "ohne Anhänge kein attachments-Feld")
    print(f"\n{ok} Prüfungen bestanden")


if __name__ == "__main__":
    run()
