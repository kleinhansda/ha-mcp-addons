# Google Workspace MCP

Macht ein Google-Workspace-Konto für LLM-Clients wie Open WebUI nutzbar: Mails suchen und lesen,
Termine lesen und anlegen, Drive-Dateien suchen, lesen, anlegen und hochladen. Server ist
[workspace-mcp](https://github.com/taylorwilsdon/google_workspace_mcp) (MIT) von Taylor Wilsdon,
hier für genau ein Konto. Öffentlich hinter [mcp-auth-proxy](https://github.com/sigbit/mcp-auth-proxy)
mit OIDC-Login, intern über die Brücke mit Token.

## Rechte

| Option | Werte | Google-Berechtigung |
|---|---|---|
| Gmail | `aus`, `lesen`, `entwuerfe`, `senden` | `gmail.readonly`; bei `entwuerfe` zusätzlich `gmail.compose`, `gmail.modify` und `gmail.labels` (workspace-mcp-Stufen bauen aufeinander auf); bei `senden` außerdem `gmail.send` (Senden nur nach Bestätigung, siehe unten) |
| Kalender | `aus`, `lesen`, `schreiben` | `calendar.readonly` bzw. `calendar` |
| Drive | `aus`, `lesen`, `schreiben` | `drive.readonly` bzw. `drive` |

Google erteilt genau diese Rechte, mehr kann die App nicht, auch wenn ein Modell es versucht.
**Werkzeugumfang** `core` reicht meist: mit Gmail lesen, Kalender und Drive schreiben sind es 15
Werkzeuge (u. a. `search_gmail_messages`, `get_events`, `manage_event`, `search_drive_files`,
`get_drive_file_content`, `create_drive_file`). `extended` hat 27.

### Senden nur nach Bestätigung

Mit Gmail `senden` kommt das Werkzeug `send_gmail_message` dazu. Damit ein Modell nicht von sich aus
sendet, steht es in **Bestätigung vor Werkzeugen** (`rueckfrage_werkzeuge`, Standard
`send_gmail_message`). Vor jedem Aufruf über den internen Zugang fragt die Brücke beim Client per
Rückfrage (MCP elicitation) nach und nennt Werkzeug, Absender, Empfänger (An, Cc, Bcc) und Betreff.
Weitergegeben wird der Aufruf nur, wenn der Client mit `bestaetigt: true` zustimmt. In allen anderen
Fällen kommt „Nicht gesendet: nicht bestätigt“ zurück und workspace-mcp sieht den Aufruf nie:

- der Client meldet beim Verbinden keine Rückfragen an (so ist es bei MCP-Servern in Open WebUI),
- er lehnt ab oder antwortet nicht innerhalb von 5 Minuten,
- er ruft ohne Stream (SSE) oder im Batch auf.

In Open WebUI sendet deshalb nur das Werkzeug **Gmail senden approval**: Es bestätigt die Rückfrage
erst, wenn du die gezeigte Mail im Chat freigegeben hast. Ruft ein Modell `send_gmail_message` direkt
über den MCP-Server auf, wird nichts gesendet.

Die Bestätigung gilt nur für den internen Zugang. Über die öffentliche URL (mcp-auth-proxy) fragt die
App nicht nach; dort entscheidet der Client, ob er vor dem Senden fragt. Beim Start steht dazu ein
Hinweis im Protokoll.

Drive kann Dateien aus `/share` hochladen: `create_drive_file` mit `fileUrl` `file:///share/…`
(nur aus den Ordnern unter „Erlaubte Ordner zum Hochladen“). Heruntergeladenes landet in
`/share/google`.

> **Vorsicht:** Mails und Dokumente können Anweisungen an das Modell enthalten (Prompt
> Injection). Mit Drive „schreiben“ kann ein Modell Dateien ändern und freigeben. Inhalte gehen
> bei jeder Abfrage an das Sprachmodell.

## Einrichtung bei Google (einmalig)

Mit dem Workspace-Konto (oder einem Admin der Domain) angemeldet die Links der Reihe nach öffnen.
Oben links in der Console muss jeweils das neue Projekt ausgewählt sein.

1. **Projekt anlegen:** [console.cloud.google.com/projectcreate](https://console.cloud.google.com/projectcreate),
   Name z. B. „Hannesbräu MCP“.
2. **APIs aktivieren**, alle auf einmal:
   [Gmail, Calendar, Drive, Docs, Sheets aktivieren](https://console.cloud.google.com/flows/enableapi?apiid=gmail.googleapis.com,calendar-json.googleapis.com,drive.googleapis.com,docs.googleapis.com,sheets.googleapis.com)
3. **OAuth-Konfiguration** (Google Auth Platform, muss vor dem Client stehen): Beim ersten Öffnen
   von [Branding](https://console.cloud.google.com/auth/branding) führt Google durch „Jetzt starten“:
   App-Name (z. B. „Hannesbräu MCP“), Support-Adresse, Zielgruppe **Intern**, Kontaktadresse,
   zustimmen, „Erstellen“. Danach steht „OAuth-Konfiguration erstellt“. Unter
   [Zielgruppe](https://console.cloud.google.com/auth/audience) prüfen, dass **Intern** gewählt ist.
   Damit sind nur Konten eurer Workspace-Domain zugelassen, es braucht keine Prüfung durch Google,
   und die Anmeldung läuft nicht nach 7 Tagen ab (das passiert bei „Extern“ im Testmodus).
4. **Client anlegen:** [Client erstellen](https://console.cloud.google.com/auth/clients/create),
   Anwendungstyp **Desktop-App**, Name beliebig.
   - Sieht das Formular Felder für „Autorisierte JavaScript-Quellen“ und „Weiterleitungs-URIs“, ist
     noch **Webanwendung** gewählt: oben auf Desktop-App umstellen, die Felder verschwinden.
   - Den Haken „Diesen Client für einen KI-basierten Agenten verwenden“ nicht setzen.
   - Nach „Erstellen“ zeigt Google Client-ID und Client-Secret: beide in die App-Optionen kopieren.
     Das Secret lässt sich später unter [Clients](https://console.cloud.google.com/auth/clients)
     erneut ansehen. Bis ein neuer Client wirkt, können laut Google einige Minuten vergehen.

## Einrichtung der App

1. **Google Workspace MCP** aus „didi's Apps“ installieren.
2. Google-Konto, Client-ID, Client-Secret und die Rechte eintragen, `internal_access` an,
   `internal_token` setzen, starten.
3. Im **Log** steht ein Link `https://accounts.google.com/…`. Ihn im Browser öffnen (auch am
   Handy), mit dem Konto anmelden und zustimmen.
4. Der Browser landet auf einer **nicht erreichbaren Seite** `http://localhost/?state=…&code=…`.
   Das ist richtig. Die komplette Adresse aus der Adresszeile kopieren, in die Option
   **Anmelde-Antwort** einfügen, speichern, App neu starten. Der Code gilt nur wenige Minuten.
5. Im Log: `Anmeldung gespeichert für …`. Die Option „Anmelde-Antwort“ wieder leeren.
6. **Open WebUI:** Admin → Einstellungen → Integrationen → `+`, Typ **MCP (Streamable HTTP)**,
   URL `http://be60cb4b-google-workspace-mcp:9080/mcp`, Authentifizierung **Bearer** mit dem
   `internal_token`.

Ändern sich die Rechte (z. B. Gmail von `lesen` auf `entwuerfe` oder von `entwuerfe` auf `senden`), erscheint beim Start ein neuer
Link; Schritte 3–5 wiederholen. Die Anmeldung liegt in `/data/google-auth` der App (mit
Refresh-Token, nicht in `/share`). Entziehen: [myaccount.google.com/permissions](https://myaccount.google.com/permissions).

## Konfiguration

| Option | Bedeutung |
|---|---|
| `google_email` | Konto, mit dem sich die App anmeldet |
| `oauth_client_id`, `oauth_client_secret` | Desktop-Client aus der Cloud Console |
| `auth_response` | Adresse nach der Zustimmung, nur für die Anmeldung |
| `gmail`, `calendar`, `drive` | Rechte je Dienst, siehe oben |
| `rueckfrage_werkzeuge` | Werkzeuge, die erst nach Bestätigung des Clients laufen (kommagetrennt, leer = aus), siehe „Senden nur nach Bestätigung“ |
| `tool_tier` | `core`, `extended`, `complete` |
| `upload_dirs` | Ordner, aus denen Drive hochladen darf (`:` trennt) |
| `download_dir` | Ablage für Downloads |
| `internal_access`, `internal_token` | interner Zugang über die Brücke, mit Token |
| `public` | öffentliche URL und OIDC für mcp-auth-proxy |
