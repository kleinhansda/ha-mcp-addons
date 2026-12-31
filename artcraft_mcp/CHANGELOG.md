# Änderungen

Neue Versionen der Apps trägt der Workflow `update.yml` automatisch ein,
nachdem der Selbsttest auf aarch64 und amd64 bestanden ist.

## 1.6.27 (2026-12-31)

- mcp-auth-proxy 2.11.5 → 2.12.0

## 1.6.26 (2026-12-29)

- PhotoCraft 0.24.6 → 0.25.0

## 1.6.25 (2026-12-26)

- DeckCraft 0.20.0 → 0.21.0

## 1.6.24 (2026-12-24)

- WordCraft 0.21.0 → 0.22.0

## 1.6.23 (2026-12-23)

- mcp-auth-proxy 2.11.3 → 2.11.5

## 1.6.22 (2026-12-22)

- VectorCraft 0.26.0 → 0.27.0

## 1.6.21 (2026-12-20)

- VectorCraft 0.25.3 → 0.26.0
- CADCraft 0.21.0 → 0.22.1
- mcp-auth-proxy 2.11.1 → 2.11.3

## 1.6.20 (2026-12-16)

- FigCraft 0.20.0 → 0.21.0

## 1.6.19 (2026-12-11)

- PhotoCraft 0.24.5 → 0.24.6

## 1.6.18 (2026-12-10)

- PhotoCraft 0.24.4 → 0.24.5

## 1.6.17 (2026-12-09)

- PhotoCraft 0.24.3 → 0.24.4
- WordCraft 0.20.2 → 0.21.0
- Craft Anything 0.6.1 → 0.7.0

## 1.6.16 (2026-12-08)

- PhotoCraft 0.24.2 → 0.24.3

## 1.6.15 (2026-12-07)

- VectorCraft 0.25.2 → 0.25.3
- PhotoCraft 0.24.1 → 0.24.2
- WordCraft 0.20.1 → 0.20.2
- FigCraft 0.19.0 → 0.20.0

## 1.6.14 (2026-12-06)

- PhotoCraft 0.23.1 → 0.24.1

## 1.6.13 (2026-12-05)

- WordCraft 0.19.1 → 0.20.1

## 1.6.12 (2026-12-04)

- VectorCraft 0.25.1 → 0.25.2

## 1.6.11 (2026-12-03)

- Gemeinsame Brücke für den internen Zugang: kann vor ausgewählten Werkzeugen eine Bestätigung des Clients
  verlangen (genutzt von Google Workspace MCP für Gmail). Für diese App ändert sich nichts.

## 1.6.10 (2026-12-03)

- PdfCraft 0.23.1 → 0.23.2

## 1.6.9 (2026-12-02)

- VectorCraft 0.24.1 → 0.25.1
- PdfCraft 0.22.0 → 0.23.1
- CADCraft 0.20.1 → 0.21.0
- WordCraft 0.18.1 → 0.19.1
- DeckCraft 0.18.1 → 0.20.0
- GridCraft 0.19.1 → 0.20.0
- FigCraft 0.18.1 → 0.19.0
- mcp-auth-proxy 2.11.0 → 2.11.1

## 1.6.8 (2026-11-23)

- PdfCraft 0.21.1 → 0.22.0

## 1.6.7 (2026-11-19)

- mcp-auth-proxy 2.10.6 → 2.11.0

## 1.6.6 (2026-11-14)

- mcp-auth-proxy 2.10.4 → 2.10.6

## 1.6.5 (2026-11-13)

- VectorCraft 0.23.0 → 0.24.1
- PhotoCraft 0.22.0 → 0.23.1
- PdfCraft 0.20.0 → 0.21.1
- CADCraft 0.19.0 → 0.20.1
- WordCraft 0.17.0 → 0.18.1
- DeckCraft 0.17.0 → 0.18.1
- GridCraft 0.18.0 → 0.19.1
- FigCraft 0.17.0 → 0.18.1
- Craft Anything 0.6.0 → 0.6.1
- mcp-auth-proxy 2.10.2 → 2.10.4

## 1.6.4 (2026-11-09)

- VectorCraft 0.22.0 → 0.23.0
- PhotoCraft 0.21.0 → 0.22.0
- PdfCraft 0.19.0 → 0.20.0
- CADCraft 0.18.0 → 0.19.0
- WordCraft 0.16.0 → 0.17.0
- DeckCraft 0.16.0 → 0.17.0
- GridCraft 0.17.0 → 0.18.0
- FigCraft 0.16.0 → 0.17.0
- Craft Anything 0.5.0 → 0.6.0

## 1.6.3 (2026-11-07)

- **Brücke (interner Zugriff):** Falsch benannte Argumente werden umbenannt, wenn eindeutig (ein
  Pflichtfeld fehlt, genau ein unbekanntes Feld ist da, z. B. `command` statt `id`), auch in den
  Schritten eines Batches. Das Protokoll nennt die Umbenennung.
- Doppelte Werkzeuge der Craft-Apps (`command_list`, `command_run`, `doc_inspect`, `ui_inspect`,
  `ui_screenshot` neben `list_commands`, `run_command`, `inspect_document`, `inspect_ui`,
  `screenshot`) sind intern ausgeblendet. VectorCraft zeigt 28 statt 33 Werkzeuge; die Modelle
  verwechseln die Argumente der Varianten nicht mehr. Aufrufe der Aliase funktionieren weiter.

## 1.6.2 (2026-11-07)

- VectorCraft 0.21.1 → 0.22.0
- PhotoCraft 0.20.2 → 0.21.0
- PdfCraft 0.18.2 → 0.19.0
- CADCraft 0.17.1 → 0.18.0
- WordCraft 0.15.2 → 0.16.0
- DeckCraft 0.15.1 → 0.16.0
- GridCraft 0.16.1 → 0.17.0
- FigCraft 0.15.1 → 0.16.0
- Craft Anything 0.4.0 → 0.5.0

## 1.6.1 (2026-11-06)

- **Nachsicht bei Werkzeug-Argumenten (interner Zugriff):** Schickt ein Modell einen Wert im
  falschen Grundtyp (Text statt Liste, "5" statt 5, "true" statt true), passt die Brücke ihn an das
  Schema an, statt mit einem Validierungsfehler abzubrechen. Das Protokoll nennt das Feld.

## 1.6.0 (2026-11-06)

- **Token für den internen Zugriff (`internal_token`, empfohlen):** Gesetzt, verlangt der interne
  Endpunkt `Authorization: Bearer <Token>`. In Open WebUI bei der Verbindung Authentifizierung
  „Bearer“ wählen und das Token eintragen. Schützt vor anderen Apps und Werkzeugen im internen
  Netz, z. B. den Proxy-Funktionen von ha-mcp. Die Dienste selbst sehen das Token nicht.
  Leer = wie bisher ohne Login; das Protokoll weist dann darauf hin.

## 1.5.1 (2026-11-06)

- Alte „(alt)“-Felder auf oberster Ebene entfernt. Öffentliche URL und OIDC stehen nur noch im
  optionalen Abschnitt „Öffentlicher Zugang (LLM-Client)“.
- Feld `files_url` entfernt (seit 1.4.9 ohne Funktion).

## 1.5.0 (2026-11-06)

- **Konfiguration neu gegliedert:** Die neun App-URLs und die OIDC-Felder stehen im
  aufklappbaren Abschnitt „Öffentlicher Zugang (LLM-Client)“. Werte von vorher auf oberster
  Ebene gelten weiter (als „(alt)“ angezeigt), das Protokoll weist darauf hin. Bitte in den
  Abschnitt übertragen und die alten Felder leeren.
- Optionen und Übersetzungen kommen jetzt aus dem gemeinsamen Gerüst (`options.yaml`,
  `common/options/blocks.yaml`).

## 1.4.9 (2026-11-06)

- **Entfernt: die App `files`.** Der Datei-Server ist jetzt die eigene App **Files MCP** mit
  mehr Werkzeugen. Vorher Files MCP einrichten (siehe deren DOCS.md), dann hier `files_url`
  leeren und `files` aus `internal_apps` nehmen. Bis dahin werden beide ignoriert und das Log
  weist darauf hin; die gespeicherte Konfiguration bleibt gültig.
- Der Selbsttest prüft die interne Brücke jetzt mit einem eingebauten Mini-Server.

## 1.4.8 (2026-11-06)

- Craft Anything 0.3.0 → 0.4.0

## 1.4.7 (2026-11-06)

- „Arbeitsordner“ darf jetzt auch `/share` selbst sein. Unterordner regeln dann Skills bzw.
  Anweisungen an das Modell. Schriften liegen dann unter `/share/fonts`.

## 1.4.6 (2026-11-06)

- Behoben: Speichern der Konfiguration schlug mit „does not match regular expression“
  fehl, wenn ein optionales Pfad- oder URL-Feld leer war. Die Felder sind jetzt optional.

## 1.4.5 (2026-11-05)

- Behoben: CADCraft, GridCraft und Craft Anything speicherten Dateien mit relativem Pfad
  im Container statt im Arbeitsordner. Alle Apps starten jetzt im Arbeitsordner.

## 1.4.4 (2026-11-05)

- Die OIDC-Felder (Konfigurations-URL, Client-ID, Client-Secret) stehen jetzt immer in der
  Konfiguration. Vorher waren sie ohne Wert unter „Unbenutzte optionale Konfigurationsoptionen
  anzeigen“ versteckt. Leer bleiben darf weiterhin, solange keine öffentliche URL gesetzt ist.

## 1.4.3 (2026-11-05)

- VectorCraft 0.21.0 → 0.21.1
- PhotoCraft 0.20.1 → 0.20.2
- PdfCraft 0.18.1 → 0.18.2
- CADCraft 0.17.0 → 0.17.1
- WordCraft 0.15.1 → 0.15.2
- DeckCraft 0.15.0 → 0.15.1
- GridCraft 0.16.0 → 0.16.1
- FigCraft 0.15.0 → 0.15.1

## 1.4.2 (2026-11-04)

- PdfCraft 0.18.0 → 0.18.1
- WordCraft 0.15.0 → 0.15.1

## 1.4.1 (2026-11-04)

- Behoben: Speichern ohne OIDC (nur interner Zugriff) schlug fehl mit „Missing required option
  'oidc_configuration_url'“. Die OIDC-Felder haben keinen leeren Standardwert mehr und stehen
  bei leerer Konfiguration unter „Ungenutzte optionale Konfigurationsoptionen anzeigen“
- Öffentliche URL ist im Formular nicht mehr als Pflichtfeld markiert

## 1.4.0 (2026-11-04)

- Umzug: Das Add-on liegt wieder in `kleinhansda/ha-mcp-addons`. Neuer Hostname
  `be60cb4b-artcraft-mcp`, Tunnel und Connectoren umstellen (siehe DOCS, „Umzug aus artcraft-mcp-ha“)
- Schriften zurück: DejaVu, Liberation, Open Sans, Lato, Inter im Image, Option `fonts_to_work`
  kopiert sie für PdfCraft in den Arbeitsordner, eigene Schriften in `<work_dir>/fonts`
- Selbsttest prüft, dass PdfCraft Schriften findet und einbetten kann

## 1.3.0 (2026-11-03)

- Neu: Interner Zugriff ohne Login (`internal_apps`), z. B. für Open WebUI auf demselben
  Home Assistant. Je App unter `http://<add-on-hostname>:9081/mcp` usw. (Port + 1000), nur im
  internen Docker-Netz. Die App startet erst beim ersten Zugriff.
- OIDC-Optionen sind nur noch Pflicht, wenn eine öffentliche URL eingetragen ist.
- Behoben: Craft Anything startete trotz `craft_anything_url` nicht (Optionsname falsch gelesen).

## 1.2.1 (2026-11-03)

- VectorCraft 0.20.0 → 0.21.0
- PhotoCraft 0.19.0 → 0.20.1
- PdfCraft 0.17.0 → 0.18.0
- CADCraft 0.16.0 → 0.17.0
- WordCraft 0.14.0 → 0.15.0
- DeckCraft 0.14.1 → 0.15.0
- GridCraft 0.15.0 → 0.16.0
- FigCraft 0.14.0 → 0.15.0

## 1.2.0 (2026-11-02)

- Neu: CADCraft 0.16.0 - 2D-CAD, Zeichnungen (DXF/DWG), Port 8085
- Neu: WordCraft 0.14.0 - Textverarbeitung (.docx, .doc), Port 8086
- Neu: DeckCraft 0.14.1 - Präsentationen (.pptx), Port 8087
- Neu: GridCraft 0.15.0 - Tabellenkalkulation (.xlsx), Port 8088
- Neu: FigCraft 0.14.0 - Interface-Design, Prototyping, Port 8089
- Neu: Craft Anything 0.3.0 - Reverse Engineering, Rebuild, Port 8090

## 1.1.7 (2026-11-02)

- VectorCraft 0.19.0 → 0.20.0
- PhotoCraft 0.18.0 → 0.19.0
- PdfCraft 0.16.1 → 0.17.0

## 1.1.6 (2026-10-31)

- VectorCraft 0.18.0 → 0.19.0
- PhotoCraft 0.17.0 → 0.18.0
- PdfCraft 0.15.0 → 0.16.1

## 1.1.5 (2026-10-29)

- VectorCraft 0.17.0 → 0.18.0
- PhotoCraft 0.16.0 → 0.17.0
- PdfCraft 0.14.0 → 0.15.0

## 1.1.4 (2026-10-26)

- VectorCraft 0.16.0 → 0.17.0
- PhotoCraft 0.15.1 → 0.16.0
- PdfCraft 0.13.0 → 0.14.0

## 1.1.3 (2026-10-24)

- PhotoCraft 0.14.0 → 0.15.1

## 1.1.2 (2026-10-23)

- VectorCraft 0.14.0 → 0.16.0
- PhotoCraft 0.12.0 → 0.14.0
- PdfCraft 0.11.0 → 0.13.0

## 1.1.1 (2026-10-22)

- PhotoCraft 0.11.1 → 0.12.0
- PdfCraft 0.10.1 → 0.11.0

## 1.1.0 (2026-10-21)

- Neue App „Dateien“ (Port 8084, Option `files_url`): MCP-Server für den Arbeitsordner mit
  `files_list`, `file_get` und `file_put`. Damit erreicht Claude in der Cloud Exporte der Apps und
  kann Dateien ablegen. Ohne `files_url` wird sie nicht gestartet, bestehende Installationen
  ändern sich nicht.
- Image enthält jetzt `python3` (Debian, mit Standardbibliothek).

## 1.0.1 (2026-10-21)

- VectorCraft 0.13.1 → 0.14.0
- PhotoCraft 0.10.0 → 0.11.1
- PdfCraft 0.9.0 → 0.10.1

## 1.0.0 (2026-10-18)

- Erste Version: VectorCraft 0.13.1, PhotoCraft 0.10.0, PdfCraft 0.9.0, mcp-auth-proxy 2.10.2
- Ein Proxy je App auf den Ports 8081 bis 8083, jede App einzeln abschaltbar
- Abgestürzte Dienste starten einzeln neu, die anderen laufen weiter
- Das OIDC-Secret wird nur an den Proxy übergeben, nicht an die Apps
- Einmalige Übernahme von Proxy-Daten aus einem früheren Docker-Stack (`legacy_auth_dir`)
