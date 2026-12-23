# Open Terminal

[Open Terminal](https://github.com/open-webui/open-terminal) gibt Modellen in Open WebUI eine
Shell mit Dateien und Werkzeugen: Code ausführen, Dateien erzeugen und umwandeln (PDF, Word,
Excel, Bilder, Audio), Daten auswerten. Die Dateien erscheinen im Chat im Reiter „Dateien“.

Die App nutzt das offizielle Image (volle Variante mit Python-Datenpaketen, Node.js,
LibreOffice, Pandoc, LaTeX und ffmpeg, rund 4 GB), ergänzt um R (siehe [R](#r)), und läuft in
einem eigenen Container.
Befehle des Modells kommen so nicht an Datenbank und Schlüssel von Open WebUI.

## Einrichtung mit der App Open WebUI

1. **Open Terminal** installieren und starten.
2. Im Protokoll steht `API-Schlüssel (…): <schlüssel>`. Den Wert kopieren.
3. In der App **Open WebUI** unter Konfiguration bei `open_terminal_api_key` einfügen und
   Open WebUI neu starten.

Open WebUI trägt die Verbindung dann selbst ein (Admin-Bereich → Integrationen → Open
Terminal). Sie ist zunächst nur für Admins nutzbar. Andere Nutzer oder Gruppen gibst du dort
frei; die Freigaben bleiben bei Neustarts erhalten.

Im Chat wählst du das Terminal aus einer Auswahlliste; danach erscheint in der Seitenleiste des
Chats der Reiter „Dateien“.

## R

R kommt aus Debian (R 4.5) mit fertigen Binärpaketen, auch auf arm64:

- `r-recommended` (MASS, Matrix, survival …), tidyverse, data.table, renv, rmarkdown, knitr,
  readxl, writexl, openxlsx. Pandoc und LaTeX für rmarkdown bringt das Image mit. Das LaTeX des Images ist
  minimal (ohne lmodern und viele Pakete); liegt ein TinyTeX im Home (`tinytex::install_tinytex()`), steht
  es in der Shell und in R automatisch vor dem System-LaTeX und lädt fehlende Pakete selbst nach.
- R-Kernel für Jupyter (`ir`), falls Debian IRkernel führt.
- `Rscript` und `R` im Terminal, CRAN (`cloud.r-project.org`) ist ohne Rückfrage eingestellt.

Weitere Pakete:

| Weg | Ziel | Bei Updates der App |
|---|---|---|
| `install.packages("x")` | `~/R/library` unter `/data/home` | bleibt erhalten, im Backup |
| `sudo apt-get install r-cran-x` | System-Bibliothek im Image | geht verloren |
| renv im Projekt | `renv/library` im Projekt, Cache unter `~/.cache/R/renv` | bleibt erhalten, Cache nicht im Backup |

`install.packages()` baut aus den Quellen; bei Paketen mit C/C++-Code (z. B. `arrow`, `sf`)
dauert das lange. Fehlt dafür eine
Systembibliothek, hilft `sudo apt-get install lib…-dev`, die ist nach einem Update aber wieder weg.
Nach dem Zurückspielen eines Backups in renv-Projekten `renv::restore()` ausführen, weil der
Cache nicht gesichert wird.

## Pfade und Schreibrechte

Kurz: `/share` ist **lesbar**, aber nicht automatisch beschreibbar. Schreiben darf das Terminal
nur in Ordner, die die App beim Start freigibt. Diese Ordner liegen **in** `/share`, nicht
daneben.

### Wer schreibt

Befehle des Modells laufen als Linux-Konto `user` (UID 1000), nicht als root. Die Dateien unter
`/share` gehören meist root, weil andere Apps (Paperless, Files MCP, ArtCraft …) sie als root
anlegen. Für `user` sind sie daher nur lesbar. Die App gibt `user` gezielt Schreibrecht per
**ACL** (`setfacl -R`, mit Vorgabe-ACL, damit es auch für später angelegte Dateien gilt).

### Welche Ordner beschreibbar sind

| Quelle | Freigegeben | Beispiel |
|---|---|---|
| `work_dir` ist ein Unterordner, z. B. `/share/artcraft/work` (Standard) | der ganze Arbeitsordner | `/share/artcraft/work/**` |
| `work_dir` ist `/share` selbst | **nur** die Austauschordner, nicht ganz `/share` (Schutz der Daten anderer Apps) | `/share/mbox/**`, `/share/openwebui/**` |
| `writable_dirs` (relativ zu `/share`) | jeder Eintrag als `/share/<eintrag>`, legt den Ordner an, falls er fehlt | `repos` → `/share/repos/**` |
| Mehrbenutzer, Familienordner | je Nicht-Administrator `/share/<family_dir>/<konto>` (privat) und `/share/<family_dir>/gemeinsam` (alle) | `/share/owuiusers/u4b6cbce/**` |

`~/work` ist nur ein Link auf `work_dir`. Das Schreibrecht hängt am Ordner, nicht am Link.

```
/share                          lesbar  (Beispiel: work_dir = /share, writable_dirs = repos, dokumente)
├── mbox/                       ✎ Austausch Mail (immer, per ACL)
│   ├── inbox/  outbox/
├── openwebui/                  ✎ Austausch Chat-Anhänge (immer, per ACL)
│   └── inbox/
├── repos/                      ✎ writable_dirs: repos
├── dokumente/                  ✎ writable_dirs: dokumente
├── owuiusers/                  family_dir (nur Mehrbenutzer, siehe unten)
│   ├── gemeinsam/              ✎ alle Konten
│   └── <konto>/                ✎ nur dieses Konto (und Administratoren)
├── paperless/                  nur lesen
├── artcraft/                   nur lesen (außer als work_dir)
└── syncthing/obsidian_vault/   nur lesen, außer die Dateirechte erlauben es ohnehin (siehe unten)
```

```mermaid
flowchart TD
  A[Schreibversuch als user auf /share/x] --> B{x liegt unter work_dir?}
  B -- "ja, work_dir ≠ /share" --> OK[✎ schreibbar per ACL]
  B -- "work_dir = /share" --> C{x unter /share/mbox oder /share/openwebui?}
  C -- ja --> OK
  C -- nein --> D{x unter einem writable_dirs-Eintrag?}
  B -- nein --> D
  D -- ja --> OK
  D -- nein --> E{Dateirechte erlauben user<br/>ohnehin das Schreiben?}
  E -- ja --> OK2[✎ schreibbar, aber zufällig]
  E -- nein --> NO[Permission denied]
```

**„Zufällig schreibbar“:** Gehören Dateien der UID 1000 oder sind sie für alle beschreibbar,
darf `user` dort schreiben, ohne dass die App etwas freigibt. Das trifft oft Ordner, die eine
andere App mit UID 1000 anlegt (z. B. Syncthing). Darauf nicht verlassen: Ordner, in die
Modelle schreiben sollen, unter `writable_dirs` eintragen. Prüfen im Terminal:
`stat -c '%U %a' /share/<ordner>` und `getfacl /share/<ordner>`.

### Was die Freigabe nicht ist

Die ACLs sind eine **Leitplanke, keine Sicherheitsgrenze**: `user` darf `sudo` ohne Passwort
und kommt damit an alles unter `/share` (siehe [Was das Modell darf](#was-das-modell-darf)).
Sie verhindern, dass ein Modell versehentlich in fremde Daten schreibt; Modelle sollen
`Permission denied` melden statt `sudo` zu nutzen.

Andere Apps wie **Files MCP** schreiben in ihrem eigenen Container als root und damit überall in
`/share` (mit ihren eigenen Sperren). Deshalb kann ein Modell über files eine Datei ändern, die
das Terminal nicht ändern darf.

### Mehrbenutzer

| Konto | Schreibrecht unter `/share` |
|---|---|
| Administratoren (`admin_users`) | wie `user`: alle Ordner aus der Tabelle oben |
| alle anderen | nur der eigene Arbeitsbereich `<family_dir>/<konto>` und `<family_dir>/gemeinsam`; alles andere unter `/share` gesperrt (auch nicht lesbar), auch über die Datei-Werkzeuge |

### Austausch und Aufräumen

- Austauschordner `mbox/inbox`, `mbox/outbox` (Mail) und `openwebui/inbox` (Anhänge aus dem
  Chat) unter `work_dir` legt die App beim Start an.
- Aufgeräumt wird nicht von dieser App, sondern von Home Assistant (Pyscript
  `work_cleanup.py`, siehe Repository-README).
- Die ACLs bleiben nach dem Entfernen eines `writable_dirs`-Eintrags stehen; entfernen mit
  `sudo setfacl -R -x u:user -x d:u:user /share/<ordner>`.

## Was das Modell darf

- Alles, was ein Nutzer mit `sudo` im Container darf: Pakete installieren, Dateien anlegen
  und löschen, ins Internet verbinden.
- **Ganz `/share`**, nicht nur den Arbeitsordner: Home Assistant kann `/share` nur komplett
  einbinden, und mit `sudo` gelten keine Dateirechte. Dazu gehören z. B. Syncthing-Ordner
  oder Paperless-Daten. Deshalb: Terminal nur für Admins freigeben, in Open WebUI
  „Um Bestätigung bitten“ für Werkzeuge nutzen und `/share` sichern. Mit leerem `work_dir`
  bleibt `/share` eingebunden, aber ohne Link.
- **Nicht**: an `/config`, die Datenbank oder Schlüssel von Open WebUI. Das Token des
  Supervisors wird vor dem Start entfernt.
- Erreichbar ist die App nur im internen Netz der Apps (`http://<repo-hash>-open-terminal:8000`),
  nicht von außen, solange der Port leer bleibt.

## Optionen

| Option | Bedeutung |
|---|---|
| `api_key` | Leer = beim ersten Start erzeugt und in `/data/api_key` gespeichert. Eigener Wert möglich; dann in Open WebUI denselben eintragen |
| `work_dir` | Arbeitsordner unter `/share`, im Terminal als `~/work`. Leer = kein Link |
| `writable_dirs` | Ordner relativ zu `/share`, in die das Terminal zusätzlich schreiben darf, siehe [Pfade und Schreibrechte](#pfade-und-schreibrechte) |
| `craft_apps` | Craft-Kommandozeilen `vectorcraft-cli`, `photocraft-cli`, `pdfcraft-cli`, `lightcraft-cli`, `solidcraft-cli`, siehe [Grafik, Fotos und PDF ohne Fenster](#grafik-fotos-und-pdf-ohne-fenster-craft_apps) |
| `multi_user`, `admin_users`, `family_dir` | Mehrbenutzer, siehe [Mehrbenutzer](#mehrbenutzer-familie) |
| `coding_agents` | Coding-Agenten, die Open WebUI im Terminal starten darf (z. B. `claude-code`, `codex`; jeder braucht ein Konto beim Anbieter). Leer = keine; Open Terminal fragt dann auch keine Modelle ab |
| `webdav` | WebDAV-Ziel für rclone, siehe [WebDAV](#webdav-nur-administratoren) |
| `webdav2` | Zweites WebDAV-Ziel, z. B. eine zweite Nextcloud, siehe [WebDAV](#webdav-nur-administratoren) |
| `mailbox_drive` | mailbox.org Drive als zweites WebDAV-Ziel, siehe [WebDAV](#webdav-nur-administratoren) |
| `gdrive` | Geteilte Ablage in Google Drive für rclone, siehe [Google Drive](#google-drive-nur-administratoren) |
| `immich`, `dawarich` | Zugänge für Reiseberichte (Fotos, Strecken), siehe [Reiseberichte](#reiseberichte-reise) |

## Daten und Backup

Das Home-Verzeichnis des Terminals liegt in `/data/home`. Dateien und mit `pip install --user`
oder `npm` nachinstallierte Pakete bleiben bei Updates erhalten und sind im Backup der App,
ohne `.cache`, `.npm` und `.venv`. Die Python-Umgebung `~/.venv` baut die App nach dem
Zurückspielen beim Start aus den Optionen `python_bundles` und `python_packages` neu auf; von Hand
per `uv pip install` hinzugefügte Pakete dauerhaft in `python_packages` eintragen. Mit
`sudo apt install` installierte Pakete gehen beim Update verloren. Die ArtCraft-Kommandozeilen
(`craft_apps`) liegen in `/data/craft` und sind nicht im Backup; nach dem Zurückspielen lädt die App
sie beim Start neu.

## Updates

Die Version ist fest (`OPEN_TERMINAL_VERSION` im Dockerfile). Ein täglicher Workflow prüft
neue Releases, baut und testet die App zusammen mit Open WebUI und trägt
die Version erst danach ein. Home Assistant zeigt dann das Update an. Die Add-on-Version folgt
der Version von Open Terminal, eigene Änderungen hängen `-1`, `-2` … an. Open WebUI am besten
zusammen aktualisieren.

## Python- und R-Pakete

Statt eigener Werkzeuge pro Programm arbeiten Modelle hier mit den Bibliotheken, die sie gut
kennen. Die App installiert sie beim Start im Hintergrund (Protokoll: `[pakete] …`, am Ende
`Pakete bereit`):

| Gruppe | Pakete |
|---|---|
| `bild` | Pillow, pillow-heif, OpenCV (headless), scikit-image, imageio, rawpy |
| `vektor` | drawsvg, svgwrite, svgelements, CairoSVG, ReportLab, fonttools, qrcode, python-barcode |
| `pdf` | pypdf, pikepdf, PyMuPDF, pdfplumber |
| `office` | python-docx, docxtpl, python-pptx, openpyxl, XlsxWriter, Markdown, MarkItDown (`markitdown datei.pptx` → Markdown für PDF, Word, PowerPoint, Excel, Outlook-.msg) |
| `cad` | ezdxf, shapely, matplotlib |
| `3d` | trimesh, numpy-stl, manifold3d, build123d (CAD auf OpenCascade, Export STEP/STL/3MF; ca. 60 MB) |

Schon im Image: numpy, pandas, matplotlib, plotly, LibreOffice (z. B. `soffice --headless
--convert-to pdf`), Pandoc, ImageMagick, ffmpeg, Poppler, LaTeX, R mit tidyverse.

- Die Pakete liegen in `~/.venv` (uv, mit Zugriff auf die Pakete des Images). `python`, `pip`
  und Jupyter im Terminal nutzen diese Umgebung.
- `update_packages` an: jeder Start holt die neuesten Versionen. Vorher wird der Stand in
  `~/.venv/staende/<Datum>.txt` gesichert (die letzten 10). Bricht ein Update etwas, zurück mit
  `uv pip sync --python ~/.venv/bin/python ~/.venv/staende/<Datum>.txt`.
  ⚠️ `sync` entfernt dabei alle Pakete in `~/.venv`, die nicht in der Datei stehen.
- Einzelne Versionen festhalten: unter `python_packages` mit Version, z. B. `pandas==2.2.3`.
- Von Hand neu installieren oder aktualisieren: `terminal-pakete`.
- R-Pakete aus `r_packages` werden aus den Quellen kompiliert. Der erste Start kann dann
  deutlich länger dauern. Sie landen in `~/R/library` unter `/data/home`; im Mehrbenutzer-Modus
  sehen alle Konten sie (nur lesen).

## Vorlagen

Unter `~/vorlagen` (im Image `/usr/local/share/vorlagen`, nur lesen) liegen getestete Skripte als
Ausgangspunkt für Modelle, z. B. `3d/teil.py`. In den Projektordner kopieren und dort anpassen.


## Dokumente im einheitlichen Look (`dokument`)

`dokument` macht aus Markdown oder Quarto (`.md`, `.qmd`) mit YAML-Kopf fertig gestaltete
Dateien: PDF (über Typst), Word und HTML. Gesetzt wird mit [Quarto](https://quarto.org) und der
Erweiterung `dokument` unter `/usr/local/share/dokumente/_extensions/dokument`; Schriften,
Absender-Muster und Beispiele liegen daneben (nur lesen). Jede Person im Terminal kann es nutzen.

```bash
dokument brief.md                              # PDF neben der Eingabe, Absender aus ich.yaml
dokument bericht.md -f pdf,docx,html --vorschau   # PNG je Seite in ~/.cache/vorschau
dokument reise.md                              # Reisebericht mit Fotos
dokument brief.md --absender verein            # anderer eigener Absender (verein.yaml)
dokument auswertung.qmd -f pdf,html            # Analyse-Bericht (art: analyse) mit R oder Python
dokument --liste                               # Stile, Arten, eigene Absender
```

| Art | Inhalt |
|---|---|
| `brief` | DIN 5008 Form B: Anschriftfeld für Fensterumschläge (45 mm von oben, 20 mm von links, 85 × 45 mm), Rücksendezeile, Informationsblock, Falz- und Lochmarken, Betreff, Anrede, Gruß, Anlagen, Folgeseiten mit Kopf und „Seite x von y“ |
| `anschreiben` | wie `brief`, mit großem Namen und Kontaktzeile im Kopf, z. B. für Bewerbungen |
| `bericht` | Titelblock, optional Titelbild, Inhaltsverzeichnis (`inhaltsverzeichnis: true`) und Nummerierung, Kopf- und Fußzeile |
| `notiz` | kurzer Titelblock, eine Seite |
| `reise` | Reisebericht: Titelbild über die volle Breite, Zeitraum und Orte, je Tag eine Überschrift, Fotos mit Bildunterschrift ohne Nummer |
| `analyse` | Analyse-Bericht aus Quarto (`.qmd`) mit R oder Python, siehe unten. Muster: `beispiele/analyse.qmd` (R), `beispiele/analyse-py.qmd` (Python) |
| `vertrag` | Vereinbarung oder Vertrag: Titelblock, Vertragsparteien (`parteien`: Rolle, Name, Anschrift) unter dem Titel, kleinere Abschnittsüberschriften (mit `nummeriert: true` durchnummeriert), am Ende Unterschriftenfelder (`unterschriften`) zu zweit nebeneinander: Ort und Datum (vorgegeben oder Linie zum Ausfüllen), Platz oder Bild für die Unterschrift, Linie, Rolle und Name. Muster: `beispiele/vertrag.md` |

`stil` ist nur das Erscheinungsbild, `art` die Dokumentart: ein Vertrag ist `art: vertrag` mit
`stil: persoenlich` (oder `hannesbraeu`).

| Stil | Gestaltung |
|---|---|
| `persoenlich` | angelehnt an IBM Carbon (Apache-2.0): IBM Plex Sans und Mono, Text Grau 100 `#161616`, Akzent Blau 60 `#0f62fe` |
| `hannesbraeu` | Designsystem HannesBräu: monochrom, Logo, Claim, Titel in dünner Serife. Statt der Systemschriften Avenir Next und Athelas im PDF die freien Schriften Nunito Sans und Crimson Pro; Word nutzt Avenir Next LT Pro (Office-Cloudschrift). Nur für Personen mit eigenem Absender `hannesbraeu.yaml` |

**Analyse-Berichte (`art: analyse`).** Für Auswertungen mit Code, der beim Setzen läuft:

- Code und Meldungen erscheinen nicht im PDF und in Word; im HTML steht der Code eingeklappt
  („Code“) unter jeder Abbildung und Tabelle. Abschnitte sind nummeriert, Diagramme in Textbreite
  (6,3 × 3,6 Zoll, 200 dpi). Im YAML-Kopf lässt sich alles überschreiben, z. B. `echo: true`.
- Unter dem Titel ein Steckbrief aus `fragestellung`, `datenquelle` und `datenstand`.
- Vor dem ersten Code-Block lädt `dokument` den Hausstil des gewählten Stils, für R
  `/usr/local/share/dokumente/analyse/stil.R`, für Python `…/stil.py`:
  - R: `theme_dokument()` als Standard-Theme für ggplot2, Farben `dokument_farben`, deutsche Zahlen
    (`OutDec = ","`), `zahl(x, 1)`, `prozent(x)`, `tabelle(df)` (Zahlen deutsch, rechtsbündig),
    `sitzungsinfo()` für den Anhang (R-Version und geladene Pakete).
  - Python: matplotlib-Stil mit denselben Farben, `zahl()`, `prozent()`, `tabelle(df)` (pandas),
    `deutsche_achsen(ax)`, `sitzungsinfo()`. Python braucht Jupyter, pandas und matplotlib (im Image).
- Abbildungen und Tabellen mit Beschriftung und Querverweis über Block-Optionen:
  `#| label: fig-verlauf` und `#| fig-cap: …`, im Text `@fig-verlauf` („Abbildung 1“);
  Tabellen entsprechend mit `tbl-`. Kernaussagen als `::: {.callout-note title="Kernaussagen"}`.
- Wiederverwendbar mit `params:` im Kopf (R: `params$grenzwert`).

Gerüst wie in den Mustern: Kernaussagen, Daten, Ergebnisse, Grenzen, Anhang „Reproduzierbarkeit“
(`{.unnumbered}`) mit `sitzungsinfo()`. Daten neben der `.qmd` werden relativ gefunden
(`read.csv("daten.csv")`).

**Absender je Person.** Jede Person legt ihre Absender einmal selbst an, in
`~/dokumente/absender/` (Administratoren: `/share/dokumente/absender/`):

```bash
mkdir -p ~/dokumente/absender
cp -n /usr/local/share/dokumente/absender/beispiel.yaml ~/dokumente/absender/ich.yaml
```

Briefe und Anschreiben nehmen `ich.yaml`, wenn nichts anderes angegeben ist; fehlt sie, bricht
`dokument` mit diesem Hinweis ab, statt einen fremden Absender zu nehmen. Weitere Absender
(`verein.yaml` usw.) über `--absender verein` oder `absender: verein` im YAML-Kopf. Für den Stil
`hannesbraeu` wird `hannesbraeu.yaml` genommen. Angaben im YAML-Kopf des Dokuments gehen vor;
`absender:` mit Name, Anschrift usw. direkt im Kopf geht auch ohne Datei.

**Felder im YAML-Kopf:** `stil`, `art`, `title`, `untertitel`, `autor`, `datum` (sonst heute),
`empfaenger` (Liste der Zeilen), `betreff`, `bezug`, `ihr-zeichen`, `ihre-nachricht`,
`unser-zeichen`, `anrede`, `gruss`, `unterschrift` (Liste), `unterschrift-bild`, `anlagen`,
`verteiler`, `ruecksendung`, `inhaltsverzeichnis`, `nummeriert`, für Berichte `titelbild`, für
Reiseberichte zusätzlich `zeitraum` und `orte` (Liste). `subtitle`, `author` und `date` aus Quarto
gehen auch. Beispiele für jede Art unter `/usr/local/share/dokumente/beispiele/`.

**Bilder** relativ zum Dokument (`bilder/tag1.jpg`) oder absolut (`/share/fotos/…`). Mehrere
nebeneinander mit Quarto-Layout:

```markdown
::: {layout-ncol=2}
![Weinberge](bilder/weinberge.jpg)

![Abendlicht](bilder/abend.jpg)
:::
```

Passt ein großes Foto nicht mehr auf die Seite, rutscht es auf die nächste; mit
`![…](foto.jpg){height=70mm}` bleibt es kleiner.

**Eigene Quarto-Projekte:** `quarto` und `typst` sind im Terminal installiert. Die Erweiterung in
das Projekt kopieren (`cp -r /usr/local/share/dokumente/_extensions .`) und im YAML-Kopf
`format: dokument-typst` (oder `dokument-docx`, `dokument-html`) setzen. Code in `.qmd`
(R über knitr, Python) wird beim Setzen ausgeführt.

Die genaue DIN-Lage für Fensterumschläge hat nur das PDF; Word und HTML geben Reihenfolge und
Abstände wieder. Schriften: OFL (Lizenzen im Ordner `schriften`), Logo aus dem Designsystem
HannesBräu.


## Reiseberichte (`reise`)

`reise` sammelt für einen Reisebericht die Strecken aus **Dawarich**, die Fotos aus **Immich** und
zeichnet Karten (OpenStreetMap, bei Segeltörns mit OpenSeaMap-Seezeichen). Am Ende steht eine
`reise.md` für `dokument` (Art `reise`), die mit einer Zusammenfassung als Tabelle beginnt.

```bash
mkdir -p ~/work/reisen/2026-kroatien && cd ~/work/reisen/2026-kroatien
reise daten --von 2026-10-26 --bis 2026-11-03 --art segeln --zeitzone Europe/Zagreb
reise fotos                          # Vorschauen und Kontaktbögen je Tag: fotos/kontakt-T1.jpg …
reise fotos holen T1-03 T1-07 T2-02  # gewählte Fotos in Vorschaugröße (1440 px), --groesse original
reise karten                         # karten/uebersicht.jpg und karten/tag-N.jpg
reise bericht --titel "Mitteldalmatien"
dokument reise.md                    # PDF; Texte je Tag vorher in reise.md ergänzen
```

| Art (`--art`) | Strecke | Tempo | Bewegung ab |
|---|---|---|---|
| `segeln` | Seemeilen (sm) | Knoten (kn) | 1 km/h |
| `motorrad`, `auto` | km | km/h | 5 km/h |
| `rad`, `faehre` | km | km/h | 3 km/h |
| `zu-fuss` | km | km/h | 1,5 km/h |
| `gemischt` | je Tag: in `reise.json` unter `tage[].art` eintragen, dann `reise daten` erneut aufrufen (Texte, Fotos und Titel je Tag bleiben) | | |

- **Zusammenfassung:** je Tag Datum, Etappe (Start → Ziel, Ortsnamen über Nominatim), Art,
  Strecke, Zeit in Bewegung und Durchschnittstempo, darunter die Summe; Tage ohne Strecke als
  „Ruhetag“. „Unterwegs“ zählt nur Abschnitte über der Mindestgeschwindigkeit (Liegezeiten und
  Pausen nicht), Sprünge über 250 km/h und Lücken über 15 Minuten werden übergangen.
- **Fotos:** alle Bilder des Zeitraums (ohne Papierkorb, Archiv nur mit `--archiv`), je Tag
  nummeriert (`T2-05`), Favoriten im Kontaktbogen mit ★. Gewählte Fotos kommen in den Bericht, das
  erste als Titelbild (`--titelbild` für ein anderes); die Bildunterschrift ist die Beschreibung aus
  Immich oder der Ort.
- **Karten:** Übersicht mit allen Tagen (eine Farbe je Tag, Nummer am Start) und je Tag eine Karte
  mit Start, Ziel und den Orten der gewählten Fotos. Kacheln werden unter `~/.cache/reise/kacheln`
  zwischengespeichert; sind sie nicht erreichbar, entsteht die Karte ohne Kartengrund.
- Statt Dawarich: `reise daten … --gpx track1.gpx track2.gpx`.

**Zugänge** (Optionen `immich` und `dawarich`, Adresse und API-Schlüssel): wie WebDAV nur im
Mehrbenutzer-Modus und nur für Administratoren lesbar (`/data/dienste/zugang.json`). Für Dawarich aus
diesem Repository genügt die interne Adresse `http://be60cb4b-dawarich:3000`. Der Immich-Schlüssel
braucht `asset.read`, `asset.view` und `asset.download`.

## Lebenslauf prüfen (`cv-pruefen`)

`cv-pruefen` prüft die Daten eines Lebenslaufs im YAML/CSV-Schema des R-Templates (Skill
bewerbung-cv-pflege), ohne etwas zu ändern:

```
cv-pruefen data_<slug>.yml                                   # nur die YAML
cv-pruefen data_<slug>.yml dkleinhans_cv_<slug>.pdf \
  --skills data_skills_<slug>.csv --anschreiben anschreiben_<slug>.md
```

- **YAML-Fallen:** Ein Bullet mit unzitiertem „: “ liest YAML als Schlüssel-Wert-Paar, eines mit „[“ am
  Anfang als Liste: Die Datei parst, aber der Satz fehlt im PDF. Gemeldet mit Zeilennummer.
- Daten als `"YYYY-MM-DD"` in Anführungszeichen (oder `today`), die festen Überschriften, `info` je
  Station; Platzhalter wie `[TODO: …]` als Warnung.
- **Mit PDF:** Der Anfang jedes Bullets und jede Skill-Zeile muss im PDF-Text stehen (Markdown,
  Ligaturen und Silbentrennung werden ausgeglichen); der CV hat genau 2 Seiten.
- Skills-CSV: Kopfzeile `data;data_lvl;tools;tools_lvl`, 4 bis 6 Zeilen, Level 1 bis 3. Anschreiben: 250
  bis 350 Wörter, als Gedankenstrich nur „-“.

Exit 1 bei Fehlern, sonst 0.

## PDFs prüfen (`pdf-pruefen`)

`pdf-pruefen` prüft ein erzeugtes oder geändertes PDF aus den Koordinaten im PDF statt nach Augenmaß:
Text auf Text, eine Linie durch Text, Text auf einem Bild (z. B. Datum über einer eingesetzten
Unterschrift) und Text am oder über dem Seitenrand. Mit `--vorher` listet es, was sich gegenüber der
alten Fassung geändert hat (Text neu/weg, Bild neu/verschoben). Zu jedem Fund und jeder Änderung
rendert es einen Ausschnitt mit 200 dpi, Fundstellen rot umrandet, bei `--vorher` alt und neu
nebeneinander.

```bash
pdf-pruefen vertrag.pdf                                  # Befunde, Exit 1 bei FEHLER
pdf-pruefen vertrag_v3.pdf --vorher vertrag_v2.pdf       # dazu die Änderungen mit Vorher/Nachher
pdf-pruefen vertrag.pdf --ausschnitt 2:20,180,170,60     # Seite 2, x,y,Breite,Höhe in mm
```

Die Ausschnitte liegen unter `/tmp/pdf-pruefen/<name>/` (oder `-o <ordner>`). Das PDF bleibt
unverändert. Der Skill `sorgfaeltig-arbeiten` schreibt den Aufruf nach jeder PDF-Änderung vor.

## Formulare ausfüllen (`formular`)

`formular` liest Word- und PDF-Formulare aus und schreibt eine ausgefüllte Kopie; die Vorlage
bleibt unverändert. Die Werte stehen in einer YAML-Datei, Schlüssel sind die Kennungen aus
`formular felder`, der Feldname, der Titel oder eine eindeutige Beschriftung.

```bash
formular felder antrag.docx                     # Felder mit Kennung, Art, Beschriftung, Wert
formular ausfuellen antrag.docx werte.yaml --pdf --vorschau   # PNG je Seite in ~/.cache/vorschau
formular ausfuellen antrag.pdf werte.yaml --flach    # PDF-Felder fest in die Seite schreiben
```

```yaml
S1: Max Mustermann
Geburtsdatum: 05.01.1990
S4: true                                   # Kontrollkästchen
P4: {bild: /share/dokumente/unterschrift.png, breite_mm: 45}
```

| Kennung | Feldart |
|---|---|
| `S…` | Word-Inhaltssteuerelemente: Text, Datum, Auswahlliste, Kontrollkästchen, Bild |
| `L…` | alte Word-Formularfelder: Text, Kontrollkästchen, Auswahl |
| `P…` | Platzhalter im Text: `[Name]`, `____` (ab vier Unterstrichen), `☐` (wird zu `☒`) |
| `F…` | ausfüllbare PDF-Felder: Text, Kontrollkästchen, Optionsfelder, Listen; Bild an Feldposition |

Unbekannte Schlüssel, ungültige Optionen oder falsche Typen brechen ab, bevor etwas geschrieben
wird. Gefüllte Werte verlieren Platzhalter-Formatierung und Hervorhebung. `.doc`, `.odt` vorher
mit `soffice --headless --convert-to docx` umwandeln; PDFs ohne Felder (Scans) werden nicht
unterstützt. Beispiele und Selbsttest unter `/usr/local/share/formular/`.

## Fotos bearbeiten (`foto`)

`foto` sichtet, begradigt, schneidet nach Bildtyp zu, passt Looks an und retuschiert dezent. Es ist
dieselbe Bildbearbeitung wie in der App Foto MCP. Originale werden nie überschrieben: Ergebnisse
stehen als `<name>_final.jpg` in `final/` neben dem Bild, dazu ein Protokoll und ein Kontaktbogen.
Vorschauen sind JPEG-Dateien (Pfad steht in der Ausgabe).

```bash
foto sichten /share/fotos/salzburg                  # EXIF, Schärfe, Bildtyp, Kopien, Kontaktbogen
foto neigung /share/fotos/salzburg/DSC01234.JPG     # Schräglage und Bildtyp messen
foto vorschau DSC01234.JPG DSC01234.JPG --winkel 0,-1.6   # Kandidatwinkel mit Hilfslinien vergleichen
foto optimieren /share/fotos/salzburg --winkel DSC01234=-1.6 --format DSC01240=4:5 --rezept herbst
foto anpassen final/DSC01234_final.jpg --regler struktur=20,himmel.helligkeit=-15 --effekte DSC01234_final=bw
foto retusche final/DSC01250_final.jpg --staerke 0.5
foto aussortieren DSC01235.JPG DSC01236.JPG          # nach _aussortiert/ verschieben
foto info                                           # Regler, Bereiche, Effekte, Formate, Bildtypen
```

`NAME` in `--winkel`, `--format`, `--mitte`, `--typ`, `--effekte` ist der Dateiname ohne Endung.
Rezepte (`foto rezept-speichern NAME datei.json`) liegen unter `~/.config/foto/rezepte`
(anders mit `FOTO_REZEPTE`).

## Flaschenetiketten mit EAN (`etikett`)

`etikett` setzt einen EAN-13-Barcode in das Etikett (SVG), rendert den A4-Bogen Avery Zweckform
L7166 (6 Etiketten, 300 dpi), liest alle sechs Barcodes zur Kontrolle und setzt den Bogen in die
Word-Vorlage mit den Textfeldern. Arbeitsordner ist `/share/hannesbraeu/drive/Marketing/Print/Etiketten/etikett_l7166`
(anders mit `--ordner` oder `ETIKETT_ORDNER`):

| Ordner | Inhalt |
|---|---|
| `01_etiketten/` | `etikett_l7166_<sorte>_<03\|05>.svg` je Sorte und Flaschengröße |
| `02_zweckform/` | fertige Bögen `bogen_l7166_<sorte><03\|05>.png` |
| `03_templates/` | Vorlagen `AZ-l7166_vorlage_<03\|05>.docx`, Ergebnisse `AZ-l7166_<sorte>_<03\|05>.docx` |

```bash
etikett komplett pils 03 0640813463328              # alles in einem Schritt
etikett vergleichen 02_zweckform/bogen_l7166_pils03.png 02_zweckform/referenz.png
```

Das Barcode-Feld ist das Rechteck `rect592` (bzw. das erste Rechteck in der Gruppe `ean`), sonst
mit `--feld`. Vorhandene Bögen und Word-Dateien werden nur mit `--force` ersetzt; die alte Fassung
bleibt dann mit Zeitstempel daneben liegen. Schriften im Etikett müssen unter `/share/fonts` oder
`~/work/fonts` liegen, wenn das SVG Text statt Pfaden enthält.

## Grafik, Fotos und PDF ohne Fenster (`craft_apps`)

Mit der Option `craft_apps` lädt die App die Kommandozeilen von VectorCraft, PhotoCraft, PdfCraft,
LightCraft und SolidCraft ins Terminal. Sie laufen ohne Fenster, lesen und schreiben dieselben Dateien wie das Terminal (mit
dessen Schreibrechten) und nehmen Schriften aus `/share/fonts` und `~/work/fonts`. Ein Modell
arbeitet damit direkt im Terminal, ohne den Umweg über die App ArtCraft MCP.

| Befehl | Wofür |
|---|---|
| `vectorcraft-cli` | Vektorgrafik: `.vectorcraft`, `.svg`, `.pdf`, `.ai`, `.eps`, `.dxf` u. a. |
| `photocraft-cli` | Bildbearbeitung mit Ebenen: `.pcraft`, `.psd`, `.png`, `.jpg`, `.tif`, `.webp` |
| `pdfcraft-cli` | PDF: Infos, Text, Seiten rendern, zusammenfügen, teilen, bearbeiten |
| `lightcraft-cli` | Fotos und RAW entwickeln (`.jpg`, `.dng`, `.cr3`, `.arw`, `.nef` u. a.): Belichtung, Begradigen, Perspektive, Flecken entfernen, HDR und Panorama, Export |
| `solidcraft-cli` | Parametrisches 3D-CAD: Bauteile aus Befehlsskripten, Ansichten (`snapshot`), Renderbilder (`render`), technische Zeichnungen mit Ansichten und Maßen als PDF, SVG, PNG oder DXF, Export STEP, STL, 3MF, OBJ, glTF |

```bash
vectorcraft-cli info etikett.vectorcraft            # Objekte, Schriften (fehlende?), Warnungen als JSON
vectorcraft-cli commands > befehle.json             # Katalog aller Befehle mit Parametern
vectorcraft-cli run --in etikett.vectorcraft --commands schritte.json \
  --export etikett.vectorcraft --export /tmp/vorschau.png --ppi 150
vectorcraft-cli convert logo.svg logo.pdf
photocraft-cli info foto.psd
pdfcraft-cli render plan.pdf --page 1 --dpi 100 --out /tmp/seite1.png
lightcraft-cli commands > lc_befehle.txt            # alle Befehle mit Parametern
lightcraft-cli run --import foto.jpg develop.auto crop.autoStraighten \
  app.export path=/tmp/foto_lc.jpg longEdge=2048     # eine JSON-Zeile je Befehl
lightcraft-cli render foto.dng -o foto.jpg --set light.exposure=0.5 --size 3000
solidcraft-cli skill solidcraft-modeling            # Anleitung für Modelle (Befehle, Ablauf), vor dem ersten Skript lesen
solidcraft-cli run teil.json --save teil.sc --out teil.step --out teil.stl
solidcraft-cli snapshot teil.sc --out /tmp/ansicht.png --width 1200 --height 900
solidcraft-cli render teil.sc --out /tmp/render.png --width 1200 --height 900
solidcraft-cli run plan.json --in teil.sc --save teil.sc   # drawing.create {"standard_views": true},
                                                    # drawing.dimension.from_model, drawing.export {"format": "pdf", "path": …}
```

SolidCraft stammt nicht von ArtCraft, sondern von Tangency Labs (`tangency-labs/solidcraft`), und ist
noch jung (fast täglich neue Versionen). Es ist ein großer Download (rund 160 MB, entpackt gut 400 MB).
`solidcraft-cli skill` listet die mitgelieferten Anleitungen für Modelle (Modellieren, Prüfen,
Blech, Mechanik). Zeichnungen aus `drawing.export` mit `pdf-pruefen` prüfen: Rahmen und Schriftfeld
der Zeichnung erzeugen dort Meldungen am Rand und an Feldlinien, die zur Vorlage gehören.

`lightcraft-cli run --import` arbeitet ohne Bibliothek: Das Original bleibt unverändert, Ergebnis ist
nur, was `app.export` schreibt. Gerechnet wird auf dem Prozessor (Meldung `rendering on the CPU` im
Protokoll ist normal).

**Schutz (`craft-schutz`):** Die Befehle in `/usr/local/bin` sind kleine Wrapper, die das Programm über
`craft-schutz` starten. Die Programme überschreiben vorhandene Dateien sonst ohne Rückfrage, auch die
Eingabedatei. Deshalb:

- Jede vorhandene Datei, in die ein Aufruf schreibt (`--out`, `-o`, `--export`, `--save`, `--json-out`,
  `path=…`, Pfade in `--params`, Schritte-Dateien und `solidcraft-cli`-Skripten, Ziel von `convert`), wird vorher nach `~/.craft-sicherungen/<Zeit>/`
  kopiert, außer unter `/tmp`. Sicherungen älter als 14 Tage fallen weg.
- `convert` in die Eingabedatei selbst wird abgelehnt.
- `vectorcraft-cli`: Text in Pfade (`--outline-text`, `type.createOutlines`) nur, wenn `info` keine
  Schrift als fehlend meldet, sonst würde die Ersatzschrift eingebrannt. Bewusst mit Ersatzschrift:
  `--fehlende-schriften-ok` anhängen.
- `vectorcraft-cli`: PNG, JPG, WebP und TIFF ohne `--background` bekommen weißen Hintergrund.

`run` öffnet die Datei, führt die Befehle der Reihe nach aus (`schritte.json` als JSON-Liste von
`{"command": "document.find", "params": {...}}`, z. B. `document.find`, `layer.delete`,
`clipboard.importSvg`, `object.transform`) und schreibt jedes `--export` im Format seiner Endung.
Jeder Schritt gibt ein JSON-Ergebnis aus. Zwischen zwei Aufrufen bleibt nichts offen: Was erhalten
bleiben soll, gehört als `--export <datei>.vectorcraft` in denselben Aufruf. Vor Änderungen an einer
bestehenden Datei eine Kopie anlegen. Vorschauen nach `/tmp` oder `~/.cache/vorschau` schreiben, nicht
neben die Datei.

Die Programme werden beim Start im Hintergrund in derselben Version wie in ArtCraft MCP geladen,
gegen die Prüfsummen des Releases geprüft und nach `/data/craft` gelegt (zusammen gut 550 MB,
nur die gewählten; LightCraft und SolidCraft haben eigene Versionen). Fortschritt und Fehler stehen im App-Protokoll unter `[craft]`. Ist eine
Kommandozeile kurz nach dem Start noch nicht da, läuft der Download noch. Von Hand (als root):
`terminal-craft vectorcraft photocraft pdfcraft lightcraft`.

## Werkzeuge für Open WebUI prüfen (`werkzeug-pruefen`)

Arbeitsbereich-Werkzeuge (Open WebUI → Arbeitsbereich → Werkzeuge) sind Python-Dateien mit einer
Klasse `Tools`, die Open WebUI im eigenen Prozess lädt. Modelle schreiben sie im Terminal, prüfen sie
mit `werkzeug-pruefen` und geben die Import-Datei weiter; importieren kann nur, wer in Open WebUI
Werkzeuge anlegen darf.

```bash
cp /usr/local/share/vorlagen/owui-werkzeug/rest_api.py ~/work/mein_api.py   # Vorlage
werkzeug-pruefen ~/work/mein_api.py                                         # prüfen wie Open WebUI
werkzeug-pruefen ~/work/mein_api.py --aufruf mein_api --argumente '{"methode": "GET", "pfad": "/v1/x"}' \
  --ventile ~/work/ventile.json                                             # Probeaufruf
werkzeug-pruefen ~/work/mein_api.py --json                                  # Import-Datei mein_api.json
```

Fehler (Rückgabe 1): kein `self.valves = self.Valves()` im `__init__` (dann setzt Open WebUI die
Ventile nicht), `get_valves()`, fehlende Typangaben, Docstrings im Google-Stil (Open WebUI liest nur
`:param name:`), Geheimnisse im Code oder als Vorgabe eines Ventils. Hinweise: blockierende Aufrufe,
öffentliche Hilfsmethoden (werden zu Werkzeugen), Schemas über 400 Zeichen (bei eingeschalteter
Werkzeugsuche zurückgehalten). Schlüssel für den Probeaufruf nur in einer Datei übergeben, nicht auf
der Befehlszeile.


## Mehrbenutzer (Familie)

Mit **Mehrbenutzer** bekommt jeder Open-WebUI-Nutzer im Terminal ein eigenes Linux-Konto
(Open Terminal, `OPEN_TERMINAL_MULTI_USER`). Die App ergänzt:

| | Administratoren (`admin_users`) | alle anderen |
|---|---|---|
| Home | bisheriges Home `/data/home` (mit `~/work`, `~/.venv`, Vorlagen) | eigenes Home `/data/homes/<konto>`, nur für sie selbst, bleibt bei Updates und im Backup |
| `/share` | wie bisher, inklusive Arbeitsordner, beschreibbarer Ordner und aller Arbeitsbereiche | gesperrt, außer dem eigenen **Arbeitsbereich** und `gemeinsam/` im Familienordner |
| Datei-Werkzeuge (lesen, schreiben, suchen) | ohne Einschränkung | nur Home, Arbeitsbereich, `gemeinsam/` und Systempfade zum Lesen |
| Speicher | unbegrenzt | `quota_gb` (Standard 10 GB) für Home und Arbeitsbereich zusammen |
| Python-/R-Pakete | ja | ja (nur lesen) |

### Arbeitsbereiche

```
/share/<family_dir>/            z. B. /share/owuiusers
├── gemeinsam/                  alle Nicht-Administratoren lesen und schreiben
└── <konto>/                    nur dieses Konto, "user" (Datei-Werkzeuge), Administratoren
    ├── dokumente/              Ablage, wie /share/dokumente     → ~/dokumente
    ├── inbox/                  Chat-Anhänge                     → ~/inbox
    └── work/                   Zwischenstände                   → ~/work
```

Im Home liegen Links mit denselben Namen (`~/dokumente`, `~/inbox`, `~/work`, `~/gemeinsam`; `~/familie`
zeigt wie bisher auf den gemeinsamen Ordner). Skills können so für alle Nutzer dieselbe Struktur
erwarten; welche Ordner gelten, nennt der Arbeitsbereich-Hinweis im Systemprompt.

Beim ersten Start mit 0.17.7.6 stellt die App einen bestehenden Familienordner um: die alten
Rechte aller Konten auf den ganzen Ordner entfallen, lose Einträge werden nach `gemeinsam/`
verschoben (nichts wird überschrieben; gibt es den Namen dort schon, bleibt der Eintrag liegen
und das Protokoll meldet ihn). Danach liegt `.struktur` im Familienordner.

### Datei-Werkzeuge

Open Terminal führt Befehle unter dem Konto des Nutzers aus, liest und schreibt Dateien über
seine Datei-API aber selbst, als `user`. Ohne Zutun prüft es dabei nur, dass niemand in ein fremdes
Home unter `/home` greift. Die App ersetzt diese Prüfung (`/usr/local/lib/open-terminal-app/ot_schutz.py`):
Für Nicht-Administratoren sind nur Home, eigener Arbeitsbereich, `gemeinsam/` und Systempfade
(`/usr`, `/opt`, `/etc`) erlaubt. Geprüft wird der echte Pfad, ein Link im Home führt also nicht
hinaus. Ein Selbsttest beim Bau prüft das gegen die eingebaute Open-Terminal-Version; ohne aktiven
Schutz startet die App im Mehrbenutzer-Modus nicht.

### Speicher

Etwa jede Minute misst die App Home und Arbeitsbereich jedes Nicht-Administrators. Über
`quota_gb`:

- liegt `.speicher-voll` im Arbeitsbereich (mit belegter Größe),
- die Datei-Werkzeuge nehmen nichts Neues an (Löschen geht),
- die Shell darf im Arbeitsbereich nur noch lesen,
- Open WebUI legt keine Chat-Anhänge mehr ab.

Ist wieder Platz, hebt die App das innerhalb einer Minute auf. Die Grenze ist weich: Ein großer
Download kann sie bis zur nächsten Messung überschreiten, und ins eigene Home kann die Shell
weiter schreiben (Besitzer). `quota_gb: 0` schaltet die Grenze ab.

### Hinweise

- **Nutzer-ID** für `admin_users`: steht in jedem Modell-Export als `user_id` (dein eigenes Modell), nicht die OAuth-ID.
- Konten heißen nach den ersten 8 Zeichen der ID (vorne `u`, wenn sie mit einer Ziffer beginnt) und behalten ihre UID über Neustarts (ab 20000).
- Neue Einträge direkt unter `/share` sperrt die App für Nicht-Administratoren innerhalb etwa einer Minute.
- Ausschalten entfernt die Rechte-Einträge wieder; die Homes unter `/data/homes` und die Arbeitsbereiche bleiben.
- **Kein harter Schutz**: Alle teilen Rechner, Prozessliste und Netz; Open Terminal selbst nennt den Modus „keine Sicherheitsgrenze“. Für Familie und gute Bekannte reicht das, für Fremde nicht.
- `options.json` (mit Schlüsseln und Passwörtern) ist nur für root lesbar.

## WebDAV (nur Administratoren)

Unter **WebDAV** Adresse, Benutzername und Passwort eintragen (bei Nextcloud am besten ein
App-Passwort: Einstellungen → Sicherheit, jederzeit widerrufbar). Die App legt daraus ein Ziel für
[rclone](https://rclone.org/webdav/) an:

```
rclone ls nextcloud:Dokumente
rclone copy nextcloud:Dokumente/rechnung.pdf ~/work/
rclone copy ~/work/bericht.pdf nextcloud:Berichte/
```

- Eingerichtet wird es **nur im Mehrbenutzer-Modus mit Administratoren**. Ohne Mehrbenutzer arbeiten
  alle Open-WebUI-Nutzer (auch die Familie über ihre Modelle) im selben Konto und könnten den Zugang
  lesen; die App richtet ihn dann nicht ein und schreibt eine Warnung ins Protokoll.
- Die Zugangsdaten liegen in `/data/webdav/rclone.conf` (root, Leserecht per ACL nur für die Konten der
  Administratoren), im Home nur ein Link `~/.config/rclone/rclone.conf`. Andere Konten und die
  Datei-Werkzeuge (Konto `user`) kommen nicht hinein.
- Das Passwort steht dort nur verschleiert (rclone `obscure`), nicht verschlüsselt: Ein Modell in
  deiner Sitzung kann es auslesen. Daher ein eigenes App-Passwort mit nur den nötigen Rechten.
- Adresse leeren = Zugang wird beim nächsten Start entfernt.

**Zweites WebDAV** nimmt einen weiteren WebDAV-Speicher mit denselben Feldern auf, z. B. beim
Umzug von einer Nextcloud auf eine andere: alte unter **WebDAV** (Name `fleki_cloud`), neue unter
**Zweites WebDAV** (Name `ddsk_cloud`):

```
rclone copy fleki_cloud: ddsk_cloud: --dry-run -v      # erst ansehen
rclone copy fleki_cloud: ddsk_cloud: --transfers 4 -P  # dann kopieren
```

**mailbox.org Drive** steht als weiteres Ziel unter **mailbox.org Drive**: E-Mail-Adresse und ein
Anwendungspasswort vom Typ „WebDAV-Client“ (mailbox.org → Einstellungen → Sicherheit). Name
z. B. `mbox`:

```
rclone lsd mbox:
rclone copy mbox:Userstore/David/Scans/brief.pdf /share/mbox/inbox/
```

## Google Drive (nur Administratoren)

Eine **geteilte Ablage** (Shared Drive) in Google Drive als rclone-Ziel, über einen
Service-Account. Der Service-Account sieht nur, wofür er freigegeben ist – hier nur diese eine
Ablage, nicht das persönliche Drive.

Einmalig einrichten:

1. In der Google Cloud Console im Projekt (dasselbe wie für Google Workspace MCP geht) unter
   **APIs & Dienste → Bibliothek** die **Google Drive API** aktivieren.
2. **IAM & Verwaltung → Dienstkonten → Dienstkonto erstellen**, z. B. `terminal-drive`, keine
   Projektrollen vergeben.
3. Beim Dienstkonto **Schlüssel → Schlüssel hinzufügen → Neuen Schlüssel erstellen → JSON**. Die
   Datei wird heruntergeladen.
4. In Google Drive die geteilte Ablage öffnen → **Mitglieder verwalten** → die `client_email` des
   Dienstkontos mit der Rolle **Mitbearbeiter** (Content manager) hinzufügen.
5. In der App unter **Google Drive**: Name (z. B. `hbdrive`), die ID der Ablage (aus der Adresse
   `drive.google.com/drive/folders/<ID>`) und den **Inhalt** der JSON-Datei eintragen. Die Datei
   danach löschen.

```
rclone lsd hbdrive:
rclone copy hbdrive:Marketing/Print/Etiketten/etikett_l7166 /share/hannesbraeu/drive/Marketing/Print/Etiketten/etikett_l7166
rclone copy /share/hannesbraeu/drive/Marketing/Print/Etiketten/etikett_l7166/bogen.docx hbdrive:Marketing/Print/Etiketten/etikett_l7166/
```

- Wie bei WebDAV **nur im Mehrbenutzer-Modus mit Administratoren**, in derselben Datei
  `/data/webdav/rclone.conf` mit denselben Rechten.
- Der Schlüssel steht dort im Klartext: Ein Modell in deiner Sitzung kann ihn lesen. Er gibt nur
  Zugriff auf die freigegebene Ablage; bei Verdacht in der Cloud Console löschen und neu erstellen.
- `rclone sync` und `rclone delete` löschen auf dem Drive; gelöschte Dateien liegen 30 Tage im
  Papierkorb der Ablage. Lieber `rclone copy`.
- ID leeren = Zugang wird beim nächsten Start entfernt.
