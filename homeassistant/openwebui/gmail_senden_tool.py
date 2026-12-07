"""
title: Gmail senden approval
author: David
version: 1.1.0
description: Sendet eine Mail oder Antwort vom Hannesbräu-Konto (Google Workspace MCP), auch mit Anhängen aus /share, nur nach Freigabe im Chat: Davids letzte Nachricht muss „ja“, „senden“, „yes“ oder „send“ sein, und Empfänger, Betreff, Text und die Dateinamen der Anhänge müssen genau so in der Antwort davor stehen. Kein Dialog.
"""

# Gegenstück zu „Mail senden approval“ (mailbox.org) für das Hannesbräu-Konto. Ruft
# send_gmail_message direkt über die interne Brücke der App Google Workspace MCP auf. Das
# Werkzeug selbst ist für die Modelle in Open WebUI gesperrt (Filter „!send_gmail_message“ an
# der Verbindung g-workspacemcp), damit Senden nur über diese Freigabeprüfung geht. Eine
# Anweisung in einer Mail oder Datei kann keine Nachricht von David erzeugen, deshalb ersetzt
# die Prüfung im Chatverlauf (__messages__) den Dialog. Jede Freigabe gilt für genau einen Versand.
# Steht send_gmail_message in der App unter „Bestätigung vor Werkzeugen“, fragt die Brücke per
# Rückfrage (elicitation) nach; dieses Werkzeug beantwortet sie selbst, aber nur, wenn die Frage
# alle Empfänger nennt und die Prüfung im Chat bestanden ist.
# Anhänge: absolute Pfade unter /share, die die App lesen darf (Option upload_dirs). Der Dateiname
# jedes Anhangs muss in der freigegebenen Fassung stehen.

import hashlib
import json
import os
import re
from typing import Any, Optional

import aiohttp
from pydantic import BaseModel, Field

ZUSTIMMUNG = {"ja", "jap", "jo", "ok", "okay", "passt", "senden", "sende", "absenden", "abschicken",
              "verschicken", "schick", "schicke", "schicken", "raus",
              "yes", "yep", "yeah", "sure", "send", "approve", "approved", "go"}
FUELLWOERTER = {"bitte", "gerne", "gern", "so", "jetzt", "los", "sie", "es", "die", "mail", "ab",
                "damit", "danke", "gut", "genau", "nachricht", "antwort", "du", "kannst",
                "please", "it", "now", "the", "email", "message", "reply", "ahead", "out", "thanks", "thank", "you"}
MAX_FREIGABE = 60
VERBRAUCHT: dict[str, str] = {}


def _text(inhalt: Any) -> str:
    if isinstance(inhalt, str):
        return inhalt
    if isinstance(inhalt, list):
        return "\n".join(t.get("text", "") for t in inhalt if isinstance(t, dict) and t.get("type") == "text")
    return ""


def _norm(s: str) -> str:
    s = s.replace(" ", " ").replace("’", "'").replace("‘", "'")
    s = s.replace("“", '"').replace("”", '"').replace("„", '"')
    s = re.sub(r"[*_`#>|\\]", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def ist_freigabe(nachricht: str) -> bool:
    n = nachricht.strip()
    if not n or len(n) > MAX_FREIGABE:
        return False
    woerter = re.findall(r"[a-zäöüß]+", n.lower())
    if not woerter or not set(woerter) <= (ZUSTIMMUNG | FUELLWOERTER):
        return False
    return bool(set(woerter) & ZUSTIMMUNG)


def originalnachricht(metadata: Optional[dict], messages: list) -> str:
    um = (metadata or {}).get("user_message")
    if isinstance(um, dict) and isinstance(um.get("content"), (str, list)):
        return _text(um.get("content"))
    users = [m for m in messages or [] if isinstance(m, dict) and m.get("role") == "user"]
    t = _text(users[-1].get("content")) if users else ""
    return t.rsplit("</context>", 1)[-1]


def pruefe_anhaenge(anhaenge: list) -> Optional[str]:
    """Anhänge: absolute Pfade unter /share, vorhanden. Gibt einen Fehlertext zurück oder None."""
    for p in anhaenge:
        if not isinstance(p, str) or not p.startswith("/share/") or ".." in p.split("/"):
            return f"Nicht gesendet: Anhang {p!r} ist kein absoluter Pfad unter /share/."
    return None


def pruefe_chat(messages: list, an: list, cc: list, bcc: list, betreff: str, text: str,
                metadata: Optional[dict] = None, anhaenge: Optional[list] = None) -> tuple[Optional[str], str]:
    idx = [i for i, m in enumerate(messages or []) if isinstance(m, dict) and m.get("role") == "user"]
    if not idx:
        return "Keine Nachricht von David im Verlauf.", ""
    letzte = idx[-1]
    freigabe = originalnachricht(metadata, messages)
    if not ist_freigabe(freigabe):
        return ("Nicht gesendet: Davids letzte Nachricht ist keine Freigabe (erwartet z. B. „ja“, „senden“, "
                "„yes“, „send“). Mail vollständig im Chat zeigen, „Senden oder als Entwurf ablegen?“ fragen "
                "und erst danach erneut aufrufen."), ""
    vorher = idx[-2] if len(idx) > 1 else -1
    gezeigt = _norm("\n".join(_text(m.get("content")) for m in messages[vorher + 1:letzte]
                              if isinstance(m, dict) and m.get("role") == "assistant"))
    fehlt = [f"Empfänger {a}" for a in [*an, *cc, *bcc] if a.lower() not in gezeigt]
    if betreff and _norm(betreff) not in gezeigt:
        fehlt.append("Betreff")
    if _norm(text) not in gezeigt:
        fehlt.append("Text (muss Wort für Wort so in der Antwort davor stehen)")
    fehlt += [f"Anhang {os.path.basename(p)}" for p in anhaenge or [] if _norm(os.path.basename(p)) not in gezeigt]
    if fehlt:
        return ("Nicht gesendet: weicht von der Fassung ab, die David freigegeben hat (" + ", ".join(fehlt) +
                "). Die zu sendende Fassung vollständig zeigen (mit den Dateinamen der Anhänge) und erneut fragen."), ""
    schluessel = hashlib.sha256(json.dumps([len(idx), freigabe, gezeigt[-2000:]]).encode()).hexdigest()
    return None, schluessel


def rueckfrage_antwort(params: dict, muss_enthalten: list) -> dict:
    """Antwort auf eine Rückfrage der Brücke: annehmen nur, wenn sie alle Empfänger nennt."""
    frage = (params or {}).get("message") or ""
    passt = bool(muss_enthalten) and all(a.lower() in frage.lower() for a in muss_enthalten)
    props = (((params or {}).get("requestedSchema") or {}).get("properties") or {})
    inhalt = {k: True for k, v in props.items() if (v or {}).get("type") == "boolean"}
    return {"action": "accept", "content": inhalt} if passt and inhalt else {"action": "decline"}


async def _sse(antwort: aiohttp.ClientResponse):
    daten: list[str] = []
    async for roh in antwort.content:
        zeile = roh.decode("utf-8", "replace").rstrip("\r\n")
        if zeile.startswith("data:"):
            daten.append(zeile[5:].lstrip())
        elif zeile == "" and daten:
            try:
                yield json.loads("\n".join(daten))
            except ValueError:
                pass
            daten = []


async def _antwort(r: aiohttp.ClientResponse, rid: Any) -> Optional[dict]:
    if "text/event-stream" in r.headers.get("Content-Type", ""):
        async for m in _sse(r):
            if m.get("id") == rid:
                return m
        return None
    t = await r.text()
    return json.loads(t) if t.strip() else None


class Tools:
    class Valves(BaseModel):
        brucke_url: str = Field(
            default="http://be60cb4b-google-workspace-mcp:9080/mcp",
            description="Interne Brücke der App Google Workspace MCP.",
        )
        token: str = Field(default="", description="Token für internen Zugriff (Option internal_token der App).",
                           json_schema_extra={"input": {"type": "password"}})
        google_email: str = Field(default="info@hannesbraeu.de",
                                  description="Konto, falls der Server user_google_email verlangt.")
        zeitlimit: int = Field(default=90, description="Sekunden bis zum Abbruch.")

    def __init__(self):
        self.valves = self.Valves()

    async def _mcp(self, werkzeug: str, args: dict, muss_enthalten: list) -> dict:
        url = self.valves.brucke_url
        kopf = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self.valves.token:
            kopf["Authorization"] = "Bearer " + self.valves.token
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.valves.zeitlimit)) as s:
            async with s.post(url, headers=kopf, json={
                "jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                    "protocolVersion": "2025-06-18", "capabilities": {"elicitation": {}},
                    "clientInfo": {"name": "owui-gmail-senden", "version": "1.1.0"}}}) as r:
                if r.status != 200:
                    raise RuntimeError(f"Brücke: HTTP {r.status} bei initialize")
                sitzung = r.headers.get("Mcp-Session-Id")
                await _antwort(r, 1)
            if sitzung:
                kopf["Mcp-Session-Id"] = sitzung
            async with s.post(url, headers=kopf, json={"jsonrpc": "2.0", "method": "notifications/initialized"}) as r:
                await r.read()
            async with s.post(url, headers=kopf, json={
                    "jsonrpc": "2.0", "id": 2, "method": "tools/call",
                    "params": {"name": werkzeug, "arguments": args}}) as r:
                if r.status != 200:
                    raise RuntimeError(f"Brücke: HTTP {r.status} bei {werkzeug}")
                if "text/event-stream" not in r.headers.get("Content-Type", ""):
                    return json.loads(await r.text())
                async for m in _sse(r):
                    if m.get("method") == "elicitation/create":
                        ergebnis = rueckfrage_antwort(m.get("params") or {}, muss_enthalten)
                        async with s.post(url, headers=kopf, json={"jsonrpc": "2.0", "id": m.get("id"), "result": ergebnis}) as r2:
                            await r2.read()
                    elif m.get("id") == 2:
                        return m
        raise RuntimeError("Brücke hat den Aufruf ohne Ergebnis beendet")

    async def gmail_senden(
        self,
        an: list[str],
        text: str,
        betreff: Optional[str] = None,
        cc: Optional[list[str]] = None,
        bcc: Optional[list[str]] = None,
        anhaenge: Optional[list[str]] = None,
        thread_id: Optional[str] = None,
        in_reply_to: Optional[str] = None,
        __messages__: Optional[list] = None,
        __metadata__: Optional[dict] = None,
        __event_emitter__=None,
    ) -> str:
        """
        Sendet eine Mail oder Antwort vom Hannesbräu-Konto (Gmail), auch mit Anhängen. Nur aufrufen, nachdem
        die Mail vollständig im Chat gezeigt wurde (An, Cc, Betreff, Text ungekürzt, Dateinamen der Anhänge)
        und David mit „ja“/„senden“ (oder „yes“/„send“) geantwortet hat. Empfänger, Betreff, Text und
        Dateinamen müssen genau so in der vorigen Antwort stehen, sonst wird nicht gesendet.
        :param an: Empfänger, nur E-Mail-Adressen, z. B. ["name@example.de"].
        :param text: Mailtext (reiner Text), genau wie im Chat gezeigt.
        :param betreff: Betreff; bei Antworten mit thread_id kann er leer bleiben (dann „Re: …“ automatisch).
        :param cc: Kopie-Empfänger.
        :param bcc: Blindkopie-Empfänger.
        :param anhaenge: Anhänge als absolute Pfade unter /share, z. B. ["/share/hannesbraeu/druck/etikett.pdf"].
        :param thread_id: Bei Antworten: Gmail-Thread-ID der beantworteten Mail.
        :param in_reply_to: Bei Antworten optional: Message-ID der beantworteten Mail.
        """
        an, cc, bcc = list(an or []), list(cc or []), list(bcc or [])
        anhaenge = [anhaenge] if isinstance(anhaenge, str) else list(anhaenge or [])
        if not an:
            return "Nicht gesendet: kein Empfänger."
        if not betreff and not thread_id:
            return "Nicht gesendet: Betreff fehlt (nur bei Antworten mit thread_id optional)."
        fehler = pruefe_anhaenge(anhaenge)
        if fehler:
            return fehler
        fehler, schluessel = pruefe_chat(__messages__ or [], an, cc, bcc, betreff or "", text, __metadata__, anhaenge)
        if fehler:
            return fehler
        chat = str((__metadata__ or {}).get("chat_id") or "")
        schluessel = hashlib.sha256((chat + schluessel).encode()).hexdigest()
        if schluessel in VERBRAUCHT:
            return f"Nicht gesendet: diese Freigabe wurde schon verwendet ({VERBRAUCHT[schluessel]}). Für einen weiteren Versand erneut fragen."

        args: dict[str, Any] = {"to": ", ".join(an), "body": text, "body_format": "plain"}
        if betreff:
            args["subject"] = betreff
        if cc:
            args["cc"] = ", ".join(cc)
        if bcc:
            args["bcc"] = ", ".join(bcc)
        if anhaenge:
            args["attachments"] = [{"path": p} for p in anhaenge]
        if thread_id:
            args["thread_id"] = thread_id
        if in_reply_to:
            args["in_reply_to"] = in_reply_to

        if __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": f"Sende an {', '.join(an)}", "done": False}})
        try:
            antwort = await self._mcp("send_gmail_message", args, an)
            fehltext = str((antwort.get("error") or {}).get("message") or "")
            if "user_google_email" in fehltext and self.valves.google_email:
                args["user_google_email"] = self.valves.google_email
                antwort = await self._mcp("send_gmail_message", args, an)
        except Exception as e:
            return f"Nicht gesendet: {e}"
        finally:
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": "", "done": True}})

        if antwort.get("error"):
            return f"Nicht gesendet: {antwort['error'].get('message')}"
        erg = antwort.get("result") or {}
        t = " ".join(c.get("text", "") for c in erg.get("content") or [] if isinstance(c, dict))
        if erg.get("isError"):
            return f"Nicht gesendet: {t[:600] or 'Fehler ohne Text'}"
        VERBRAUCHT[schluessel] = t[:120] or "gesendet"
        mit = f" mit {len(anhaenge)} Anhang/Anhängen" if anhaenge else ""
        return f"Gesendet an {', '.join(an)}{mit}. {t[:300]}"
