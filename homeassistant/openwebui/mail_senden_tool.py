"""
title: Mail senden approval
author: David
version: 1.7.1
description: Sendet eine Mail oder Antwort, auch mit Anhängen, von Davids mailbox.org-Adressen (smtp-mcp, mailbox.org MCP) oder vom Hannesbräu-Konto (Gmail, Google Workspace MCP; Absender info@hannesbraeu.de), nur nach Freigabe im Chat: Davids letzte Nachricht muss „ja“, „senden“, „yes“ oder „send“ sein, und Absender, Empfänger, Betreff, Text und die Dateinamen der Anhänge müssen genau so in der Antwort davor stehen. Kein Dialog. Absender bei Antworten automatisch: die Adresse, an die die Mail ging; bei neuen Mails die im Entwurf gezeigte „Von:“-Adresse, sonst die Standardadresse. Räumt passende Entwürfe danach in den Papierkorb; verworfene Entwürfe mit entwurf_verwerfen (bei mehreren mit gleichem Betreff über die UID).
"""

# Gmail (seit 1.7.0, ersetzt „Gmail senden approval“): Ist der Absender die Gmail-Adresse aus den Ventilen
# (gmail_absender), geht der Versand über send_gmail_message der App Google Workspace MCP (Brücke
# gmail_url, Token gmail_token), nur für Modelle, deren ID mit einem Eintrag aus gmail_modelle beginnt.
# Die Brücke fragt dort vor dem Versand nach („Bestätigung vor Werkzeugen“); beantwortet wie bei smtp-mcp.
# Anhänge: absolute Pfade unter /share. Gmail liest sie selbst (Option upload_dirs der App); smtp-mcp
# nur aus seinem Ordner mbox/outbox (Ventil mbox_outbox), dorthin muss die Datei vorher kopiert sein.
# Tokens: Sind die Ventile token bzw. gmail_token leer, nimmt das Werkzeug den Bearer-Schlüssel der
# Werkzeug-Server-Verbindung in Open WebUI mit derselben URL (Administration → Werkzeug-Server). So wird
# jedes Token nur an einer Stelle gepflegt; es verlässt Open WebUI nicht und wird nie ausgegeben.
# Ersetzt für die Modelle das MCP-Werkzeug mboxsend. smtp-mcp fragt vor jedem Versand per
# Rückfrage (elicitation) nach; dieses Werkzeug beantwortet sie selbst, aber erst, nachdem es im
# Chatverlauf (__messages__) geprüft hat, dass David den gezeigten Text freigegeben hat. Eine
# Anweisung in einer Mail oder Datei kann keine Nachricht von David erzeugen, deshalb ersetzt diese
# Prüfung den Dialog. Jede Freigabe gilt für genau einen Versand.
# Absender: bei Antworten fragt das Werkzeug imap-mcp (reply_sender), an welche der eingetragenen
# Absenderadressen die beantwortete Mail ging, und sendet von dort. Bei neuen Mails gilt die Adresse
# aus der ersten „Von:“-Zeile der freigegebenen Fassung, ohne sie die erste eingetragene Adresse. Die
# Adresse muss wie Empfänger und Text in der gezeigten Fassung stehen („Von: …“); ob sie eine von
# Davids Absenderadressen ist, prüft smtp-mcp (sonst kein Versand).
# Entwürfe: nach dem Senden werden Entwürfe mit genau diesem Betreff und diesen Empfängern aus dem
# Entwürfe-Ordner in den Papierkorb verschoben (wiederherstellbar, nie gelöscht). entwurf_verwerfen
# verschiebt genau einen Entwurf; passen mehrere, nennt es deren UIDs und verschiebt erst mit uid.
# Verschieben und Löschen über mbox (move_messages, delete_messages) fragen per Rückfrage nach, die
# Open WebUI nicht anzeigt; die Brücke lehnt sie dann ab. Dieses Werkzeug beantwortet die Rückfrage selbst.

import hashlib
import json
import os
import re
from typing import Any, Optional

import aiohttp
from pydantic import BaseModel, Field

# Wörter, aus denen eine Freigabe bestehen darf; mindestens eines aus ZUSTIMMUNG muss vorkommen.
ZUSTIMMUNG = {"ja", "jap", "jo", "ok", "okay", "passt", "senden", "sende", "absenden", "abschicken",
              "verschicken", "schick", "schicke", "schicken", "raus",
              "yes", "yep", "yeah", "sure", "send", "approve", "approved", "go"}
FUELLWOERTER = {"bitte", "gerne", "gern", "so", "jetzt", "los", "sie", "es", "die", "mail", "ab",
                "damit", "danke", "gut", "genau", "nachricht", "antwort", "du", "kannst",
                "please", "it", "now", "the", "email", "message", "reply", "ahead", "out", "thanks", "thank", "you"}
VERWERFEN_RE = re.compile(r"verw[ie]rf|lösch|loesch|wegwerf|weg damit|entsorg|papierkorb|discard|delete|trash|bin it", re.I)
MAX_ENTWUERFE = 5          # höchstens so viele Entwürfe je Aufruf verschieben
MAX_FREIGABE = 60          # Zeichen; längere Nachrichten sind keine reine Freigabe
VERBRAUCHT: dict[str, str] = {}   # Freigabe-Schlüssel -> Message-ID (nur im Speicher)


def _text(inhalt: Any) -> str:
    """Inhalt einer Chat-Nachricht als Text (String oder Liste von Teilen)."""
    if isinstance(inhalt, str):
        return inhalt
    if isinstance(inhalt, list):
        return "\n".join(t.get("text", "") for t in inhalt if isinstance(t, dict) and t.get("type") == "text")
    return ""


def _norm(s: str) -> str:
    """Für den Vergleich: Markdown-Zeichen weg, typografische Zeichen vereinheitlichen, Leerraum zu einem Leerzeichen."""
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
    """Davids letzte Nachricht so, wie er sie getippt hat. Open WebUI setzt Wissen (RAG) und
    Filter-Zusätze vor bzw. hinter die Nachricht in __messages__; das Original steht in
    __metadata__["user_message"] (vom Browser, nicht vom Modell). Ohne Metadaten: Text nach dem
    letzten </context>."""
    um = (metadata or {}).get("user_message")
    if isinstance(um, dict) and isinstance(um.get("content"), (str, list)):
        return _text(um.get("content"))
    users = [m for m in messages or [] if isinstance(m, dict) and m.get("role") == "user"]
    t = _text(users[-1].get("content")) if users else ""
    return t.rsplit("</context>", 1)[-1]


# Kopfzeile „Von: …“ (auch **Von:**, - Von:, | Von |), nicht in zitierten Zeilen („> Von: …“)
VON_RE = re.compile(r"^[ \t]*(?:[*_#|\-][ \t*_|]*)?(?:von|from)[*_ \t]*[:|][^\n@]*?"
                    r"([A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)", re.I | re.M)


def gezeigte_fassung(messages: list) -> str:
    """Alle Antworten des Modells zwischen Davids vorletzter und letzter Nachricht (ungeprüft, roh)."""
    idx = [i for i, m in enumerate(messages or []) if isinstance(m, dict) and m.get("role") == "user"]
    if not idx:
        return ""
    vorher = idx[-2] if len(idx) > 1 else -1
    return "\n".join(_text(m.get("content")) for m in messages[vorher + 1:idx[-1]]
                     if isinstance(m, dict) and m.get("role") == "assistant")


def gezeigter_absender(messages: list) -> str:
    """Adresse aus der ersten „Von:“/„From:“-Zeile der gezeigten Fassung, sonst leer."""
    m = VON_RE.search(gezeigte_fassung(messages))
    return m.group(1).lower() if m else ""


def pruefe_chat(messages: list, an: list, cc: list, bcc: list, betreff: str, text: str,
                metadata: Optional[dict] = None, absender: str = "",
                anhaenge: Optional[list] = None) -> tuple[Optional[str], str]:
    """(Fehler oder None, Schlüssel der Freigabe). Letzte Nachricht von David = Freigabe,
    alle Antworten des Modells seit der Nachricht davor = gezeigte Fassung."""
    idx = [i for i, m in enumerate(messages or []) if isinstance(m, dict) and m.get("role") == "user"]
    if not idx:
        return "Keine Nachricht von David im Verlauf.", ""
    letzte = idx[-1]
    freigabe = originalnachricht(metadata, messages)
    if not ist_freigabe(freigabe):
        return ("Nicht gesendet: Davids letzte Nachricht ist keine Freigabe (erwartet z. B. „ja“, „senden“, "
                "„yes“, „send“). Mail vollständig im Chat zeigen, „Senden?“ fragen und erst danach erneut aufrufen."), ""
    vorher = idx[-2] if len(idx) > 1 else -1
    gezeigt = _norm("\n".join(_text(m.get("content")) for m in messages[vorher + 1:letzte]
                              if isinstance(m, dict) and m.get("role") == "assistant"))
    fehlt = [f"Empfänger {a}" for a in [*an, *cc, *bcc] if a.lower() not in gezeigt]
    if absender and absender.lower() not in gezeigt:
        fehlt.append(f"Absender {absender} (als „Von: {absender}“ zeigen)")
    if _norm(betreff) not in gezeigt:
        fehlt.append("Betreff")
    if _norm(text) not in gezeigt:
        fehlt.append("Text (muss Wort für Wort so in der Antwort davor stehen)")
    fehlt += [f"Anhang {os.path.basename(a)}" for a in anhaenge or [] if _norm(os.path.basename(a)) not in gezeigt]
    if fehlt:
        return ("Nicht gesendet: weicht von der Fassung ab, die David freigegeben hat (" + ", ".join(fehlt) +
                "). Die zu sendende Fassung vollständig zeigen (mit den Dateinamen der Anhänge) und erneut fragen."), ""
    schluessel = hashlib.sha256(json.dumps([len(idx), freigabe, gezeigt[-2000:]]).encode()).hexdigest()
    return None, schluessel


def pruefe_anhaenge(anhaenge: list, gmail: bool, outbox: str) -> Optional[str]:
    """Anhänge: absolute Pfade unter /share; für smtp-mcp zusätzlich direkt im Ordner mbox/outbox."""
    for a in anhaenge:
        if not isinstance(a, str) or not a.startswith("/share/") or ".." in a.split("/"):
            return f"Nicht gesendet: Anhang {a!r} ist kein absoluter Pfad unter /share/."
        if not gmail and os.path.dirname(a.rstrip("/")) != outbox.rstrip("/"):
            return (f"Nicht gesendet: Anhang {os.path.basename(a)} liegt nicht in {outbox}/. Für mailbox.org die Datei "
                    f"zuerst dorthin kopieren (neuer Name, nichts überschreiben) und den Pfad dort angeben.")
    return None


def token_aus_verbindung(request: Any, url: str) -> str:
    """Bearer-Schlüssel der Werkzeug-Server-Verbindung mit dieser URL (leer, wenn keine passt)."""
    try:
        verbindungen = request.app.state.config.TOOL_SERVER_CONNECTIONS or []
    except Exception:
        return ""
    ziel = (url or "").rstrip("/")
    for c in verbindungen:
        if isinstance(c, dict) and (c.get("url") or "").rstrip("/") == ziel and c.get("auth_type", "bearer") == "bearer":
            return str(c.get("key") or "")
    return ""


def _ergebnis(antwort: dict) -> tuple[Optional[dict], str]:
    """(structuredContent oder None, Fehlertext) aus einer tools/call-Antwort."""
    if antwort.get("error"):
        return None, str(antwort["error"].get("message"))
    erg = antwort.get("result") or {}
    sc = erg.get("structuredContent")
    text = " ".join(c.get("text", "") for c in erg.get("content") or [] if isinstance(c, dict))
    if erg.get("isError") or not isinstance(sc, dict):
        return None, text[:600] or "keine Antwort"
    return sc, ""


async def _sse(antwort: aiohttp.ClientResponse):
    """JSON-RPC-Nachrichten aus einem SSE-Stream."""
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
            default="http://be60cb4b-mailbox-org-mcp:9082/mcp",
            description="Interne SMTP-Brücke der App mailbox.org MCP (Port 9082 = smtp).",
        )
        imap_url: str = Field(
            default="http://be60cb4b-mailbox-org-mcp:9081/mcp",
            description="Interne Mail-Brücke (Port 9081 = imap), zum Aufräumen von Entwürfen. Leer = aus.",
        )
        token: str = Field(default="", description="Token für internen Zugriff (Option internal_token der App).",
                           json_schema_extra={"input": {"type": "password"}})
        zeitlimit: int = Field(default=90, description="Sekunden bis zum Abbruch.")
        mbox_outbox: str = Field(default="/share/mbox/outbox",
                                 description="Ordner, aus dem smtp-mcp Anhänge liest (SMTP_ATTACHMENT_DIR der App mailbox.org MCP).")
        gmail_url: str = Field(default="http://be60cb4b-google-workspace-mcp:9080/mcp",
                               description="Interne Brücke der App Google Workspace MCP. Leer = kein Gmail.")
        gmail_token: str = Field(default="", description="Token für internen Zugriff der App Google Workspace MCP.",
                                 json_schema_extra={"input": {"type": "password"}})
        gmail_absender: str = Field(default="info@hannesbraeu.de",
                                    description="Absender, der über Gmail statt mailbox.org gesendet wird.")
        gmail_modelle: str = Field(default="hb-",
                                   description="Nur Modelle, deren ID mit einem dieser Anfänge beginnt (kommagetrennt), dürfen über Gmail senden.")

    def __init__(self):
        self.valves = self.Valves()

    async def _mcp(self, url: str, werkzeug: str, args: dict, muss_enthalten: list, token: Optional[str] = None) -> dict:
        """Ein Werkzeug über die Brücke aufrufen. Eine Rückfrage wird nur angenommen, wenn ihr Text
        alle Werte aus muss_enthalten nennt (Empfänger bzw. Quell- und Zielordner)."""
        kopf = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        token = self.valves.token if token is None else token
        token = token or token_aus_verbindung(getattr(self, "_anfrage", None), url)
        if token:
            kopf["Authorization"] = "Bearer " + token
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.valves.zeitlimit)) as s:
            async with s.post(url, headers=kopf, json={
                "jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                    "protocolVersion": "2025-06-18", "capabilities": {"elicitation": {}},
                    "clientInfo": {"name": "owui-mail-senden", "version": "1.0.0"}}}) as r:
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
                        p = m.get("params") or {}
                        frage = p.get("message") or ""
                        # Nur die Rückfrage zu genau diesem Auftrag annehmen
                        passt = bool(muss_enthalten) and all(a.lower() in frage.lower() for a in muss_enthalten)
                        props = ((p.get("requestedSchema") or {}).get("properties") or {})
                        inhalt = {k: True for k, v in props.items() if (v or {}).get("type") == "boolean"}
                        ergebnis = {"action": "accept", "content": inhalt} if passt and inhalt else {"action": "decline"}
                        async with s.post(url, headers=kopf, json={"jsonrpc": "2.0", "id": m.get("id"), "result": ergebnis}) as r2:
                            await r2.read()
                    elif m.get("id") == 2:
                        return m
        raise RuntimeError("Brücke hat den Aufruf ohne Ergebnis beendet")

    async def _gmail(self, schluessel: str, an: list, cc: list, bcc: list, betreff: str, text: str, anhaenge: list,
                     in_reply_to: Optional[str], thread_id: Optional[str], __event_emitter__=None) -> str:
        """Versand über send_gmail_message (Google Workspace MCP); Prüfung im Chat ist schon bestanden."""
        args: dict[str, Any] = {"to": ", ".join(an), "subject": betreff, "body": text, "body_format": "plain"}
        if cc:
            args["cc"] = ", ".join(cc)
        if bcc:
            args["bcc"] = ", ".join(bcc)
        if anhaenge:
            args["attachments"] = [{"path": a} for a in anhaenge]
        if thread_id:
            args["thread_id"] = thread_id
        if in_reply_to:
            args["in_reply_to"] = in_reply_to
        if __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": f"Sende über Gmail an {', '.join(an)}", "done": False}})
        try:
            antwort = await self._mcp(self.valves.gmail_url, "send_gmail_message", args, [*an, *cc, *bcc], self.valves.gmail_token)
            if "user_google_email" in str((antwort.get("error") or {}).get("message") or ""):
                args["user_google_email"] = self.valves.gmail_absender
                antwort = await self._mcp(self.valves.gmail_url, "send_gmail_message", args, [*an, *cc, *bcc], self.valves.gmail_token)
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
        return f"Gesendet von {self.valves.gmail_absender} (Gmail) an {', '.join(an)}{mit}. {t[:300]}"

    async def _absender(self, in_reply_to: Optional[str]) -> str:
        """Absender laut imap-mcp (reply_sender): bei Antworten die eingetragene Adresse, an die die Mail
        ging, sonst der Standard. Ohne Mail-Brücke oder ältere App: leer (smtp-mcp nimmt SMTP_FROM)."""
        if not self.valves.imap_url:
            return ""
        try:
            a = await self._mcp(self.valves.imap_url, "reply_sender", {"in_reply_to": in_reply_to} if in_reply_to else {}, [])
        except Exception:
            return ""
        sc, _ = _ergebnis(a)
        return str((sc or {}).get("from") or "").strip().lower()

    async def _ordner(self) -> tuple[str, str]:
        """(Entwürfe, Papierkorb) laut Server (special-use), sonst Drafts/Trash."""
        a = await self._mcp(self.valves.imap_url, "list_mailboxes", {}, [])
        sc, _ = _ergebnis(a)
        entwuerfe, papierkorb = "Drafts", "Trash"
        for b in (sc or {}).get("mailboxes") or []:
            su = (b.get("specialUse") or "").lower()
            if su == "\\drafts":
                entwuerfe = b.get("path") or entwuerfe
            elif su == "\\trash":
                papierkorb = b.get("path") or papierkorb
        return entwuerfe, papierkorb

    async def _entwuerfe_finden(self, an: list, betreff: str) -> tuple[str, str, list, str]:
        """(Entwürfe-Ordner, Papierkorb, Entwürfe mit genau diesem Betreff und allen Empfängern, Fehler)."""
        entwuerfe, papierkorb = await self._ordner()
        args = {"mailbox": entwuerfe, "subject": betreff[:200], "limit": 20}
        if an:
            args["to"] = an[0]
        a = await self._mcp(self.valves.imap_url, "list_messages", args, [])
        sc, fehler = _ergebnis(a)
        if sc is None:
            return entwuerfe, papierkorb, [], fehler
        treffer = [m for m in sc.get("messages") or []
                   if isinstance(m.get("uid"), int)
                   and (m.get("subject") or "").strip().lower() == betreff.strip().lower()
                   and all(x.lower() in (m.get("to") or "").lower() for x in an)]
        return entwuerfe, papierkorb, treffer, ""

    async def _verschieben(self, uids: list, entwuerfe: str, papierkorb: str) -> str:
        a = await self._mcp(self.valves.imap_url, "move_messages",
                            {"uids": uids, "mailbox": entwuerfe, "destination": papierkorb}, [entwuerfe, papierkorb])
        sc, fehler = _ergebnis(a)
        if sc is None:
            return f"Entwurf nicht verschoben: {fehler}"
        return f"{len(uids)} Entwurf/Entwürfe in den Papierkorb ({papierkorb}) verschoben (UID {', '.join(map(str, uids))})."

    async def _entwuerfe_wegraeumen(self, an: list, betreff: str) -> str:
        """Nach dem Senden: Entwürfe mit genau diesem Betreff und allen Empfängern in den Papierkorb."""
        if not self.valves.imap_url or not an or not betreff.strip():
            return ""
        entwuerfe, papierkorb, treffer, fehler = await self._entwuerfe_finden(an, betreff)
        if fehler:
            return f"Entwürfe nicht geprüft: {fehler}"
        if not treffer:
            return "Kein passender Entwurf im Ordner Entwürfe."
        return await self._verschieben([m["uid"] for m in treffer][:MAX_ENTWUERFE], entwuerfe, papierkorb)

    async def entwurf_verwerfen(
        self,
        betreff: str,
        an: Optional[list[str]] = None,
        uid: Optional[int] = None,
        __messages__: Optional[list] = None,
        __metadata__: Optional[dict] = None,
        __request__=None,
    ) -> str:
        """
        Verschiebt genau einen verworfenen Mail-Entwurf aus dem Ordner Entwürfe in den Papierkorb (wiederherstellbar).
        Nur aufrufen, wenn David den Entwurf verwerfen oder löschen will. Dafür nie move_messages oder delete_messages
        von mbox nehmen: deren Rückfrage zeigt Open WebUI nicht an, sie werden immer abgelehnt.
        Trifft nur Entwürfe mit genau diesem Betreff (und diesen Empfängern, falls angegeben). Passen mehrere,
        verschiebt es nichts und nennt deren UIDs; dann mit uid genau den gewünschten wählen (UIDs auch aus
        list_messages im Ordner Entwürfe). Nach mail_senden ist das nicht nötig, das räumt selbst auf.
        :param betreff: Betreff des Entwurfs, genau wie gespeichert (bei Antworten mit „Re: “).
        :param an: Empfänger des Entwurfs, z. B. ["name@example.de"]; optional, grenzt die Treffer ein.
        :param uid: UID des Entwurfs im Ordner Entwürfe, wenn mehrere denselben Betreff haben.
        """
        self._anfrage = __request__
        nachricht = originalnachricht(__metadata__, __messages__ or [])
        if not VERWERFEN_RE.search(nachricht or ""):
            return "Nicht verschoben: David hat in seiner letzten Nachricht nicht gesagt, dass der Entwurf weg soll (z. B. „verwerfen“, „löschen“)."
        if not self.valves.imap_url or not (betreff or "").strip():
            return "Nicht verschoben: Betreff fehlt oder die Mail-Brücke ist nicht eingetragen."
        try:
            entwuerfe, papierkorb, treffer, fehler = await self._entwuerfe_finden(list(an or []), betreff)
            if fehler:
                return f"Nicht verschoben: Entwürfe nicht lesbar: {fehler}"
            if uid is not None:
                treffer = [m for m in treffer if m["uid"] == uid]
                if not treffer:
                    return f"Nicht verschoben: kein Entwurf mit UID {uid} und genau diesem Betreff im Ordner {entwuerfe}."
            if not treffer:
                return "Kein passender Entwurf im Ordner Entwürfe."
            if len(treffer) > 1:
                liste = "; ".join(f"UID {m['uid']}: an {m.get('to') or '?'}, {m.get('date') or 'ohne Datum'}" for m in treffer)
                return (f"Nicht verschoben: {len(treffer)} Entwürfe haben diesen Betreff ({liste}). "
                        "David fragen, welcher weg soll, dann mit uid erneut aufrufen.")
            return await self._verschieben([treffer[0]["uid"]], entwuerfe, papierkorb)
        except Exception as e:
            return f"Nicht verschoben: {e}"

    async def mail_senden(
        self,
        an: list[str],
        betreff: str,
        text: str,
        cc: Optional[list[str]] = None,
        bcc: Optional[list[str]] = None,
        in_reply_to: Optional[str] = None,
        references: Optional[list[str]] = None,
        absender: Optional[str] = None,
        anhaenge: Optional[list[str]] = None,
        thread_id: Optional[str] = None,
        __messages__: Optional[list] = None,
        __metadata__: Optional[dict] = None,
        __model__: Optional[dict] = None,
        __event_emitter__=None,
        __request__=None,
    ) -> str:
        """
        Sendet eine Mail oder Antwort, auch mit Anhängen, von Davids mailbox.org-Adresse oder (nur Hannesbräu-Modelle)
        vom Hannesbräu-Konto info@hannesbraeu.de über Gmail. Nur aufrufen, nachdem die Mail vollständig im Chat
        gezeigt (Von, An, Cc, Betreff, Text, Dateinamen der Anhänge) und David mit „ja“/„senden“ (oder „yes“/„send“)
        geantwortet hat. Absender, Empfänger, Betreff, Text und Dateinamen müssen genau so in der vorigen Antwort
        stehen, sonst wird nicht gesendet. Absender als „Von:“ zeigen: bei Antworten den aus reply_sender (mbox, mit
        in_reply_to); bei neuen Mails gilt die gezeigte „Von:“-Adresse, sonst die Standardadresse. „Von:
        info@hannesbraeu.de“ sendet über Gmail.
        :param an: Empfänger, nur E-Mail-Adressen, z. B. ["name@example.de"].
        :param betreff: Betreff, bei Antworten mit „Re: “.
        :param text: Mailtext (reiner Text), genau wie im Chat gezeigt.
        :param cc: Kopie-Empfänger.
        :param bcc: Blindkopie-Empfänger.
        :param in_reply_to: Bei Antworten: Message-ID der beantworteten Mail aus get_message.
        :param references: Bei Antworten: References-Liste der beantworteten Mail aus get_message.
        :param absender: Nur bei Antworten, wenn David ausdrücklich eine andere seiner Adressen will; sonst leer lassen.
        :param anhaenge: Anhänge als absolute Pfade unter /share. mailbox.org: nur aus /share/mbox/outbox/ (vorher dorthin kopieren); Gmail: z. B. /share/hannesbraeu/….
        :param thread_id: Nur Gmail-Antworten: Thread-ID der beantworteten Mail.
        """
        self._anfrage = __request__
        an, cc, bcc = list(an or []), list(cc or []), list(bcc or [])
        if not an:
            return "Nicht gesendet: kein Empfänger."
        absender = (absender or "").strip().lower()
        if not absender and not in_reply_to:
            absender = gezeigter_absender(__messages__ or [])  # neue Mail: wie im freigegebenen Entwurf
        anhaenge = [anhaenge] if isinstance(anhaenge, str) else list(anhaenge or [])
        gmail = bool(self.valves.gmail_url and absender and absender == self.valves.gmail_absender.strip().lower())
        if gmail:
            modell = str((__model__ or {}).get("id") or "")
            erlaubt = [x.strip() for x in self.valves.gmail_modelle.split(",") if x.strip()]
            if not any(modell.startswith(x) for x in erlaubt):
                return f"Nicht gesendet: dieses Modell darf nicht von {absender} senden."
        else:
            absender = absender or await self._absender(in_reply_to)
        fehler = pruefe_anhaenge(anhaenge, gmail, self.valves.mbox_outbox)
        if fehler:
            return fehler
        fehler, schluessel = pruefe_chat(__messages__ or [], an, cc, bcc, betreff, text, __metadata__, absender, anhaenge)
        if fehler:
            return fehler
        chat = str((__metadata__ or {}).get("chat_id") or "")
        schluessel = hashlib.sha256((chat + schluessel).encode()).hexdigest()
        if schluessel in VERBRAUCHT:
            return f"Nicht gesendet: diese Freigabe wurde schon verwendet (Message-ID {VERBRAUCHT[schluessel]}). Für einen weiteren Versand erneut fragen."

        if gmail:
            return await self._gmail(schluessel, an, cc, bcc, betreff, text, anhaenge, in_reply_to, thread_id, __event_emitter__)

        args: dict[str, Any] = {"to": an, "body": text}
        if anhaenge:
            args["attachments"] = [os.path.basename(a) for a in anhaenge]
        if absender:
            args["from"] = absender
        if cc:
            args["cc"] = cc
        if bcc:
            args["bcc"] = bcc
        if in_reply_to:
            werkzeug = "reply_mail"
            args.update({"original_subject": betreff, "subject": betreff, "in_reply_to": in_reply_to})
            if references:
                args["references"] = references
        else:
            werkzeug = "send_mail"
            args["subject"] = betreff

        if __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": f"Sende an {', '.join(an)}", "done": False}})
        try:
            antwort = await self._mcp(self.valves.brucke_url, werkzeug, args, [*an, *cc, *bcc])
        except Exception as e:
            return f"Nicht gesendet: {e}"
        finally:
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": "", "done": True}})

        if antwort.get("error"):
            return f"Nicht gesendet: {antwort['error'].get('message')}"
        erg = antwort.get("result") or {}
        sc = erg.get("structuredContent") or {}
        if erg.get("isError") or not sc:
            t = " ".join(c.get("text", "") for c in erg.get("content") or [] if isinstance(c, dict))
            return f"Nicht gesendet: {t[:600] or 'keine Antwort von smtp-mcp'}"
        VERBRAUCHT[schluessel] = sc.get("message_id", "?")
        if sc.get("already_sent"):
            return f"Nicht erneut gesendet: genau diese Mail ging schon raus (Message-ID {sc.get('message_id')})."
        teile = [f"Gesendet{' von ' + absender if absender else ''} an {', '.join(sc.get('accepted') or an)}",
                 f"Message-ID {sc.get('message_id')}"]
        notiz = str(sc.get("note") or "")
        if "copy was saved to the Sent folder" in notiz:
            teile.append("Kopie in „Gesendet“ abgelegt")
        elif "saving a copy to the Sent folder failed" in notiz:
            teile.append("Kopie in „Gesendet“ fehlgeschlagen: " + notiz.split("failed:", 1)[-1].strip()[:200])
        if sc.get("rejected"):
            teile.append(f"ABGELEHNT vom Server (nicht zugestellt): {', '.join(sc['rejected'])}")
        try:
            aufgeraeumt = await self._entwuerfe_wegraeumen(an, betreff)
        except Exception as e:   # Versand ist erfolgt; Aufräumen darf ihn nie als Fehler melden
            aufgeraeumt = f"Entwürfe nicht geprüft: {e}"
        return "; ".join(teile) + "." + (f" {aufgeraeumt}" if aufgeraeumt else "")
