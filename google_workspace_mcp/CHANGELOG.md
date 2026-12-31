# Änderungen

Neue Versionen von mcp-auth-proxy trägt der Workflow `update.yml` automatisch ein,
nachdem der Selbsttest auf aarch64 und amd64 bestanden ist. workspace-mcp und seine
Abhängigkeiten sind in `requirements.txt` fest eingetragen und werden von Hand aktualisiert.

## 1.0.11 (2026-12-31)

- mcp-auth-proxy 2.11.5 → 2.12.0

## 1.0.10 (2026-12-27)

- **Der Download-Ordner wird nicht mehr aufgeräumt.** workspace-mcp löschte vor jedem Download alle
  Dateien direkt in `download_dir`, die älter als eine Stunde waren, auch solche, die nicht von ihm
  stammten. Jetzt bleibt alles liegen; Aufräumen ist Handarbeit.
- **Heruntergeladene Dateien sind im Terminal lesbar.** workspace-mcp legte Anhänge und Drive-Dateien so
  an, dass geerbte Ordnerrechte (ACL) nicht wirkten; Open Terminal bekam „Permission denied“. Neue
  Downloads übernehmen jetzt die Rechte des Zielordners, für alle anderen bleiben sie gesperrt. Schon
  vorhandene Dateien gibt ein Neustart von Open Terminal frei, wenn der Ordner dort beschreibbar ist.

## 1.0.9 (2026-12-23)

- mcp-auth-proxy 2.11.3 → 2.11.5

## 1.0.8 (2026-12-20)

- mcp-auth-proxy 2.11.1 → 2.11.3

## 1.0.7 (2026-12-03)

- **Gmail senden, nur nach Bestätigung.** Neue Stufe `senden` der Option `gmail` (workspace-mcp
  `gmail:send`, Werkzeug `send_gmail_message`). Wechsel auf `senden` braucht eine neue Anmeldung, weil der
  Zugriff `gmail.send` dazukommt.
- **Neue Option „Bestätigung vor Werkzeugen“** (`rueckfrage_werkzeuge`, Standard `send_gmail_message`).
  Vor jedem Aufruf über den internen Zugang fragt die Brücke per Rückfrage (elicitation) beim Client nach
  und nennt Werkzeug, Absender, Empfänger (An, Cc, Bcc) und Betreff. Ausgeführt wird nur, wenn der Client
  ausdrücklich bestätigt. Clients ohne Rückfragen, ohne Antwort innerhalb von 5 Minuten oder mit Ablehnung
  bekommen „Nicht gesendet: nicht bestätigt“, workspace-mcp sieht den Aufruf dann nie. Ein Modell, das
  das Werkzeug direkt aufruft, sendet so nichts; in Open WebUI bestätigt nur „Gmail senden approval“
  nach Freigabe im Chat. Gilt nicht für den öffentlichen Zugang (Hinweis im Protokoll).

## 1.0.6 (2026-12-02)

- mcp-auth-proxy 2.11.0 → 2.11.1

## 1.0.5 (2026-11-19)

- mcp-auth-proxy 2.10.6 → 2.11.0

## 1.0.4 (2026-11-14)

- mcp-auth-proxy 2.10.4 → 2.10.6

## 1.0.3 (2026-11-13)

- mcp-auth-proxy 2.10.2 → 2.10.4

## 1.0.2 (2026-11-09)

- Dokumentation: OAuth-Konfiguration vor dem Client, Hinweise zum Anwendungstyp Desktop-App.

## 1.0.1 (2026-11-09)

- Dokumentation: direkte Links zu jedem Schritt in der Google Cloud Console.

## 1.0.0 (2026-11-09)

- Erste Version: [workspace-mcp](https://github.com/taylorwilsdon/google_workspace_mcp) 2.4.0
  (FastMCP 4.1) für ein Konto (`--single-user`).
- Rechte je Dienst: Gmail (aus/lesen/entwuerfe), Kalender und Drive (aus/lesen/schreiben),
  Werkzeugumfang core/extended/complete. Senden von Mails ist nicht vorgesehen.
- Anmeldung ohne Rückruf-Server: Link im Log, Antwort-Adresse in die Option „Anmelde-Antwort“
  (`gws_auth.py`, OAuth mit PKCE, Desktop-Client). Geänderte Rechte verlangen eine neue Zustimmung.
- Hochladen nach Drive aus `/share` (`file:///share/…`), Downloads nach `/share/google`.
