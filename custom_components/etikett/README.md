# Etikett

Integration für Home Assistant, die Etiketten auf dem Supvan/Katasymbol E10 druckt, ohne
Hersteller-App und ohne Cloud. Verbunden wird über Bluetooth LE, auch über Bluetooth-Proxys.

> **Status:** früher Stand (0.3).

## Einrichtung

1. Im Marketplace (HACS) `https://github.com/kleinhansda/ha-mcp-addons` als eigenes Repository
   hinzufügen, Kategorie Integration, installieren und Home Assistant neu starten.
2. Drucker einschalten. Er erscheint unter „Geräte & Dienste“ als erkanntes Gerät.

Der Drucker nimmt nur eine Verbindung an. Andere Apps müssen getrennt sein.

## Karte

Die Karte wird mit der Integration geladen, eine Ressource muss nicht eingetragen werden:

```yaml
type: custom:etikett-card
title: Etiketten      # optional
schrift: plakat       # optional, sonst die zuletzt gewählte
vorlage: gefriergut   # optional: frei, gefriergut, kabel, kiste
```

Sie zeigt Live-Vorschau, Schriften, QR-Code, Kopien, Warteschlange und die letzten 30 Etiketten zum
Bearbeiten und Nachdrucken. Nach Installation oder Update die Seite einmal neu laden.

## Warteschlange

Ist der Drucker aus, wartet der Auftrag und wird gedruckt, sobald der Drucker wieder sendet, auch
nach einem Neustart von Home Assistant. Aufträge, die nach dem Druckstart abbrechen, werden nie von
selbst wiederholt, sondern stehen mit dem Fehler im Verlauf. So entstehen keine doppelten Etiketten.

## Aktion `etikett.drucken`

| Feld | Bedeutung |
|---|---|
| `text` | Eine oder mehrere Zeilen, Schrift so groß wie möglich |
| `qr` | Inhalt eines QR-Codes links neben dem Text |
| `schrift` | `plakat` (Standard, nur Großbuchstaben), `klassisch`, `schmal`, `rund`, `serif`, `schreibmaschine` oder `handschrift`. Fehlt der Schrift ein Zeichen, druckt `klassisch` |
| `datum` | Hängt das heutige Datum als letzte Zeile an |
| `laenge` | Länge in mm, sonst passend zum Text |
| `kopien` | 1 bis 20 |
| `dichte` | 1 (hell) bis 7 (dunkel), Standard 4 |
| `nur_vorschau` | Bild erzeugen, ohne zu drucken |
| `drucker` | Nur bei mehreren Druckern nötig |

```yaml
action: etikett.drucken
data:
  text: Gulasch
  datum: true
```

Die Antwort enthält `status` (`gedruckt`, `druckt`, `wartet`, `vorschau`, `entfernt`), nach dem
Druck auch Akkuspannung, Signalstärke und Zeiten. Das letzte Etikett zeigt
die Bild-Entität „Vorschau“.

## Aufbau

| Datei | Aufgabe |
|---|---|
| `protocol.py` | Rahmen, Rasterung, Kodierung, Statusauswertung |
| `printer.py` | Druckablauf über die Verbindung |
| `manager.py` | Warteschlange, Verlauf, Verbindung |
| `render.py` | Text und QR-Code zu Bild |
| `api.py`, `frontend/etikett-card.js` | WebSocket-Befehle und Karte |
| `config_flow.py`, `image.py`, `sensor.py`, `__init__.py` | Anbindung an Home Assistant |

Tests: `pytest tests/etikett`

Inoffizielles Projekt, nicht mit Supvan oder Katasymbol verbunden. Quellen und Lizenzen in
[NOTICE](NOTICE).
