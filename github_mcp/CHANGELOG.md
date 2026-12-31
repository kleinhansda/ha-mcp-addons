# Änderungen

Neue Versionen trägt der Workflow `update.yml` automatisch ein,
nachdem der Selbsttest auf aarch64 und amd64 bestanden ist.

## 1.4.7 (2026-12-31)

- mcp-auth-proxy 2.11.5 → 2.12.0

## 1.4.6 (2026-12-23)

- github-mcp-server 2.4.1 → 2.4.2
- mcp-auth-proxy 2.11.3 → 2.11.5

## 1.4.5 (2026-12-20)

- github-mcp-server 2.3.0 → 2.4.1
- mcp-auth-proxy 2.11.1 → 2.11.3

## 1.4.4 (2026-12-03)

- Gemeinsame Brücke für den internen Zugang: kann vor ausgewählten Werkzeugen eine Bestätigung des Clients
  verlangen (genutzt von Google Workspace MCP für Gmail). Für diese App ändert sich nichts.

## 1.4.3 (2026-12-02)

- github-mcp-server 2.2.0 → 2.3.0
- mcp-auth-proxy 2.11.0 → 2.11.1

## 1.4.2 (2026-11-19)

- mcp-auth-proxy 2.10.6 → 2.11.0

## 1.4.1 (2026-11-17)

- github-mcp-server 2.1.0 → 2.2.0

## 1.4.0 (2026-11-16)

- **Neue Option `exclude_tools`:** Diese Tools bietet der Server nicht an, auch wenn ihr Toolset aktiv
  ist (`--exclude-tools`). Vorgabe: `create_or_update_file,push_files,delete_file`. Dateien über die
  API zu schreiben schickt ihren ganzen Inhalt durch den Kontext des Modells; Dateien kommen besser
  per git ins Repo. Leer lassen, um nichts zu sperren.

## 1.3.4 (2026-11-14)

- mcp-auth-proxy 2.10.4 → 2.10.6

## 1.3.3 (2026-11-13)

- mcp-auth-proxy 2.10.2 → 2.10.4

## 1.3.2 (2026-11-07)

- **Brücke (interner Zugriff):** Falsch benannte Argumente werden umbenannt, wenn eindeutig (ein
  Pflichtfeld fehlt, genau ein unbekanntes Feld ist da, z. B. `command` statt `id`), auch in den
  Schritten eines Batches. Das Protokoll nennt die Umbenennung.

## 1.3.1 (2026-11-06)

- **Nachsicht bei Werkzeug-Argumenten (interner Zugriff):** Schickt ein Modell einen Wert im
  falschen Grundtyp (Text statt Liste, "5" statt 5, "true" statt true), passt die Brücke ihn an das
  Schema an, statt mit einem Validierungsfehler abzubrechen. Das Protokoll nennt das Feld.

## 1.3.0 (2026-11-06)

- **Token für den internen Zugriff (`internal_token`, empfohlen):** Gesetzt, verlangt der interne
  Endpunkt `Authorization: Bearer <Token>`. In Open WebUI bei der Verbindung Authentifizierung
  „Bearer“ wählen und das Token eintragen. Schützt vor anderen Apps und Werkzeugen im internen
  Netz, z. B. den Proxy-Funktionen von ha-mcp. Die Dienste selbst sehen das Token nicht.
  Leer = wie bisher ohne Login; das Protokoll weist dann darauf hin.

## 1.2.3 (2026-11-06)

- Alte „(alt)“-Felder auf oberster Ebene entfernt. Öffentliche URL und OIDC stehen nur noch im
  optionalen Abschnitt „Öffentlicher Zugang (LLM-Client)“.

## 1.2.2 (2026-11-06)

- Texte im Abschnitt „Öffentlicher Zugang“ neutral (LLM-Client), Optionen und Übersetzungen
  aus dem gemeinsamen Gerüst (`options.yaml`, `common/options/blocks.yaml`).

## 1.2.1 (2026-11-06)

- Behoben: Speichern der Konfiguration schlug mit „does not match regular expression“
  fehl, wenn ein optionales Pfad- oder URL-Feld leer war. Die Felder sind jetzt optional.

## 1.2.0 (2026-11-05)

- **Konfiguration neu gegliedert:** Öffentliche URL und alle OIDC-Felder stehen im aufklappbaren
  Abschnitt „Öffentlicher Zugang (Claude-App)“. Oben bleiben interner Zugriff, Token und
  Server-Optionen. Wer nur intern arbeitet, lässt den Abschnitt zu.
- Werte aus 1.1.x auf oberster Ebene gelten weiter (als „(alt)“ angezeigt) und gehen beim Update
  nicht verloren. Das Protokoll weist darauf hin; bitte in den Abschnitt übertragen und die
  alten Felder leeren.

## 1.1.1 (2026-11-04)

- Behoben: Speichern ohne OIDC (nur interner Zugriff) schlug fehl mit „Missing required option
  'oidc_configuration_url'“. Die OIDC-Felder haben keinen leeren Standardwert mehr und stehen
  bei leerer Konfiguration unter „Ungenutzte optionale Konfigurationsoptionen anzeigen“
- Öffentliche URL ist im Formular nicht mehr als Pflichtfeld markiert

## 1.1.0 (2026-11-04)

- Neu: interner Zugriff ohne Login (`internal_access`), z. B. für Open WebUI auf demselben Home
  Assistant, unter `http://<repo-hash>-github-mcp:9080/mcp`. Nur im internen Docker-Netz
- OIDC-Optionen und `external_url` sind nur noch Pflicht für den öffentlichen Zugang
- Image enthält jetzt `python3` (Standardbibliothek, für die Brücke)

## 1.0.2 (2026-11-03)

- github-mcp-server 2.0.3 → 2.1.0

## 1.0.1 (2026-10-22)

- github-mcp-server 2.0.2 → 2.0.3

## 1.0.0 (2026-10-18)

- Erste Version: github-mcp-server 2.0.2, mcp-auth-proxy 2.10.2
- Server-Token und OIDC-Daten als Add-on-Optionen statt Portainer-Variablen
- Das OIDC-Secret wird nur an den Proxy übergeben, nicht an den MCP-Server
- Einmalige Übernahme von Proxy-Daten aus einem früheren Docker-Stack (`legacy_auth_dir`)
