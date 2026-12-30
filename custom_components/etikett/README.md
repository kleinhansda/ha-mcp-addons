# Etikett

Integration für Home Assistant, die Etiketten auf dem Supvan/Katasymbol E10 druckt, ohne
Hersteller-App und ohne Cloud. Verbunden wird über Bluetooth LE, auch über Bluetooth-Proxys.

> **Status:** früher Stand (0.1). Text drucken mit Vorschau.

## Einrichtung

1. Im Marketplace (HACS) `https://github.com/kleinhansda/ha-addons` als eigenes Repository
   hinzufügen, Kategorie Integration, installieren und Home Assistant neu starten.
2. Drucker einschalten. Er erscheint unter „Geräte & Dienste“ als erkanntes Gerät.

Der Drucker nimmt nur eine Verbindung an. Andere Apps müssen getrennt sein.

## Aktion `etikett.drucken`

| Feld | Bedeutung |
|---|---|
| `text` | Eine oder mehrere Zeilen, Schrift so groß wie möglich |
| `laenge` | Länge in mm, sonst passend zum Text |
| `kopien` | 1 bis 20 |
| `dichte` | 1 (hell) bis 7 (dunkel), Standard 4 |
| `nur_vorschau` | Bild erzeugen, ohne zu drucken |
| `drucker` | Nur bei mehreren Druckern nötig |

```yaml
action: etikett.drucken
data:
  text: |
    Gulasch
    {{ now().strftime('%d.%m.%Y') }}
```

Die Antwort der Aktion enthält Akkuspannung, Signalstärke und Zeiten. Das letzte Etikett zeigt
die Bild-Entität „Vorschau“.

## Aufbau

| Datei | Aufgabe |
|---|---|
| `protocol.py` | Rahmen, Rasterung, Kodierung, Statusauswertung |
| `printer.py` | Druckablauf über die Verbindung |
| `render.py` | Text zu Bild |
| `config_flow.py`, `image.py`, `__init__.py` | Anbindung an Home Assistant |

Tests: `pytest tests/etikett`

Inoffizielles Projekt, nicht mit Supvan oder Katasymbol verbunden. Quellen und Lizenzen in
[NOTICE](NOTICE).
