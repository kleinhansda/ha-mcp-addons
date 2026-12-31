# Änderungen

Neue Versionen von mcp-auth-proxy trägt der Workflow `update.yml` automatisch ein,
nachdem der Selbsttest auf aarch64 und amd64 bestanden ist.

## 1.2.8 (2026-12-31)

- mcp-auth-proxy 2.11.5 → 2.12.0

## 1.2.7 (2026-12-23)

- mcp-auth-proxy 2.11.3 → 2.11.5

## 1.2.6 (2026-12-20)

- mcp-auth-proxy 2.11.1 → 2.11.3

## 1.2.5 (2026-12-08)

- **Neu: Option „Bestätigung vor Werkzeugen“ (`rueckfrage_werkzeuge`), Standard `file_trash`.** Vor dem
  Papierkorb fragt die App über den internen Zugang beim Client nach (in Open WebUI ein Formular im Chat
  mit Pfad) und verschiebt nur nach ausdrücklicher Bestätigung. Ohne Bestätigung oder bei Clients ohne
  Rückfragen bleibt die Datei, wo sie ist. Anlass: Ein Modell hatte in einer Schleife einen Chat-Anhang
  wiederholt in den Papierkorb gelegt. Leer = wie bisher ohne Rückfrage.
- Die Rückfrage nennt jetzt auch Pfad und Ziel des Aufrufs.

## 1.2.4 (2026-12-04)

- `file_trash` auf etwas, das schon im Papierkorb liegt (zweiter Aufruf, etwa nach einer verlorenen Antwort),
  meldet jetzt „Schon erledigt“ mit dem Ort im Papierkorb statt „Nicht gefunden“. Ein Modell hatte den
  Fehler für ein Problem gehalten und den Aufruf wiederholt, bis die Werkzeuge gesperrt wurden.

## 1.2.3 (2026-12-03)

- **Neu: `file_restore`.** Ohne `path` listet es den Papierkorb (neueste zuerst), mit `path` holt es
  einen Eintrag an den alten Ort zurück. Überschreibt nie; mit `destination` geht es auch woanders hin.
  Bisher gab es kein Werkzeug dafür, und ein Modell hat beim Versuch, eine Datei zurückzuholen, mit
  `file_trash` weitere Ordner in den Papierkorb gelegt.
- `file_trash` legt je Aufruf einen eigenen Ordner an und merkt sich den ursprünglichen Pfad. Auf
  einen Pfad im Papierkorb angewandt, verweist die Fehlermeldung jetzt auf `file_restore`.
- Bei der Wurzel `/share` werden die Ordner der Apps direkt darunter nicht mehr als Ganzes verschoben
  oder in den Papierkorb gelegt (`file_move` ohne `copy`, `file_trash`); ihr Inhalt schon.

## 1.2.2 (2026-12-03)

- Gemeinsame Brücke für den internen Zugang: kann vor ausgewählten Werkzeugen eine Bestätigung des Clients
  verlangen (genutzt von Google Workspace MCP für Gmail). Für diese App ändert sich nichts.

## 1.2.1 (2026-12-02)

- mcp-auth-proxy 2.11.0 → 2.11.1

## 1.2.0 (2026-11-27)

- **Kopien sind lesbar:** `file_move` mit `copy` behielt Besitzer und Rechte der Quelle. Eine Kopie
  einer root-Datei mit 600 war deshalb etwa für Open Terminal unlesbar. Kopien gehören jetzt wie neu
  geschriebene Dateien dem Besitzer des Zielordners, mit 664 (Ordner und ausführbare Dateien 775).
  Verschieben ohne `copy` ändert an Besitzer und Rechten weiterhin nichts.

## 1.1.6 (2026-11-19)

- mcp-auth-proxy 2.10.6 → 2.11.0

## 1.1.5 (2026-11-14)

- mcp-auth-proxy 2.10.4 → 2.10.6

## 1.1.4 (2026-11-13)

- mcp-auth-proxy 2.10.2 → 2.10.4

## 1.1.3 (2026-11-11)

- Bau: Versionszeile von `pdftoppm` ohne `head -1`. Unter `pipefail` brach der Bau sonst
  gelegentlich mit SIGPIPE (Exit 141) ab, wenn `head` die Pipe schloss, bevor `pdftoppm` fertig war.

## 1.1.2 (2026-11-07)

- **Brücke (interner Zugriff):** Falsch benannte Argumente werden umbenannt, wenn eindeutig (ein
  Pflichtfeld fehlt, genau ein unbekanntes Feld ist da, z. B. `command` statt `id`), auch in den
  Schritten eines Batches. Das Protokoll nennt die Umbenennung.

## 1.1.1 (2026-11-06)

- **Nachsicht bei Werkzeug-Argumenten (interner Zugriff):** Schickt ein Modell einen Wert im
  falschen Grundtyp (Text statt Liste, "5" statt 5, "true" statt true), passt die Brücke ihn an das
  Schema an, statt mit einem Validierungsfehler abzubrechen. Das Protokoll nennt das Feld.

## 1.1.0 (2026-11-06)

- **Token für den internen Zugriff (`internal_token`, empfohlen):** Gesetzt, verlangt der interne
  Endpunkt `Authorization: Bearer <Token>`. In Open WebUI bei der Verbindung Authentifizierung
  „Bearer“ wählen und das Token eintragen. Schützt vor anderen Apps und Werkzeugen im internen
  Netz, z. B. den Proxy-Funktionen von ha-mcp. Die Dienste selbst sehen das Token nicht.
  Leer = wie bisher ohne Login; das Protokoll weist dann darauf hin.

## 1.0.2 (2026-11-06)

- Startskript: Hinweis auf alte Felder entfernt.

## 1.0.1 (2026-11-06)

- Optionen und Übersetzungen aus dem gemeinsamen Gerüst (`options.yaml`,
  `common/options/blocks.yaml`), Texte vereinheitlicht.

## 1.0.0 (2026-11-06)

- Erste Version. Datei-Server aus ArtCraft ausgelagert und erweitert: 11 Werkzeuge
  (`files_list`, `file_info` mit Metadaten, `file_read_text`, `file_write_text`, `file_edit`,
  `file_search`, `file_move`, `file_trash`, `file_get`/`file_put` in Teilen, `file_preview`).
- Optionen `root`, `read_only`, `protected`, `max_mb`; öffentlicher Zugang mit OIDC und
  interner Zugriff ohne Login wie bei den anderen MCP-Apps.
