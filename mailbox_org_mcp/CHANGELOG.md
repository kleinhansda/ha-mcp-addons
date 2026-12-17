# Changelog

## 0.12.5 (2026-12-17)

- **Entwürfe mit Anhang:** `save_draft` nimmt `attachments` (Dateinamen in `mbox/outbox/`, wie
  `send_mail`) und legt den Entwurf als `multipart/mixed` ab. Die Dateien prüft dieselbe Funktion wie beim
  Senden (smtp-mcp `loadAttachments`): nur dieser Ordner, keine Links, Typ-Liste, Inhalt kein Programm,
  höchstens 10 Dateien zu je 5 MB.
- **Antwort-Betreff ohne Verweis:** Beginnt der Betreff mit „Re:“/„AW:“, fehlen aber `in_reply_to` und
  `reply_to_uid`, kürzt `save_draft` ihn auf ein „Re: “ und meldet, dass Verlauf und Zitat fehlen, damit
  das Modell den Entwurf richtig neu anlegt.

## 0.12.4 (2026-12-14)

- **Antworten mit „Re: “ und Zitat, vom Server statt vom Modell:** Antwort-Entwürfe (`save_draft` mit
  `in_reply_to` oder `reply_to_uid`) und `reply_mail` setzen den Betreff selbst auf „Re: <Betreff der
  beantworteten Mail>“, mit genau einem „Re: “ (auch „AW:“-Ketten werden dazu). Unter den Text kommt die
  beantwortete Mail mit „Am … schrieb …:“ und „> “ vor jeder Zeile; die App holt sie dafür per IMAP. Steht
  im Text schon ein Zitat, bleibt er, wie er ist. Neu bei `save_draft`: `quote_original` (Standard an),
  der Betreff ist bei Antworten optional. smtp-mcp bekommt dafür den IMAP-Zugang jetzt immer, auch wenn
  die Kopie in „Gesendet“ aus ist.

## 0.12.3 (2026-12-12)

- **Rundmails als Entwurf:** `save_draft` nimmt in `to`, `cc` und `bcc` je bis zu 200 statt 50 Adressen
  (Build-Patch von imap-mcp). Eine Rundmail an einen ganzen Jahrgang passt damit in einen Entwurf, mit
  allen Empfängern in Bcc. Senden über smtp-mcp bleibt wie bisher begrenzt.

## 0.12.2 (2026-12-03)

- Gemeinsame Brücke für den internen Zugang: kann vor ausgewählten Werkzeugen eine Bestätigung des Clients
  verlangen (genutzt von Google Workspace MCP für Gmail). Für diese App ändert sich nichts.

## 0.12.1 (2026-11-27)

- **Verlauf bei Antworten:** `reply_mail` hängt die Message-ID der beantworteten Mail (`in_reply_to`) hinten
  an `References` an. Bisher stand dort nur die Kette der Vorgängerin, ohne sie selbst; Mailprogramme,
  die nach `References` gruppieren, ordneten die Antwort deshalb der falschen Mail zu. Antwort-Entwürfe
  (`save_draft`) machten das schon richtig.

## 0.12.0 (2026-11-27)

- **Kopie in „Gesendet“:** Beim Versand über SMTP legt mailbox.org keine Kopie ab, Mails von „Mail senden
  approval“ fehlten deshalb in „Gesendet“. smtp-mcp legt jetzt nach dem Senden genau die gesendete Mail
  als gelesen dort ab (neue Option „Kopie in „Gesendet““, an). Scheitert das, bleibt die Mail gesendet;
  die Antwort und das App-Protokoll sagen es. Dafür gibt es kein Werkzeug, ein Modell kann also keine
  Mails in „Gesendet“ ablegen.
- **Absender automatisch:** Ohne „Absenderadressen“ lernt die App deine Adressen aus den Absendern der
  letzten 300 Mails in „Gesendet“ (zusätzlich zur E-Mail-Adresse). Antworten und Antwort-Entwürfe gehen
  damit von der Adresse, an die die beantwortete Mail ging, ohne dass du etwas einträgst.

## 0.11.1 (2026-11-25)

- `save_draft` und `reply_sender` nehmen Message-IDs auch ohne spitze Klammern (`abc@host` wird zu
  `<abc@host>`); Modelle schreiben sie oft so ab und legten den Entwurf dann ohne Verlauf ab.
- Fehlgeschlagene Aufrufe von `save_draft` und `reply_sender` stehen im App-Protokoll
  (`imap-mcp save_draft FEHLER: …`, nur die Fehlermeldung, kein Mailtext).

## 0.11.0 (2026-11-25)

- **Mehrere Absender:** Neue Option „Absenderadressen“ (`smtp_from_addresses`, kommagetrennt). Die
  erste ist der Standard. Antwort-Entwürfe nehmen automatisch die Adresse, an die die beantwortete Mail
  ging (bei Antworten auf eigene Mails deren Absender); bisher stand dort immer die Anmelde-Adresse.
- `save_draft` nimmt `from`; neues Werkzeug `reply_sender` liefert die passende Adresse fürs Senden.
  `send_mail`, `reply_mail` und `forward_mail` nehmen `from`; der Bestätigungsdialog, die Kopfzeile, der
  SMTP-Umschlag und das Protokoll nennen dieselbe Adresse. Nur Adressen aus der Liste sind erlaubt.
- Ohne die Option bleibt alles wie bisher (Absender = E-Mail-Adresse).

## 0.10.2 (2026-11-25)

- **Antwort-Entwürfe stehen im Verlauf, egal aus welchem Ordner die Mail stammt:** `save_draft` nimmt
  jetzt `in_reply_to` und `references` (Message-IDs aus `get_message`, wie bei `reply_mail`). Bisher
  ging das nur über `reply_to_uid`; UIDs gelten aber je Ordner, und mit falschem oder fehlendem
  `mailbox` legte das Modell den Entwurf ohne Verlauf ab. `reply_to_uid` funktioniert weiter; findet es
  nichts, nennt der Fehler jetzt beide Auswege. Message-IDs werden auf Form und Zeilenumbrüche geprüft.

## 0.10.1 (2026-11-22)

- **Bestätigungsdialog zeigt den ganzen Mailtext:** Bisher brach der Text nach 200 Zeichen ab
  („… (truncated)“). Jetzt bis 4000 Zeichen, in einer Zeile ohne Umbrüche (Schutz gegen Text, der
  wie eine neue Anweisung aussieht). Betrifft nur den Dialog von smtp-mcp.

## 0.10.0 (2026-11-21)

- **Bestätigungsdialog beim Senden über den internen Zugang:** Die Brücke reicht Rückfragen
  (MCP elicitation) jetzt an den Client weiter. In Open WebUI erscheint vor jedem `send_mail` und
  `reply_mail` ein Dialog mit Empfängern, Betreff und Text; erst nach „Annehmen“ geht die Mail
  raus. Bisher fiel smtp-mcp hinter der Brücke still auf den Bestätigungs-Code zurück, den das
  Modell selbst zurückgeben konnte.
- Clients ohne Rückfrage-Unterstützung (z. B. Aufrufe ohne Chat) können nicht mehr senden; die
  Brücke lehnt die Rückfrage ab, es geht nichts raus.
- **Antworten:** `reply_mail` setzt `In-Reply-To`, `References` und `Re: `, die Antwort steht im
  Mailprogramm im Verlauf. Die Werte kommen aus `get_message`.

## 0.9.1 (2026-11-19)

- **Behoben:** Ohne öffentlichen Zugang (keine externe URL, nur interner Zugriff) galt die App als
  „unhealthy“, weil der Healthcheck nur den Hub auf 8099 abfragte; der Watchdog startete sie
  dann alle paar Minuten neu. Jetzt prüft er genau die Endpunkte, die laufen sollen (Hub bzw.
  Passkey-Gate und/oder die internen Brücken).

## 0.9.0 (2026-11-19)

- **Arbeitsordner jetzt `/share`** (vorher `/share/artcraft/work`; ArtCraft und Foto MCP gibt es nicht
  mehr). Anhänge liegen dann in `/share/mbox/inbox/`, zum Senden in `/share/mbox/outbox/`.
  Bestehende Installationen behalten ihren Wert: `work_dir` auf `/share` stellen und neu starten.
  Gibt es `/share/mbox` noch nicht, verschiebt die App `/share/artcraft/work/mbox` dorthin.

## 0.8.1 (2026-11-07)

- **Brücke (interner Zugriff):** Falsch benannte Argumente werden umbenannt, wenn eindeutig (ein
  Pflichtfeld fehlt, genau ein unbekanntes Feld ist da, z. B. `command` statt `id`), auch in den
  Schritten eines Batches. Das Protokoll nennt die Umbenennung.

## 0.8.0 (2026-11-06)

- **Nachsicht bei Werkzeug-Argumenten (interner Zugriff):** Schickt ein Modell einen Wert im
  falschen Grundtyp (Text statt Liste, "5" statt 5, "true" statt true), passt die Brücke ihn an das
  Schema an, statt mit einem Validierungsfehler abzubrechen. Das Protokoll nennt das Feld.
- **Ordner im Arbeitsordner jetzt `mbox/inbox/` und `mbox/outbox/`** (vorher `inbox/` und `out/`).
  Anhänge landen in `mbox/inbox/`, zum Senden kommen sie aus `mbox/outbox/`. Drive sieht nur
  noch `mbox/`, die Schreibrechte (ACL) gelten nur dort. Alte Ordner `inbox/` und `out/` bleiben
  unangetastet und können nach Prüfung von Hand gelöscht werden.

## 0.7.0 (2026-11-06)

- **Token für den internen Zugriff (`internal_token`, empfohlen):** Gesetzt, verlangt der interne
  Endpunkt `Authorization: Bearer <Token>`. In Open WebUI bei der Verbindung Authentifizierung
  „Bearer“ wählen und das Token eintragen. Schützt vor anderen Apps und Werkzeugen im internen
  Netz, z. B. den Proxy-Funktionen von ha-mcp. Die Dienste selbst sehen das Token nicht.
  Leer = wie bisher ohne Login; das Protokoll weist dann darauf hin.

## 0.6.1 (2026-11-06)

- **Behoben:** Speichern schlug mit „expected a URL“ fehl, wenn die externe URL leer war.
- **Öffentlicher Zugang ist jetzt wirklich optional:** Ohne externe URL starten weder Hub noch
  Passkey-Gate, das Hub-Passwort ist dann nicht nötig. Es muss mindestens `internal_access` an
  sein oder eine externe URL gesetzt.
- Alte „(alt)“-Felder auf oberster Ebene entfernt. Externe URL, Hub-Passwort und Passkey stehen nur noch im
  optionalen Abschnitt „Öffentlicher Zugang (LLM-Client)“.

## 0.6.0 (2026-11-06)

- **Konfiguration neu gegliedert:** Externe URL, Hub-Passwort, vertrauenswürdige Proxys und
  Passkey-Login stehen im aufklappbaren Abschnitt „Öffentlicher Zugang (LLM-Client)“. Werte von
  vorher auf oberster Ebene gelten weiter (als „(alt)“ angezeigt), das Protokoll weist darauf
  hin. Bitte in den Abschnitt übertragen und die alten Felder leeren.
- Optionen und Übersetzungen kommen jetzt aus dem gemeinsamen Gerüst (`options.yaml`,
  `common/options/blocks.yaml`).

## 0.5.4 (2026-11-06)

- „Arbeitsordner“ darf jetzt auch `/share` selbst sein. Unterordner regeln dann Skills bzw.
  Anweisungen an das Modell. Mail-Anhänge landen in `/share/inbox`, Anhänge zum Senden kommen
  aus `/share/out`. Rechte per ACL setzt die App dann nur auf diese beiden Ordner.

## 0.5.3

- Entfernt: „Übernahme aus altem Add-on“ (`legacy_data_dir`). Ein leeres Feld ließ das
  Speichern mit „does not match regular expression“ scheitern. Nach dem Umzug Clients einmal
  neu verbinden.
- „Arbeitsordner“ darf leer bleiben (Arbeitsordner aus), ohne dass das Speichern scheitert.

## 0.5.2

- Mit „Mail bearbeiten“ steht jetzt auch `save_draft` bereit: Entwürfe landen im
  Entwürfe-Ordner des Postfachs. Vorher fehlte das Werkzeug in der Kernauswahl.

## 0.5.1

- Behoben: Speichern schlug fehl („Unknown error“), wenn `internal_access` in einer
  übernommenen Konfiguration fehlte. Die Option ist jetzt optional.

## 0.5.0

- Umgezogen nach `kleinhansda/ha-mcp-addons` (didi's Apps). Neuer Slug, Umzug
  siehe DOCS.md, Abschnitt „Umzug aus ha-mailbox-org-mcp“.
- Neu: **Interner Zugriff ohne Login** (`internal_access`, Standard aus). Je
  aktivem Dienst eine Brücke (`mcp_bridge.py` aus `common/`) unter
  `http://<hostname>:9081–9085/mcp`, nur im internen Netz, z. B. für Open WebUI.
  Stürzt eine Brücke ab, startet nur sie neu.
- Das Image enthält dafür python3.

## 0.4.0

- Neu: **Arbeitsordner** (`work_dir`, Standard `/share/artcraft/work`), gemeinsam
  mit ArtCraft, Foto MCP und Open Terminal. Mail-Anhänge werden mit
  `get_attachments` nach `inbox/` gespeichert, Anhänge zum Senden kommen aus
  `out/`. Drive: `work_list`, `drive_to_work` (Dateien beliebigen Typs aus dem
  Drive in den Arbeitsordner) und mit `drive_write` `work_to_drive`.
- Das Add-on bindet `/share` ein und setzt im Arbeitsordner Schreibrechte für
  uid 1000 (ACL).

## 0.3.1

- Behoben: Die Gesundheitsprüfung des Basis-Images fragte Port 80 ab, nicht
  den Port 8099 des Add-ons. Home Assistant blieb dadurch bei „Wird gestartet“,
  und der Watchdog startete die App alle paar Minuten neu.

## 0.3.0

- Neu: **mailbox.org Drive** über WebDAV (`drive_enabled`, aus per Standard).
  Eigener kleiner Server: Ordner auflisten, Dateien suchen, Textdateien lesen.
  Mit `drive_write` zusätzlich Textdateien und Ordner anlegen; Löschen und
  Verschieben gibt es nicht. `drive_root` beschränkt den Zugriff auf einen
  Ordner. Braucht ein eigenes Anwendungspasswort „WebDAV-Client“
  (`webdav_password`).

## 0.2.1

- Neu: `dav_password` für Kalender und Adressbuch. mailbox.org vergibt
  Passwörter je Anwendungstyp; ein E-Mail-App-Passwort führte bei CalDAV/CardDAV
  zu HTTP 401. Ohne Angabe gilt weiterhin `app_password`.

## 0.2.0

- Neu: optionales **Passkey-Gate** (`passkey_enabled`). Freigaben laufen über
  einen OIDC-Anbieter wie Pocket ID; das Hub-Passwort wird serverseitig
  eingesetzt und ist von außen nicht mehr verwendbar.
- mcp-hub 0.11.7 (behebt einen Absturz durch präparierte komprimierte
  Request-Bodies, CVE-2026-111181).
- Port 8099 wird standardmäßig nicht mehr auf dem Host veröffentlicht; ein
  Tunnel/Proxy als HA-App nutzt den internen Hostnamen. Bestehende
  Installationen behalten ihre Einstellung.

## 0.1.0

- Erste Version: mcp-hub 0.11.6 mit imap-mcp 0.5.3, smtp-mcp 0.2.0,
  caldav-mcp 0.1.5, carddav-mcp 0.1.3.
- Standard: nur lesen, Senden aus, kuratierte Werkzeugauswahl.
