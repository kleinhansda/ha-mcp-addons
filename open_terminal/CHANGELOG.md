# Änderungen

## 0.19.4.8 (2026-12-29)

- PhotoCraft-Kommandozeile (craft_apps) 0.24.6 → 0.25.0

## 0.19.4.7 (2026-12-28)

- **Dateien aus dem Chat öffnen wieder.** Der Knopf „Öffnen“ an einer Datei im Chat meldete „Datei konnte
  nicht gelesen werden“ und öffnete zwei Tabs, sobald die Datei außerhalb des Homes lag (z. B. unter
  `/share/dokumente`). Der Dateibrowser ist jetzt nicht mehr auf das Home begrenzt. An den Zugriffsrechten
  ändert sich nichts.

## 0.19.4.6 (2026-12-26)

- SolidCraft-Kommandozeile (craft_apps) 0.68.0 → 0.73.0

## 0.19.4.5 (2026-12-25)

- LightCraft-Kommandozeile (craft_apps) 0.23.0 → 0.24.0

## 0.19.4.4 (2026-12-23)

- Neu: `reise` für Reiseberichte (Segeltörn, Motorrad, Auto, Rad, zu Fuß, gemischt). Strecken aus
  Dawarich (oder GPX) je Tag mit Strecke, Zeit in Bewegung, Tempo und Ortsnamen; Fotos des Zeitraums
  aus Immich mit Kontaktbögen je Tag zum Auswählen; Karten mit OpenStreetMap, bei Segeltörns mit
  OpenSeaMap-Seezeichen; `reise bericht` schreibt `reise.md` für `dokument`, beginnend mit der
  Zusammenfassung als Tabelle. Selbsttest beim Bau mit Ersatzservern.
- Neue Optionen `immich` und `dawarich` (nur für Administratoren lesbar, wie WebDAV).

## 0.19.4.3 (2026-12-22)

- `dokument`: neue Art `analyse` für Analyse-Berichte aus Quarto mit R oder Python. Code und
  Meldungen aus (im HTML eingeklappt), nummerierte Abschnitte, Diagramme in Textbreite, Steckbrief
  (Fragestellung, Daten, Datenstand). Hausstil für Diagramme und Tabellen wird automatisch geladen:
  ggplot2-Theme und Farben bzw. matplotlib-Stil, deutsche Zahlen, `tabelle()`, `sitzungsinfo()`.
  Muster `beispiele/analyse.qmd` (R) und `analyse-py.qmd` (Python), beide im Selbsttest beim Bau.
  Andere Arten bleiben unverändert.

## 0.19.4.2 (2026-12-22)

- VectorCraft-Kommandozeile (craft_apps) 0.26.0 → 0.27.0

## 0.19.4.1 (2026-12-20)

- **Neu in `craft_apps`: `solidcraft`** lädt `solidcraft-cli` 0.68.0 (SolidCraft von Tangency Labs,
  parametrisches 3D-CAD): Bauteile aus Befehlsskripten, Ansichten und Renderbilder als PNG, technische
  Zeichnungen mit Ansichten und Maßen als PDF/SVG/DXF, Export STEP/STL/3MF. Geprüft gegen die
  Prüfsummen des Releases; die Version hält `update_versions.py` aktuell.
- `terminal-craft` kennt eine fünfte Spalte mit dem Release-Repo (für Apps außerhalb von storytold).
- `craft-schutz` sichert zusätzlich `--save`, `--json-out`, `--profile-out` und Zielpfade in
  `solidcraft-cli`-Skripten und `exec`-Parametern (z. B. `drawing.export {"path": …}`).

## 0.19.4 (2026-12-20)

- VectorCraft-Kommandozeile (craft_apps) 0.25.3 → 0.26.0
- Open Terminal 0.19.3 → 0.19.4, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.19.4)

## 0.19.3.2 (2026-12-17)

- **Neu: `pdf-pruefen`** prüft PDFs aus den Koordinaten statt nach Augenmaß: Text auf Text, Linie
  durch Text, Text auf Bild, Seitenrand; mit `--vorher` die Änderungen gegenüber der alten Fassung.
  Zu jedem Fund ein Ausschnitt mit 200 dpi (rot markiert, bei `--vorher` alt und neu nebeneinander).
  Anlass: ein Modell setzte ein Datum auf das Etikett „Ort, Datum“ und hielt die Seitenvorschau
  (80 dpi) für in Ordnung. pdfplumber kommt dafür in die venv von `formular`; Selbsttest beim Bau.

## 0.19.3.1 (2026-12-16)

- **`dokument`: neue Art `vertrag`** für Vereinbarungen und Verträge. Vertragsparteien aus `parteien`
  unter dem Titel, Unterschriftenfelder aus `unterschriften` am Ende (zu zweit nebeneinander; Ort und
  Datum vorgegeben oder als Linie zum Ausfüllen, Unterschrift als Bild oder Platz, Linie, Rolle und
  Name), in PDF, Word und HTML. Im Vertrag: Titel 18 pt, Untertitel und Text 10,5 pt, Abschnitte 11,5 pt, Unterabschnitte
  10,5 pt (fett). Das Datum steht nur
  bei den Unterschriften, nicht über dem Titel und nicht in der Fußzeile. Muster
  `beispiele/vertrag.md`. Bisher mussten Unterschriften mit Bild und `* * *` nachgebaut werden; das
  ergab eine Linie über die ganze Seitenbreite.
- **`nummeriert: true` zeigt die Nummern jetzt auch:** Die Überschriften wurden bisher ohne Nummer
  gesetzt.

## 0.19.3 (2026-12-16)

- Open Terminal 0.19.2 → 0.19.3, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.19.3)

## 0.19.2.3 (2026-12-15)

- **Hochgeladene Dateien im Home der Administratoren beschreibbar:** Was ein Administrator in Open WebUI ins
  Home lädt (Dateiablage des Terminals), war danach für die Datei-Ansicht nur lesbar: Die Datei-API läuft als
  `user`, gibt die Datei nach dem Hochladen dem Konto des Administrators, und `user` blieb nur die Gruppe mit
  Leserecht. `user` bekommt in `/data/home` jetzt einen eigenen ACL-Eintrag (auch als Vorgabe für neue
  Dateien). Bestehende Dateien werden beim nächsten Start repariert.

## 0.19.2.2 (2026-12-14)

- **TinyTeX vor dem System-LaTeX:** Liegt ein TinyTeX im Home (`~/.TinyTeX`), steht es in der Shell
  (`/etc/profile.d/zz-tinytex.sh`) und in R (`Rprofile.site`, auch für `Rscript`) vor dem minimalen LaTeX
  des Images. Rendern mit rmarkdown braucht damit kein `export PATH=…` mehr (vorher fehlte z. B. lmodern).

## 0.19.2.1 (2026-12-14)

- **Schutz um die ArtCraft-Kommandozeilen (`craft-schutz`):** `terminal-craft` legt statt Links Wrapper an.
  Vorhandene Zieldateien werden vor dem Überschreiben nach `~/.craft-sicherungen/` kopiert, `convert` in
  die Eingabedatei wird abgelehnt, Text in Pfade nur ohne fehlende Schriften (sonst
  `--fehlende-schriften-ok`), Rasterbilder aus VectorCraft bekommen weißen Hintergrund. Vorhandene Links
  werden beim nächsten Start ersetzt, fremde Dateien gleichen Namens bleiben stehen.
- **`cv-pruefen`:** prüft Lebenslauf-YAML, Skills-CSV und Anschreiben des R-Templates und gleicht sie mit
  dem gerenderten PDF ab. Findet unter anderem Bullets, die YAML wegen eines unzitierten „: “ als
  Schlüssel-Wert-Paar liest und die deshalb im PDF fehlen.

## 0.19.2 (2026-12-14)

- LightCraft-Kommandozeile (craft_apps) 0.22.0 → 0.23.0
- Open Terminal 0.19.1 → 0.19.2, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.19.2)

## 0.19.1.2 (2026-12-13)

- **LightCraft im Terminal:** `craft_apps` kennt jetzt auch `lightcraft` (0.22.0). `lightcraft-cli`
  entwickelt Fotos und RAW-Dateien ohne Fenster: automatische Belichtung, Begradigen, Perspektive,
  Flecken entfernen, HDR und Panorama, Export. Neue Versionen übernimmt die Versionsprüfung wie bei den
  anderen Kommandozeilen.

## 0.19.1.1 (2026-12-13)

- **VectorCraft, PhotoCraft und PdfCraft im Terminal** (neue Option `craft_apps`, Standard: keine).
  Die gewählten Kommandozeilen `vectorcraft-cli`, `photocraft-cli` und `pdfcraft-cli` lädt die App
  beim Start im Hintergrund in derselben Version wie ArtCraft MCP, prüft sie gegen die Prüfsummen des
  Releases und legt sie nach `/data/craft` (nicht im Backup). Sie laufen ohne Fenster mit den
  Schreibrechten des Terminals, z. B. für Etiketten unter `/share/hannesbraeu`. Abwählen entfernt sie.
- Schriften aus `/share/fonts` und `~/work/fonts` findet jetzt jedes Programm im Terminal über
  fontconfig, nicht nur `etikett`.

## 0.19.1 (2026-12-11)

- Open Terminal 0.19.0 → 0.19.1, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.19.1)

## 0.19.0.2 (2026-12-07)

- **R-Pakete aus `r_packages` werden wieder gefunden.** Die App installierte sie mit
  `Rscript --vanilla`, das `/etc/R/Renviron.site` nicht liest. Sie landeten deshalb in
  `~/R/<Plattform>-library/<Version>` statt in `~/R/library`, und `library(kableExtra)` meldete im
  Terminal „there is no package“. Der nächste Start installiert sie in `~/R/library`. Der alte
  Ordner bleibt liegen und kann gelöscht werden.
- Mehrbenutzer: Konten ohne Administratorrechte sehen die R-Pakete der App jetzt auch
  (`R_LIBS_SITE`, nur lesen). Die Leserechte darauf setzte die App schon.
- **Vorschaubilder nicht mehr neben dem PDF.** `dokument --vorschau` und `formular --vorschau`
  legten je Seite eine PNG-Datei in den Ordner des Dokuments, also auch in Ablagen wie
  /share/dokumente. Die Vorschau landet jetzt in `~/.cache/vorschau`. Dort werden ältere Seiten
  desselben Dokuments und Vorschauen, die älter als 7 Tage sind, entfernt.

## 0.19.0.1 (2026-12-07)

- **Mehrbenutzer: Administratoren dürfen /share wieder lesen und durchgehen.** Steht /share auf
  0770 (Besitzer 1000, „andere“ ohne Rechte), scheiterten alle Datei-Werkzeuge des Administrators
  unter ~/work, etwa Hochladen im Datei-Browser von Open WebUI mit „Upload fehlgeschlagen“
  (`mkdir -p` als Konto des Administrators, Exit 1). Die App setzt jetzt für Administratoren einen
  ACL-Eintrag `r-x` auf /share; Nicht-Administratoren behalten nur `--x`.

## 0.19.0 (2026-12-07)

- Open Terminal 0.18.9 → 0.19.0, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.19.0)

## 0.18.9.1 (2026-12-02)

- **Sicherheit, Mehrbenutzer: neue Konten wieder mit UIDs ab 20000.** Open Terminal vergibt seit
  0.18 die UIDs neuer Konten selbst ab 1000 und übergeht damit die Untergrenze der App. Ein neues
  Konto konnte so die UID des Besitzers von Dateien unter /share bekommen und diese trotz Sperre
  lesen (im Test: Familie liest /share/geheim). Bestehende Konten behalten ihre UID; betroffen waren
  nur Konten, die seit dem Update auf 0.18.9 neu angelegt wurden.
- **Neue Option „Coding-Agenten“, Vorgabe: aus.** Das Image von Open Terminal bringt Claude Code und
  Codex mit; Open WebUI fragt sie bei jedem Öffnen ab und bietet sie an, auch Nicht-Administratoren
  im Mehrbenutzer-Modus. Ohne Konto beim jeweiligen Anbieter funktionieren sie nicht. In der Option
  die erlaubten Agenten eintragen, um sie wieder anzubieten.

## 0.18.9 (2026-12-02)

- Open Terminal 0.17.22 → 0.18.9, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.18.9)

## 0.17.22.1 (2026-11-24)

- **`werkzeug-pruefen` prüft mehr:** `class Valves` außerhalb von `class Tools` (Werkzeug lädt sonst
  nicht), Dateizugriff ohne Pfadprüfung (Fehler: ein Werkzeug läuft im Open-WebUI-Prozess und könnte
  jede Datei des Servers lesen), API-Aufrufe ohne Quellenangabe zur Doku (Hinweis), Funktionen zum
  Senden, Veröffentlichen oder Löschen ohne Freigabeprüfung (Hinweis). Test in CI.

## 0.17.22 (2026-11-23)

- Open Terminal 0.17.21 → 0.17.22, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.17.22)

## 0.17.21.1 (2026-11-22)

- Neu: Option **Zweites WebDAV** – ein weiteres WebDAV-Ziel für rclone, z. B. die neue Nextcloud
  neben der alten beim Umzug. Gleiche Regeln wie WebDAV (nur Mehrbenutzer, nur Administratoren).

## 0.17.21 (2026-11-21)

- Open Terminal 0.17.20 → 0.17.21, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.17.21)

## 0.17.20.5 (2026-11-19)

- Neu: Option **mailbox.org Drive** – zweites WebDAV-Ziel für rclone neben Nextcloud, gleiche
  Regeln wie WebDAV.
- Test: Warnung ohne Mehrbenutzer nennt jetzt WebDAV und Google Drive.

## 0.17.20.4 (2026-11-19)

- Neu: Option **Google Drive** – eine geteilte Ablage in Google Drive als rclone-Ziel für die
  Administratoren, über einen Service-Account mit Zugriff nur auf diese Ablage. Wie WebDAV nur im
  Mehrbenutzer-Modus, in derselben Datei mit denselben Rechten.
- `etikett`: Arbeitsordner jetzt `/share/hannesbraeu/drive/Marketing/Print/Etiketten/etikett_l7166`
  (Spiegel des Drive-Ordners, per rclone geholt).

## 0.17.20.3 (2026-11-19)

- Neu: `foto` – Fotos sichten, Schräglage messen, begradigen, nach Bildtyp zuschneiden, Looks wie in
  Snapseed (Regler, Bereiche, Rezepte, Effekte), Hautretusche, aussortieren. Dieselbe
  Bildbearbeitung wie die App Foto MCP (OpenCV, MediaPipe, Objekt- und Szenenmodell, feste
  Versionen mit Prüfsummen), als Befehl im Terminal; Vorschauen und Kontaktbögen als JPEG-Dateien.
- Neu: `etikett` – Flaschenetikett (Avery Zweckform L7166) mit EAN-13-Barcode aus SVG bis zur
  Word-Druckvorlage: Barcode ins Feld setzen, A4-Bogen mit 6 Etiketten rendern, alle Barcodes lesen
  (zxing-cpp), Bild in die Vorlage setzen. Ohne Grafikprogramm.

## 0.17.20.2 (2026-11-19)

- Neu: `werkzeug-pruefen` prüft Arbeitsbereich-Werkzeuge für Open WebUI so, wie Open WebUI sie
  lädt (Klasse `Tools`, `self.valves`, Typangaben, `:param`-Docstrings, Geheimnisse, blockierende
  Aufrufe, Schemagröße), ruft Funktionen probeweise auf und schreibt die Import-Datei.
- Neue Vorlage `owui-werkzeug/rest_api.py`: REST-API mit Schlüssel im Ventil, freigegebenen Pfaden
  und vielen Aufrufen in einem Werkzeugschritt.

## 0.17.20.1 (2026-11-17)

- `dokument` setzt jetzt mit Quarto 1.12.2 (Pandoc, Typst und Deno im Paket, feste Version mit
  Prüfsumme). Die Vorlagen sind eine Quarto-Erweiterung (`/usr/local/share/dokumente/_extensions/dokument`),
  auch für eigene Quarto-Projekte; `quarto` und `typst` gibt es als Befehle. Briefe und
  Anschreiben im PDF sind unverändert; das Python-Paket `typst` entfällt.
- Absender je Person: `~/dokumente/absender/ich.yaml` (Administratoren `/share/dokumente/absender/`)
  ist der Standard für Briefe und Anschreiben; fehlt er, bricht `dokument` mit Hinweis ab, statt
  einen fremden Absender zu nehmen. Stil `hannesbraeu` nur mit eigenem `hannesbraeu.yaml`.
- Neue Art `reise` (Reisebericht mit Titelbild, Zeitraum, Orten, Fotos) und `titelbild` für Berichte.
- Eingabe auch als `.qmd` (Code wird ausgeführt); Bilder relativ oder mit absolutem Pfad.
- HTML für Briefe und Anschreiben mit Kopf, Anschrift, Infoblock und Gruß (vorher nur der Text);
  Berichte in HTML und Word zeigen Untertitel und Autor. Tabellen im PDF linksbündig wie vorgesehen,
  Untertitel im Bericht nicht mehr auf der Akzentlinie.

## 0.17.20 (2026-11-16)

- Open Terminal 0.17.17 → 0.17.20, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.17.20)

## 0.17.17 (2026-11-15)

- Open Terminal 0.17.8 → 0.17.17, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.17.17)

## 0.17.8 (2026-11-14)

- Open Terminal 0.17.7 → 0.17.8, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.17.8)

## 0.17.7.6 (2026-11-13)

- Mehrbenutzer: Datei-Werkzeuge von Open Terminal (lesen, schreiben, suchen) sind für
  Nicht-Administratoren auf Home, eigenen Arbeitsbereich, `gemeinsam/` und Systempfade beschränkt
  (vorher lasen sie für alle als `user`, also auch `/share/dokumente` usw.). Echte Pfade, Links
  führen nicht hinaus; Selbsttest beim Bau, ohne aktiven Schutz kein Start.
- Mehrbenutzer: je Nicht-Administrator ein privater Arbeitsbereich `<family_dir>/<konto>` mit
  `dokumente/`, `inbox/`, `work/` (im Home als `~/dokumente` usw.) und `<family_dir>/gemeinsam`
  für alle. Ein bestehender Familienordner wird beim ersten Start umgestellt (lose Einträge nach
  `gemeinsam/`, ohne zu überschreiben).
- Neue Option `quota_gb` (Standard 10): Speicher je Nicht-Administrator für Home und
  Arbeitsbereich, weich (etwa minütlich gemessen); darüber keine neuen Dateien bis Platz frei ist.

## 0.17.7.5 (2026-11-12)

- Doku: neuer Abschnitt „Pfade und Schreibrechte“ (wer schreibt, welche Ordner per ACL frei sind,
  `work_dir = /share` vs. Unterordner, `writable_dirs`, zufällig beschreibbare Ordner, Mehrbenutzer),
  mit Ordnerbaum und Ablaufdiagramm; Optionen-Tabelle vollständig.
- Backup: `~/.venv` wird nicht mehr gesichert (baut sich beim Start aus den Optionen neu auf),
  das Backup der App wird dadurch deutlich kleiner.

## 0.17.7.4 (2026-11-12)

- Neu: `formular` – Word- und PDF-Formulare auslesen (`formular felder`) und als Kopie ausfüllen
  (`formular ausfuellen`): Word-Inhaltssteuerelemente, alte Formularfelder und Platzhalter, PDF-Felder
  (AcroForm), Kontrollkästchen, Auswahllisten, Unterschrift als Bild, optional PDF aus Word und flaches
  PDF. Eigene venv `/opt/formular` mit festen Paketen und Prüfsummen, Selbsttest beim Bau.

## 0.17.7.3 (2026-11-12)

- Neu: **WebDAV** (Abschnitt `webdav`: Name, Adresse, Benutzername, Passwort, Anbieter) als rclone-Ziel,
  z. B. für Nextcloud. Nur im Mehrbenutzer-Modus und nur für Administratoren lesbar
  (`/data/webdav/rclone.conf`, root mit ACL); ohne Mehrbenutzer wird er nicht eingerichtet. rclone im Image.
- Sicherheit: `options.json` ist nur noch für root lesbar. Die Datei-Werkzeuge von Open Terminal lesen
  für alle Nutzer als `user` und konnten sie im Mehrbenutzer-Modus jedem Nutzer zeigen.
- Test im CI: WebDAV nur für den Administrator, nicht für die Familie und nicht über die Datei-API.

## 0.17.7.2 (2026-11-11)

- Beschreibung von `r_packages` ohne Bezug auf bestimmte Hardware: Pakete werden aus den Quellen
  kompiliert, der erste Start kann dann lange dauern.

## 0.17.7.1 (2026-11-11)

- Fix: `dokument` brach mit „Typst: expected integer, found string“ ab, wenn im YAML-Kopf
  `absender: david` stand (der Name überdeckte die Angaben aus der Absender-Datei). Der Name im Kopf
  wirkt jetzt wie `--absender david`.

## 0.17.7 (2026-11-11)

- Open Terminal 0.17.6 → 0.17.7, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.17.7)

## 0.17.6.3 (2026-11-09)

- Neu: **Mehrbenutzer** (`multi_user`, `admin_users`, `family_dir`): eigenes Konto und Home je
  Open-WebUI-Nutzer, Administratoren behalten Home und Rechte, alle anderen sehen von `/share` nur den
  Familienordner. Feste UIDs über Neustarts, Test im CI.

## 0.17.6.2 (2026-11-09)

- Neu: `dokument` – Markdown in einheitlich gestaltete PDF-, Word- und HTML-Dateien. Arten `brief`
  (DIN 5008 Form B), `anschreiben`, `bericht`, `notiz`; Stile `persoenlich` (angelehnt an IBM Carbon,
  IBM Plex) und `hannesbraeu` (Designsystem mit Logo). PDF über Pandoc und Typst (Python-Paket
  `typst` mit Prüfsummen), Schriften im Image, Absender je Person unter `/share/dokumente/absender/`.
  Der Bau setzt alle Beispiele einmal als Test.

## 0.17.6.1 (2026-11-09)

- Gruppe `office`: [MarkItDown](https://github.com/microsoft/markitdown) mit PDF, Word, PowerPoint, Excel und
  Outlook. `markitdown datei.pptx` gibt den Inhalt als Markdown aus, ohne eigenes Skript.

## 0.17.6 (2026-11-09)

- Open Terminal 0.17.3 → 0.17.6, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.17.6)

## 0.17.3.4 (2026-11-09)

- **Behoben: Home Assistant hat die Versionen 0.17.3-1 bis 0.17.3-4 nie installiert.** Eine Endung
  `-N` gilt als Vorabversion und damit als älter als 0.17.3. Eigene Änderungen zählen jetzt mit einer
  vierten Stelle (0.17.3.4). Dieses Update bringt alles aus 0.17.3.1 bis 0.17.3.3 mit: Python-Pakete
  per uv, R-Pakete, beschreibbare Ordner, build123d, Vorlagen.

- **Vorlagen** im Image unter `/usr/local/share/vorlagen` (im Terminal `~/vorlagen`, nur lesen):
  `3d/teil.py` (build123d, Export STEP/STL, Prüfansichten, Prüfwerte). Ein CI-Job führt die
  Vorlagen auf amd64 und arm64 aus.

## 0.17.3.3 (2026-11-08)

- Paketgruppe `3d` um **build123d** erweitert: CAD auf OpenCascade (wie FreeCAD), exakte Teile
  mit Maßen, Export als STEP, STL und 3MF, Ansichten als SVG. Auf arm64 ohne Kompilieren
  (ca. 60 MB). Die Gruppe ist nicht standardmäßig aktiv, in der App unter Python-Paketgruppen
  `3d` einschalten.

## 0.17.3.2 (2026-11-08)

- Behoben: Die Python-Pakete wurden nicht installiert (`venv nicht angelegt`). Die Installation
  läuft jetzt unabhängig vom Startordner und ohne fremde uv-Konfiguration; Fehler von uv stehen
  im Protokoll.
- Neue Option `writable_dirs`: Ordner relativ zu `/share`, in die das Terminal zusätzlich schreiben darf
  (ACL, auch für später angelegte Dateien), z. B. `hannesbraeu`. Bisher war bei `/share` als
  Arbeitsordner nur `mbox/` und `openwebui/` beschreibbar.

## 0.17.3.1 (2026-11-08)

- **Python-Pakete per uv:** Paketgruppen `bild`, `vektor`, `pdf`, `office`, `cad` (Standard) und
  `3d` sowie eigene Pakete (`python_packages`) landen in `~/.venv`. Das Python im Terminal nutzt
  sie automatisch und sieht weiter die Pakete des Images. Mit `update_packages` (Standard an)
  holt jeder Start die neuesten Versionen; der vorherige Stand liegt in `~/.venv/staende/`.
- **R-Pakete aus CRAN** (`r_packages`) in `~/R/library`, mit Aktualisierung beim Start.
- Installation im Hintergrund, das Terminal ist sofort da. Von Hand: `terminal-pakete`.
- Neu im Image: uv, `rsvg-convert`, cairo.
- Optionen und Übersetzungen kommen aus dem gemeinsamen Gerüst (`options.yaml`).

## 0.17.3 (2026-11-07)

- Open Terminal 0.17.1 → 0.17.3, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.17.3)

## 0.17.2 (2026-11-06)

- Austauschordner jetzt `mbox/inbox`, `mbox/outbox` (mailbox.org MCP) und `openwebui/inbox`
  (Chat-Anhänge) statt `inbox/` und `out/`. Mit `/share` als Arbeitsordner gelten die Rechte
  nur für `mbox/` und `openwebui/`. Bestehende Ordner `inbox/` und `out/` bleiben unangetastet.

## 0.17.1 (2026-11-06)

- Open Terminal 0.16.6 → 0.17.1, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.17.1)

## 0.16.8 (2026-11-06)

- „Arbeitsordner“ darf jetzt auch `/share` selbst sein. Unterordner regeln dann Skills bzw.
  Anweisungen an das Modell. `~/work` zeigt dann auf `/share`. Rechte per ACL nur auf `inbox/`
  und `out/`; für andere Ordner unter `/share` arbeitet das Modell mit `sudo`.

## 0.16.7 (2026-11-06)

- Behoben: Speichern der Konfiguration schlug mit „does not match regular expression“
  fehl, wenn ein optionales Pfad- oder URL-Feld leer war. Die Felder sind jetzt optional.

## 0.16.6 (2026-11-05)

- Open Terminal 0.16.1 → 0.16.6, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.16.6)

## 0.16.1-1 (2026-11-05)

- Besitz des Home-Verzeichnisses wird bei jedem Start geprüft: Gehört der Inhalt nicht
  "user" (z. B. nach einer Migration per scp als root), wird er rekursiv korrigiert.
  Vorher startete das entrypoint.sh des Basis-Images mit "mkdir: Permission denied"
  durch und die App stürzte ab

## 0.16.1 (2026-11-04)

- Open Terminal 0.14.7 → 0.16.1, [Release-Notes](https://github.com/open-webui/open-terminal/releases/tag/v0.16.1)

## 0.14.7-2 (2026-11-04)

- R aus Debian (trixie, R 4.5) mit `r-recommended`, tidyverse, data.table, renv, rmarkdown,
  knitr, readxl, writexl, openxlsx und R-Kernel für Jupyter (fertige Binärpakete, auch arm64)
- Eigene Pakete aus `install.packages()` landen in `~/R/library` (unter `/data`), bleiben bei
  Updates erhalten und sind im Backup. CRAN ist ohne Rückfrage voreingestellt
- Image wird dadurch rund 0,5 GB größer

## 0.14.7-1 (2026-11-01)

- Arbeitsordner: `/share` eingebunden, `~/work` zeigt auf `work_dir` (Standard
  `/share/artcraft/work`), `inbox/` und `out/` werden angelegt
- Schreibrechte für `user` per ACL, auch für später von anderen Apps angelegte Dateien
- Token des Supervisors wird vor dem Start des Terminals entfernt

## 0.14.7 (2026-11-01)

- Erste Version: offizielles Image von Open Terminal 0.14.7 (amd64, arm64)
- API-Schlüssel wird beim ersten Start erzeugt und im Protokoll angezeigt
- Home-Verzeichnis unter `/data/home`: Dateien und nachinstallierte Pakete bleiben bei
  Updates erhalten und im Backup (ohne `.cache` und `.npm`)
