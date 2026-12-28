# Änderungen

## 0.14.3.3 (2026-12-28)

- **Bildvorschau im Chat verrutscht beim Scrollen nicht mehr.** Auf dem Touchscreen verschob ein Wisch über
  ein Bild das Bild statt den Chat. Jetzt scrollt der Chat; zum Vergrößern die Datei über „Öffnen“ in der
  Kopfzeile öffnen. Mit der Maus bleibt alles wie bisher.

## 0.14.3.2 (2026-12-27)

- SearXNG (Web-Suche) auf Stand 2026-12-26 (vorher 2026-12-19), [Änderungen](https://github.com/searxng/searxng/compare/d32e8c0b9d34...34c191342322)

## 0.14.3.1 (2026-12-21)

- Anbieterfehler mitten in einer Antwort (Fehler im Stream, HTTP 429/5xx, Verbindungsfehler)
  beenden die Antwort nicht mehr sofort: Der gescheiterte Schritt der Werkzeug-Schleife wird nach
  5 und 20 Sekunden wiederholt, die erledigten Werkzeugschritte bleiben (`ANBIETER_VERSUCHE`,
  Standard 3). Siehe Dokumentation, „Anbieterfehler in langen Antworten“.
- Dokumentation: empfohlene Einstellungen für die Kontextverdichtung.

## 0.14.3 (2026-12-20)

- Open WebUI 0.14.0 → 0.14.3, [Release-Notes](https://github.com/open-webui/open-webui/releases/tag/v0.14.3)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen
- SearXNG (Web-Suche) auf Stand 2026-12-19 (vorher 2026-12-12), [Änderungen](https://github.com/searxng/searxng/compare/24d2ed53d4df...d32e8c0b9d34)

## 0.14.0.2 (2026-12-13)

- SearXNG (Web-Suche) auf Stand 2026-12-12 (vorher 2026-12-06), [Änderungen](https://github.com/searxng/searxng/compare/41017942909e...24d2ed53d4df)

## 0.14.0.1 (2026-12-09)

- SearXNG (Web-Suche) auf Stand 2026-12-06 (vorher 2026-12-01), [Änderungen](https://github.com/searxng/searxng/compare/21ec6283bd87...41017942909e)

## 0.14.0 (2026-12-08)

- Open WebUI 0.13.5 → 0.14.0, [Release-Notes](https://github.com/open-webui/open-webui/releases/tag/v0.14.0)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen

## 0.13.5.3 (2026-12-03)

- **Benachrichtigungen schneller, wenn du nicht da bist.** Open WebUI zählt dich bis 3 Minuten
  nach dem letzten Heartbeat als anwesend und schickt so lange keine Benachrichtigung mit
  Zustellung „Wenn abwesend“. Ein Patch macht die Schwelle über `ABWESEND_NACH_SEKUNDEN`
  (in `extra_env`, mindestens 10) einstellbar; dazu passend `WEBSOCKET_HEARTBEAT_INTERVAL`
  verkürzen. Ohne die Variable bleibt es bei 3 Minuten. Siehe DOCS „Benachrichtigungen, wenn du
  nicht da bist“.

## 0.13.5.2 (2026-12-02)

- SearXNG (Web-Suche) auf Stand 2026-12-01 (vorher 2026-11-23), [Änderungen](https://github.com/searxng/searxng/compare/a7163d091037...21ec6283bd87)

## 0.13.5.1 (2026-12-02)

- **Web-Suche: Wikipedia, Wikidata und OpenStreetMap wieder aktiv.** Seit dem SearXNG-Stand vom
  23.11. laden diese Engines nur mit einer Kontaktangabe (`general.contact_url`), die SearXNG im
  User-Agent mitschickt. Die App setzt dafür die Adresse dieser Instanz (`webui_url`).

## 0.13.5 (2026-12-02)

- Open WebUI 0.13.4 → 0.13.5, [Release-Notes](https://github.com/open-webui/open-webui/releases/tag/v0.13.5)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen
- **Terminals heißen in Open WebUI jetzt „Machines“.** Die App trägt Open Terminal deshalb unter
  `machines.connections` ein (Umgebungsvariable `MACHINE_CONNECTIONS`) und verschiebt alte
  Einträge `terminal_server.*` beim Start. Ohne diese Anpassung hätte die App bei jedem Neustart
  den alten Schlüssel geschrieben, den Open WebUI dann verwirft: Änderungen an Adresse oder
  Schlüssel von Open Terminal wären nicht mehr angekommen.
- Der tägliche Versions-Check scheiterte seit dem 25.11. am Selbsttest, weil die Liste der
  Terminals jetzt unter `/api/v1/machines/` liegt; deshalb kam das Update nicht automatisch.

## 0.13.4.2 (2026-11-23)

- **Web-Suche: SearXNG auf Stand 23.11.2026** (vorher 30.10.). Google, DuckDuckGo und Startpage
  lieferten nichts mehr, Wikipedia und Wikidata lehnten Anfragen ab; upstream behoben (Google ohne
  Nokia-WML, DuckDuckGo mit Firefox-Kennung, Startpage ohne HTTP/2, gültiger User-Agent für
  Wikimedia).
- **SearXNG aktualisiert sich künftig automatisch:** Der tägliche Versions-Check übernimmt den
  neuesten Stand, sobald der eingetragene älter als 7 Tage ist (also höchstens wöchentlich ein
  Update), nach erfolgreichem Bau und Test wie bei Open-WebUI-Updates.

## 0.13.4.1 (2026-11-20)

- **Sub-Agenten mit eigenem Modell bekommen dessen Werkzeuge und Skills.** Open WebUI gibt einem
  Sub-Agenten (`delegate_task` mit `model_id`) sonst die Werkzeuge des aufrufenden Modells mit;
  ein Home-Assistant-Modell als Sub-Agent eines Assistenten hatte so keine HA-Werkzeuge. Ruft ein
  Modell sich selbst als Sub-Agent auf (ohne `model_id`), bleibt alles wie bisher. Umgesetzt als
  Patch beim Bau (`patches/subagent_werkzeuge.py`); passt er nach einem Update nicht mehr,
  schlägt der Bau fehl.

## 0.13.4 (2026-11-19)

- Open WebUI 0.13.3 → 0.13.4, [Release-Notes](https://github.com/open-webui/open-webui/releases/tag/v0.13.4)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen

## 0.13.3.5 (2026-11-12)

- Chat-Schrift: `redaction` entfernt, neu `domine`, `scope-one`, `slabo` und `sanchez` (Fontsource,
  SIL OFL 1.1). Achtung: War `redaction` eingestellt, startet die App erst nach Auswahl einer
  anderen Chat-Schrift wieder (Home Assistant prüft die Option gegen die Liste).

## 0.13.3.4 (2026-11-12)

- Chat-Schrift: neuer Wert `system-serif` (Serifenschrift des Geräts, ohne Download). Mit sechs
  Werten zeigt Home Assistant die Option als Drop-down statt als Radio-Buttons.
- Design, Chat-Schrift und `custom.css` kommen nach einem Neustart sofort im Browser an: Der Link
  auf `/static/custom.css` trägt jetzt eine Prüfsumme (`?v=…`). Bisher lieferten Browser und
  Cloudflare oft noch die alte Datei aus dem Cache.

## 0.13.3.3 (2026-11-12)

- Neue Option **Chat-Schrift**: `standard`, `redaction`, `source-serif`, `literata`, `newsreader`.
  Setzt nur den Text in Chat-Nachrichten in einer Serifenschrift, für alle Nutzer; Oberfläche und
  Code bleiben unverändert. Die Schriften (Fontsource, SIL OFL 1.1) liegen im Image und werden
  unter `/static/schriften/` ausgeliefert, ohne externe Abrufe. Reihenfolge in `custom.css`:
  Design, Chat-Schrift, eigenes CSS.

## 0.13.3.2 (2026-11-10)

- Versionsschema mit Punkt statt Bindestrich: Home Assistant wertet „0.13.3-2“ als Vorabversion und damit als älter als 0.13.3; die Aktualisieren-Schaltfläche blieb grau.

## 0.13.3-2 (2026-11-10)

- Neue Option **Design**: `standard`, `claude`, `openai`, `zora`, `hannesbraeu`, `nord`. Färbt die
  Grautöne von Open WebUI (hell und dunkel) und setzt eine Akzentfarbe für Senden-Knopf, Links,
  Markierung und Auswahlfelder. `custom.css` wird danach eingebunden und kann alles überschreiben.

## 0.13.3-1 (2026-11-10)

- Eigenes CSS: `custom.css` im App-Konfigurationsordner (`/addon_configs/<repo>_open_webui/`)
  wird beim Start übernommen. Beim ersten Start legt die App eine Vorlage mit einem
  auskommentierten Beispiel an (größeres Modell-Icon auf der Startseite).

## 0.13.3 (2026-11-09)

- Open WebUI 0.13.0 → 0.13.3, [Release-Notes](https://github.com/open-webui/open-webui/releases/tag/v0.13.3)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen

## 0.13.2 (2026-11-06)

- `/share` ist jetzt eingebunden (lesen und schreiben). Nötig für die Funktion „Anhänge nach /share“:
  Sie legt Dateien und Bilder aus dem Chat unter `/share/openwebui/inbox/<Datum>/` ab, damit
  MCP-Werkzeuge (Files, ArtCraft, Foto, Paperless) und das Terminal sie nutzen können.

## 0.13.1 (2026-11-06)

- Behoben: Speichern der Konfiguration schlug mit „does not match regular expression“
  fehl, wenn ein optionales Pfad- oder URL-Feld leer war. Die Felder sind jetzt optional.

## 0.13.0 (2026-11-04)

- Open WebUI 0.12.5 → 0.13.0, [Release-Notes](https://github.com/open-webui/open-webui/releases/tag/v0.13.0)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen

## 0.12.5-1 (2026-11-01)

- Web-Suche mit eigener SearXNG-Instanz in der App (Option `searxng`, Standard an). Open
  WebUI wird bei jedem Start darauf eingestellt
- Open Terminal: mit `open_terminal_api_key` trägt die App die Verbindung zur neuen App
  „Open Terminal“ selbst ein (nur für Admins, Freigaben bleiben erhalten)

## 0.12.5 (2026-11-01)

- Erste Version: offizielles Image von Open WebUI 0.12.5 (amd64, arm64)
- Optionen für öffentliche URL, Geheimschlüssel und Login über OIDC (z. B. Pocket ID)
- Einmalige Übernahme einer bestehenden Installation aus `/addon_configs/…/import`, mit
  Prüfung der Datenbank
- Healthcheck mit 15 Minuten Anlaufzeit, damit Migrationen beim ersten Start nicht vom
  Watchdog abgebrochen werden
- Heruntergeladene Modelle (`cache/embedding`, `cache/whisper`) sind vom Backup ausgenommen
