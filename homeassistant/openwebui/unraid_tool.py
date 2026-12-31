"""
title: Unraid
author: David
version: 0.8.1
description: Docker-Compose-Stacks auf dem Unraid-Server per SSH: auflisten, lesen, anlegen und ändern (mit Prüfung und Sicherung), starten, stoppen, Logs, vor Updates sichern (Compose-Dateien und PostgreSQL-Dump); freigegebene Ordner bytegenau in die Inbox kopieren (z. B. für Migrationen); dazu lesende Docker-Befehle, lesende Host-Abfragen und docker exec mit Befehlsliste (z. B. occ, Logs, Rechte). Serverstatus, Systemprotokoll, Array und Docker-Dienst starten (stoppen nur per Ventil), unbenutzte Images löschen. Lange Befehle laufen als Hintergrund-Job weiter (Stand mit unraid_job_status). Jede Ausgabe wird vor der Übergabe an das Modell von Passwörtern, Tokens und Schlüsseln bereinigt. Schlüssel und Host-Fingerprint nur in den Ventilen.
requirements: asyncssh
"""

import asyncio
import difflib
import hashlib
import os
import re
import secrets
import shlex
import shutil
import tarfile
import time
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

OVERRIDE = "docker-compose.override.yml"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
ENV_RE = re.compile(r"^\s*(export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")
VERDECKT = "***"
# Lesende Docker-Befehle für unraid_docker (erstes Wort nach "docker")
DOCKER_LESEND = {"ps", "logs", "inspect", "images", "stats", "top", "port", "version", "info", "network", "volume", "system", "compose"}
DOCKER_UNTER = {"network": {"ls", "inspect"}, "volume": {"ls", "inspect"}, "system": {"df"}, "compose": {"ls", "ps"}}
# Lesende Host-Abfragen für unraid_host: Name -> (Befehl, braucht Pfad)
HOST_BEFEHLE = {
    "ls": ("ls -la --time-style=long-iso --", True),
    "du": ("du -sh --", True),
    "du1": ("du -h --max-depth=1 --", True),
    "df": ("df -h", False),
    "free": ("free -h", False),
    "uptime": ("uptime", False),
    "nproc": ("nproc", False),
}
# Hintergrund-Jobs: jeder ausführende Befehl startet als Job auf Unraid; ist er nach dem Ventil
# „warten“ nicht fertig, läuft er weiter und das Modell bekommt die Job-ID statt zu blockieren.
JOB_ORDNER = "/tmp/owui-jobs"
JOB_RE = re.compile(r"^[0-9]{10}-[0-9a-f]{8}$")
# Zustand von Unraid (schreibt emhttpd) und die Befehle, die auch die Weboberfläche benutzt
VAR_INI = "/var/local/emhttp/var.ini"
DISKS_INI = "/var/local/emhttp/disks.ini"
DOCKER_CFG = "/boot/config/docker.cfg"
SYSLOG = "/var/log/syslog"
EMCMD = "/usr/local/sbin/emcmd"
RC_DOCKER = "/etc/rc.d/rc.docker"
DOCKER_PAUSE = 3  # Sekunden zwischen den Prüfungen nach dem Array-Start
DIENST_AKTIONEN = ("array_start", "array_stop", "docker_start", "docker_restart", "docker_stop")
MIT_OVERRIDE = f"$( [ -f {OVERRIDE} ] && echo -f {OVERRIDE} )"  # wie der Compose Manager: Override gehört immer dazu
ZWECK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$")
IMAGE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/:@-]{0,200}$")
# unraid_ordner_holen: Dateien mit Zugangsdaten werden nie kopiert (Kopien laufen nicht durch _schwaerzen)
HOLEN_AUSSER = (".env", "*.env", ".env.*", "*.key", "*.pem", "*.p12", "*.pfx", "*.kdbx", "id_rsa*", "id_ed25519*", "id_ecdsa*", ".htpasswd",
                "users.auth.php*", "local.protected.php*", "mysql.conf.php*", "config.php", "wp-config.php", "settings.php", "auth.json", "*secret*", "*credential*", "*password*")
PFAD_RE = re.compile(r"^/[A-Za-z0-9_./ @+=:-]{0,300}$")

# ---------------------------------------------------------------- Schwärzen
# Alles, was an das Modell geht, läuft durch _schwaerzen: Werte unter geheim klingenden Namen,
# Zugangsdaten in URLs, Bearer-Tokens, private Schlüssel, JWTs, bekannte Token-Formate und lange
# zufällig aussehende Zeichenketten werden durch *** ersetzt.
GEHEIM_TEIL = ("pass", "secret", "token", "apikey", "api_key", "api-key", "salt", "credential", "cookie",
               "instanceid", "signature", "private_key", "privatekey", "dsn", "jwt", "otp")
NAME = r"[A-Za-z_][A-Za-z0-9_.-]*"


def _geheim_name(name: str) -> bool:
    n = name.lower()
    return (any(t in n for t in GEHEIM_TEIL) or n in ("key", "auth", "authorization")
            or n.endswith(("_key", "-key", ".key")))


def _schwaerzen(text: str) -> str:
    if not text:
        return text
    t = re.sub(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)",
               "[privater Schlüssel entfernt]", text, flags=re.S)
    # PHP-Arrays: 'dbpassword' => 'wert',
    t = re.sub(r"""(['"])(""" + NAME + r""")\1(\s*=>\s*)(['"])((?:\\.|(?!\4).)*)\4""",
               lambda m: m.group(0) if not _geheim_name(m.group(2)) else
               f"{m.group(1)}{m.group(2)}{m.group(1)}{m.group(3)}{m.group(4)}{VERDECKT}{m.group(4)}", t)
    # JSON: "password": "wert"
    t = re.sub(r'"(' + NAME + r')"(\s*:\s*)"((?:\\.|[^"\\])*)"',
               lambda m: m.group(0) if not _geheim_name(m.group(1)) else f'"{m.group(1)}"{m.group(2)}"{VERDECKT}"', t)
    # YAML/INI: password: wert  bzw.  password = wert (ganze Zeile)
    # Nur innerhalb der Zeile suchen: Sonst verschluckt „environment:“ die Folgezeile und deren Geheimnis bliebe sichtbar.
    t = re.sub(r"^([ \t]*(?:-[ \t]*)?[\"']?)(" + NAME + r")([\"']?[ \t]*:[ \t]+|[\"']?[ \t]*=[ \t]*)(?![ \t]*$)(.+)$",
               lambda m: m.group(0) if not _geheim_name(m.group(2)) or m.group(4).strip() in ("|", ">", "{", "[")
               else f"{m.group(1)}{m.group(2)}{m.group(3)}{VERDECKT}", t, flags=re.M)
    # KEY=wert mitten im Text (Umgebung, Kommandozeile, URL-Parameter)
    t = re.sub(r"(?<![A-Za-z0-9_.-])(-{0,2}" + NAME + r")=([^\s\"',;&]+)",
               lambda m: m.group(0) if not _geheim_name(m.group(1).lstrip("-")) else f"{m.group(1)}={VERDECKT}", t)
    # Zugangsdaten in URLs: scheme://benutzer:passwort@host
    t = re.sub(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^\s:/@]+:)([^\s@/]+)@", r"\1" + VERDECKT + "@", t)
    t = re.sub(r"(?i)\b(bearer|basic|token)(\s+)[A-Za-z0-9._~+/=-]{8,}", r"\1\2" + VERDECKT, t)
    t = re.sub(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}", VERDECKT, t)
    t = re.sub(r"\b(?:ghp_|gho_|ghs_|ghu_|github_pat_|glpat-|sk-|xox[abprs]-|hf_|AKIA)[A-Za-z0-9_-]{10,}", VERDECKT, t)
    # lange Zeichenketten mit Groß-, Kleinbuchstaben und Ziffern (keine reinen Hex-IDs oder Hashes)
    t = re.sub(r"(?<![A-Za-z0-9+/_-])[A-Za-z0-9+/_-]{32,}={0,2}(?![A-Za-z0-9+/_-])",
               lambda m: VERDECKT if (re.search(r"[a-z]", m.group(0)) and re.search(r"[A-Z]", m.group(0))
                                       and re.search(r"[0-9]", m.group(0))) else m.group(0), t)
    return t


def _wiederherstellen(neu: str, alt: str, datei: str) -> str:
    """Zeilen mit *** durch die bisherige Zeile ersetzen, deren geschwärzte Fassung gleich ist."""
    karte: dict = {}
    for z in alt.splitlines():
        g = _schwaerzen(z)
        if g != z:
            karte.setdefault(g.strip(), set()).add(z.strip())
    out = []
    for nr, z in enumerate(neu.splitlines(), 1):
        if VERDECKT in z:
            treffer = karte.get(z.strip())
            if not treffer or len(treffer) != 1:
                raise ValueError(f"{datei} Zeile {nr}: {VERDECKT} ohne eindeutige bisherige Zeile. Zeile unverändert lassen "
                                 f"oder den Wert von David eintragen lassen.")
            z = z[: len(z) - len(z.lstrip())] + next(iter(treffer))
        out.append(z)
    return "\n".join(out) + ("\n" if neu.endswith("\n") else "")


STACK_DATEIEN = ("docker-compose.yml", OVERRIDE, ".env")


def _anzeige(pfad: str, zusatz: str = "") -> str:
    return f"=== {pfad}{zusatz} – Anzeigezeile, gehört nicht zur Datei ==="


def _ohne_anzeige(neu: str, pfad: str, alt: str) -> str:
    """Hat das Modell die Anzeigezeile aus unraid_stack_lesen mitkopiert, fällt sie hier weg."""
    erste, _, rest = neu.partition("\n")
    e = erste.strip()
    if (e.startswith(f"=== {pfad}") or e == f"# {pfad}") and alt.partition("\n")[0].strip() != e:
        return rest
    return neu


def _wie_bisher(neu: str, alt: str) -> str:
    """Zeilenenden und Dateiende der bisherigen Datei übernehmen, damit nur gewollte Zeilen abweichen."""
    zeilen = neu.replace("\r\n", "\n").rstrip()
    if zeilen == alt.replace("\r\n", "\n").rstrip():
        return alt
    ende = "\r\n" if "\r\n" in alt else "\n"
    return zeilen.replace("\n", ende) + (ende if not alt or alt.endswith("\n") else "")


def _unterschiede(alt: str, neu: str, env: bool) -> str:
    """Geänderte Zeilen ohne Geheimnisse; bei .env nur Namen, Werte nur bei Versionsangaben."""
    if not env:
        d = [z for z in difflib.unified_diff(_schwaerzen(alt).splitlines(), _schwaerzen(neu).splitlines(), lineterm="", n=0)
             if not z.startswith(("---", "+++", "@@"))]
        return "\n".join(d) or "(nur verdeckte Werte, Leerraum oder Zeilenenden)"
    a, n = ({m.group(2): m.group(3).strip() for z in t.splitlines() if (m := ENV_RE.match(z))} for t in (alt, neu))
    out = []
    for k in sorted(a.keys() | n.keys()):
        if a.get(k) != n.get(k):
            zeigen = re.search(r"(?:VERSION|TAG)$", k) and not _geheim_name(k)
            out.append(f"{k}: " + (f"{a.get(k, '(fehlt)')} → {n.get(k, '(fehlt)')}" if zeigen else
                                   "neu" if k not in a else "fehlt jetzt" if k not in n else "Wert geändert (verdeckt)"))
    return "\n".join(out) or "(nur Kommentare, Leerraum oder Zeilenenden)"


# ---------------------------------------------------------------- docker exec
CONTAINER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
EXEC_LESEND = {"ls", "cat", "head", "tail", "grep", "find", "stat", "readlink", "id", "whoami", "ps", "df", "du",
               "env", "printenv", "date", "wc", "which", "test", "realpath"}
EXEC_SCHREIBEND = {"chown", "chmod", "cp", "mkdir", "touch"}
EXEC_GENAU = {("php", "-v"), ("php", "-m"), ("nginx", "-t")}
FIND_VERBOTEN = {"-exec", "-execdir", "-delete", "-ok", "-okdir", "-fprint", "-fprint0", "-fprintf", "-fls"}
OCC_LESEND = ("status", "check", "list", "help", "app:list", "config:list", "config:system:get", "config:app:get",
              "integrity:check-core", "integrity:check-app", "setupchecks", "background-job:list", "user:list",
              "user:info", "group:list", "log:tail", "maintenance:repair --dry-run", "db:add-missing-indices --dry-run",
              "richdocuments:activate-config --help", "update:check", "app:update --showonly")
OCC_GESPERRT = ("user:resetpassword", "user:delete", "user:add", "app:remove", "encryption:", "security:",
                "twofactorauth:", "trashbin:cleanup", "versions:cleanup", "files_external:", "db:convert-type",
                "maintenance:data-fingerprint", "config:import", "user:auth-tokens", "ldap:")


def _ini(text: str) -> dict:
    """var.ini/disks.ini lesen: {"": {…}, "disk1": {…}}"""
    out, ab = {"": {}}, ""
    for z in text.splitlines():
        z = z.strip()
        if z.startswith("[") and z.endswith("]"):
            ab = z[1:-1].strip('"')
            out[ab] = {}
        elif "=" in z and not z.startswith((";", "#")):
            k, _, w = z.partition("=")
            out[ab][k.strip()] = w.strip().strip('"')
    return out


def _startbedenken(var: dict, disks: dict) -> list:
    """Was gegen einen einfachen Array-Start spricht. Leer = Unraid zeigt „Configuration valid“ ohne Rückfrage."""
    out = []
    if var.get("configValid", "yes") != "yes":
        out.append(f"Lizenz/Konfiguration: configValid={var.get('configValid')}")
    if var.get("mdState") not in ("STOPPED", "STARTED"):
        out.append(f"Array-Konfiguration: {var.get('mdState') or 'unbekannt'}")
    aktion = (var.get("mdResyncAction") or "").split(" ")[0]
    if aktion not in ("", "check"):
        out.append(f"der Start würde „{var.get('mdResyncAction')}“ auslösen (recon = Wiederherstellung, clear = Löschen neuer Platten)")
    for name, d in disks.items():
        if not name:
            continue
        st = d.get("status", "")
        # parity2 ist oft nicht belegt; das meldet Unraid als DISK_NP_DSBL
        if st not in ("", "DISK_OK", "DISK_NP") and not (st == "DISK_NP_DSBL" and name == "parity2"):
            out.append(f"{name}: {st}")
        if d.get("state", "").upper().startswith("ERROR:"):
            out.append(f"{name}: {d['state']}")
    return out


# Läuft auf Unraid. Schreibt nur in einen neuen Ordner; Passwörter erscheinen nicht in der Ausgabe.
SICHERN_SH = r"""set -u -o pipefail; umask 077
stack=@STACK@; name=@NAME@; basis=@BASIS@; ziel=@ZIEL@; tmp=$ziel.unvollstaendig
ende() { echo "ABGEBROCHEN: $1"; [ -d "$tmp" ] && echo "Reste liegen in $tmp"; exit 1; }
[ -f "$stack/docker-compose.yml" ] || ende "Stack $name hat keine docker-compose.yml in $stack"
[ -d "$basis" ] || ende "$basis gibt es nicht (Array gestartet? Ordner oder Freigabe muss der Nutzer anlegen)"
[ -e "$ziel" ] && ende "$ziel gibt es schon"
mkdir "$tmp" || ende "Ordner nicht anlegbar"
mkdir "$tmp/stack" || ende "Ordner nicht anlegbar"
for f in "$stack"/* "$stack"/.[!.]*; do
  [ -f "$f" ] || continue
  b=$(basename "$f"); case $b in .entwurf.*) continue;; esac
  cp -p -- "$f" "$tmp/stack/$b" && cmp -s -- "$f" "$tmp/stack/$b" || ende "$b nicht bytegenau kopiert"
  echo "Datei $b: bytegenau"
done
ids=$(docker ps -aq --filter "label=com.docker.compose.project=$name") || ende "Docker antwortet nicht"
[ -n "$ids" ] || ende "keine Container zu Stack $name gefunden, Datenbank daher nicht gesichert"
docker inspect --format '{{.Name}} {{.Config.Image}} {{.Image}} {{.State.Status}}' $ids > "$tmp/images.txt" || ende "Image-Versionen nicht lesbar"
pg=0
for c in $ids; do
  n=$(docker inspect --format '{{.Name}}' "$c"); n=${n#/}
  img=$(docker inspect --format '{{.Config.Image}}' "$c")
  if [ "$(docker inspect --format '{{.State.Running}}' "$c")" != true ]; then
    case $img in *postgres*|*pgvecto*|*timescale*|*postgis*) ende "$n läuft nicht, Datenbank nicht sicherbar";; esac
    echo "Hinweis: $n läuft nicht"; continue
  fi
  if docker exec "$c" sh -c 'command -v mariadbd || command -v mysqld || command -v mongod' >/dev/null 2>&1; then
    ende "$n ist MariaDB/MySQL/MongoDB, das sichert dieses Werkzeug nicht"
  fi
  # Nur echte Server: Auch Programm-Container bringen pg_dump mit, haben aber keinen lokalen Server.
  docker exec "$c" sh -c 'command -v pg_dump >/dev/null && unset PGHOST PGPORT && pg_isready -q' >/dev/null 2>&1 || {
    case $img in *postgres*|*pgvecto*|*timescale*|*postgis*) ende "$n: PostgreSQL antwortet nicht";; esac; continue; }
  pg=$((pg+1))
  P='unset PGHOST PGPORT PGDATABASE; U=${POSTGRES_USER:-postgres}'
  bytes=$(docker exec "$c" sh -c "$P"'; exec psql -U "$U" -d template1 -XAtc "select coalesce(sum(pg_database_size(datname)),0)::bigint from pg_database"') || ende "$n: Größe nicht lesbar"
  frei=$(df -PB1 "$tmp" | awk 'NR==2{print $4}')
  [ "$frei" -gt "$bytes" ] || ende "zu wenig Platz in $basis: frei $frei Byte, Datenbank $bytes Byte"
  docker exec "$c" sh -c "$P"'; exec pg_dumpall -U "$U" --globals-only --no-role-passwords' > "$tmp/$n.rollen.sql" || ende "$n: Rollen nicht lesbar"
  dbs=$(docker exec "$c" sh -c "$P"'; exec psql -U "$U" -d template1 -XAtc "select datname from pg_database where datallowconn and not datistemplate order by 1"') || ende "$n: Datenbanken nicht lesbar"
  [ -n "$dbs" ] || ende "$n: keine Datenbank gefunden"
  while IFS= read -r db; do
    case $db in *[!A-Za-z0-9_.-]*) ende "$n: Datenbankname mit Sonderzeichen";; esac
    z="$tmp/$n.$db.sql.gz"
    docker exec -e "SICHERN_DB=$db" "$c" sh -c "$P"'; exec pg_dump --clean --if-exists -U "$U" --dbname="$SICHERN_DB"' < /dev/null | gzip > "$z" || ende "$n/$db: pg_dump fehlgeschlagen"
    gzip -t "$z" || ende "$n/$db: gzip-Prüfung fehlgeschlagen"
    gzip -dc "$z" | tail -n 20 | grep -q -- '-- PostgreSQL database dump complete' || ende "$n/$db: Dump ohne Abschlusszeile"
    t=$(gzip -dc "$z" | grep -c '^COPY ' || true)
    echo "Dump $n/$db: $(du -h "$z" | cut -f1), $t Tabellen, gzip und Abschlusszeile in Ordnung"
  done <<< "$dbs"
done
[ "$pg" -gt 0 ] || echo "Hinweis: kein PostgreSQL-Container in diesem Stack, nur Dateien gesichert"
( cd "$tmp" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS && sha256sum -c --quiet SHA256SUMS ) || ende "Prüfsummen fehlerhaft"
mv -- "$tmp" "$ziel" || ende "Umbenennen fehlgeschlagen"
echo "VOLLSTÄNDIG: $ziel ($(du -sh "$ziel" | cut -f1))"
echo "Nicht enthalten: Volumes, Uploads, Fotos. Ein Restore wurde nicht getestet."
"""


class Tools:
    class Valves(BaseModel):
        host: str = Field(default="192.168.10.40", description="Adresse des Unraid-Servers")
        port: int = Field(default=22, description="SSH-Port")
        benutzer: str = Field(default="root", description="SSH-Benutzer (bei Unraid root)")
        privater_schluessel: str = Field(default="", description="Privater SSH-Schlüssel (OpenSSH-Format, nur für dieses Werkzeug); öffentlichen Teil in Unraid unter Benutzer root → SSH-Schlüssel eintragen")
        host_fingerprint: str = Field(default="", description="SHA256-Fingerprint des Unraid-Hostschlüssels (ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub); leer = Verbindung wird abgelehnt und der Fingerprint gemeldet")
        lese_ordner: str = Field(default="/mnt/user,/mnt/cache,/boot/config/plugins/compose.manager", description="Kommagetrennt: nur darunter darf unraid_host ls/du ausführen (Inhalte werden nie gelesen)")
        stacks_ordner: str = Field(default="/boot/config/plugins/compose.manager/projects", description="Ordner der Stacks (Compose Manager): je Stack ein Unterordner mit docker-compose.yml")
        erlaubte_aktionen: str = Field(default="ps,logs,config,pull,up,restart,start,stop,down", description="Kommagetrennt, was unraid_stack_aktion darf")
        schreiben_erlaubt: bool = Field(default=True, description="Stacks anlegen und ändern")
        images_loeschen: bool = Field(default=True, description="unraid_image_loeschen erlauben (nur unbenutzte Images, nach Bestätigung, nie mit Zwang)")
        dienst_aktionen: str = Field(default="array_start,docker_start,docker_restart", description="Kommagetrennt, was unraid_array und unraid_docker_dienst dürfen: array_start, array_stop, docker_start, docker_restart, docker_stop")
        max_zeichen: int = Field(default=12000, description="Ausgabe an das Modell kürzen")
        timeout: int = Field(default=300, description="Sekunden je SSH-Aufruf (Obergrenze, auch für das Warten auf Jobs)")
        warten: int = Field(default=45, description="So viele Sekunden auf einen Befehl warten; danach läuft er als Hintergrund-Job weiter und die Antwort nennt die Job-ID")
        sichern_erlaubt: bool = Field(default=True, description="unraid_stack_sichern erlauben (legt nur neue Ordner an, überschreibt und löscht nichts)")
        sicherungs_ordner: str = Field(default="/mnt/user/backups", description="Hierhin schreibt unraid_stack_sichern, je Sicherung ein neuer Unterordner; der Ordner muss schon vorhanden sein")
        kopie_ordner: str = Field(default="", description="Kommagetrennt: nur diese Ordner (und darunter) darf unraid_ordner_holen kopieren, z. B. /mnt/user/appdata/dokuwiki; leer = abgeschaltet. Das Modell kann den Inhalt danach lesen")
        kopie_ziel: str = Field(default="/share/openwebui/inbox", description="Hierhin kopiert unraid_ordner_holen, je Aufruf ein neuer Unterordner")
        kopie_max_mb: int = Field(default=2000, description="Größter Ordner in MB, den unraid_ordner_holen kopiert")
        exec_container: str = Field(default="*", description="Kommagetrennt: Container, in denen unraid_exec Befehle ausführen darf; * = alle")
        exec_schreiben: bool = Field(default=True, description="unraid_exec: chown, chmod, cp, mkdir, touch und ändernde occ-Befehle zulassen")
        exec_schreibpfade: str = Field(default="/config,/data,/var/www,/app/www", description="Kommagetrennt: nur darunter darf unraid_exec schreiben (Pfade im Container)")

    def __init__(self):
        self.valves = self.Valves()

    # ---------------------------------------------------------------- Verbindung

    async def _verbinden(self):
        import asyncssh
        v = self.valves
        if not v.privater_schluessel.strip():
            raise ValueError("Kein privater Schlüssel im Ventil privater_schluessel. Der Nutzer muss ihn eintragen.")
        schluessel = asyncssh.import_private_key(v.privater_schluessel.strip())
        try:
            conn = await asyncio.wait_for(asyncssh.connect(
                v.host, port=v.port, username=v.benutzer, client_keys=[schluessel], known_hosts=None,
                agent_path=None, password=None, kbdint_auth=False, server_host_key_algs=["ssh-ed25519"]), timeout=20)
        except (OSError, asyncio.TimeoutError) as e:
            raise ValueError(f"Unraid unter {v.host}:{v.port} nicht erreichbar ({type(e).__name__}). "
                             "Schläft der Server oder ist er aus?")
        fp = conn.get_server_host_key().get_fingerprint("sha256")
        soll = v.host_fingerprint.strip()
        if not soll or soll != fp:
            conn.close()
            if not soll:
                raise ValueError(f"Host-Fingerprint nicht eingetragen. Der Server meldet {fp}. Der Nutzer vergleicht ihn auf "
                                 "Unraid (ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub) und trägt ihn ins Ventil host_fingerprint ein.")
            raise ValueError(f"Host-Fingerprint stimmt nicht: erwartet {soll}, Server meldet {fp}. Verbindung abgebrochen.")
        return conn

    async def _sh(self, conn, befehl: str, eingabe: Optional[str] = None) -> tuple[int, str]:
        r = await asyncio.wait_for(conn.run(befehl, input=eingabe, check=False), timeout=self.valves.timeout)
        text = ANSI_RE.sub("", (r.stdout or "") + (r.stderr or ""))
        return r.exit_status if r.exit_status is not None else 1, text

    async def _job(self, conn, befehl: str, titel: str) -> tuple[Optional[int], str]:
        """Befehl als Hintergrund-Job starten und bis zum Ventil warten abwarten.
        Fertig: (Exit-Code, Ausgabe). Läuft noch: (None, Hinweis mit Job-ID für das Modell)."""
        q, d = shlex.quote, JOB_ORDNER
        jid = f"{int(time.time())}-{secrets.token_hex(4)}"
        f = f"{d}/{jid}"
        # Läuft derselbe Befehl schon (gleicher Titel, noch kein Exit-Code)? Dann nicht ein zweites Mal starten.
        start = (
            f"mkdir -p {d} && chmod 700 {d} && find {d} -type f -mtime +2 -delete 2>/dev/null; "
            f"for t in {d}/*.titel; do [ -f \"$t\" ] || continue; j=${{t%.titel}}; "
            f"if [ ! -f \"$j.rc\" ] && [ \"$(cat \"$t\")\" = {q(titel)} ]; then echo LAEUFT_SCHON \"${{j##*/}}\"; exit 0; fi; done; "
            f"printf %s {q(titel)} > {f}.titel; date +%s > {f}.start; "
            f"nohup sh -c {q('( ' + befehl + f' ); echo $? > {f}.rc.tmp && mv {f}.rc.tmp {f}.rc')} > {f}.log 2>&1 < /dev/null & "
            f"echo GESTARTET"
        )
        _, aus = await self._sh(conn, start)
        if aus.startswith("LAEUFT_SCHON"):
            alt = aus.split()[1] if len(aus.split()) > 1 else "?"
            return None, (f"Nicht erneut gestartet: derselbe Befehl läuft schon als Job {alt}. "
                          f"Stand mit unraid_job_status(\"{alt}\") abfragen.")
        warten = max(1, min(int(self.valves.warten), int(self.valves.timeout) - 5))
        _, aus = await self._sh(conn, f"timeout {warten} sh -c 'while [ ! -f {f}.rc ]; do sleep 0.2; done'; "
                                      f"if [ -f {f}.rc ]; then echo \"RC=$(cat {f}.rc)\"; cat {f}.log; rm -f {f}.*; "
                                      f"else echo LAEUFT; tail -n 15 {f}.log; fi")
        kopf, _, rest = aus.partition("\n")
        if kopf.startswith("RC="):
            try:
                return int(kopf[3:].strip() or 1), rest
            except ValueError:
                return 1, rest
        return None, (f"Läuft weiter im Hintergrund als Job {jid} (nach {warten} s noch nicht fertig). "
                      f"Nicht erneut starten und nicht warten: Stand später mit unraid_job_status(\"{jid}\") abfragen; "
                      f"im Hauptchat dafür eine Erinnerung mit timer stellen (z. B. 5m).\nBisherige Ausgabe:\n{rest.strip() or '(noch keine)'}")

    def _kurz(self, text: str) -> str:
        n = self.valves.max_zeichen
        text = _schwaerzen(text.strip())
        return text if len(text) <= n else text[: n * 3 // 4] + f" […{len(text)} Zeichen, gekürzt…] " + text[-(n // 4):]

    def _ordner(self, name: str) -> str:
        if not NAME_RE.match(name or ""):
            raise ValueError("Stack-Name: klein, a–z, 0–9, - und _, höchstens 64 Zeichen, z. B. formbricks.")
        return self.valves.stacks_ordner.rstrip("/") + "/" + name

    def _compose(self, name: str, ordner: str, datei: str = "docker-compose.yml") -> str:
        q = shlex.quote
        return (f"cd {q(ordner)} && docker compose -p {q(name)} -f {q(datei)} {MIT_OVERRIDE} "
                f"$( [ -f .env ] && echo --env-file .env ) ")

    @staticmethod
    def _env_verdecken(text: str) -> str:
        out = []
        for z in text.splitlines():
            m = ENV_RE.match(z)
            out.append(f"{m.group(1) or ''}{m.group(2)}={VERDECKT}" if m and m.group(3).strip() else z)
        return "\n".join(out)

    @staticmethod
    def _env_zusammen(neu: str, alt: str) -> str:
        """Werte *** im neuen Text durch die bisherigen ersetzen (Geheimnisse bleiben, ohne dass das Modell sie sieht)."""
        alte = {m.group(2): m.group(3) for z in alt.splitlines() if (m := ENV_RE.match(z))}
        out = []
        for z in neu.splitlines():
            m = ENV_RE.match(z)
            if m and m.group(3).strip() == VERDECKT:
                if m.group(2) not in alte:
                    raise ValueError(f".env: {m.group(2)}={VERDECKT}, aber es gibt keinen bisherigen Wert dafür.")
                z = f"{m.group(1) or ''}{m.group(2)}={alte[m.group(2)]}"
            out.append(z)
        return "\n".join(out) + "\n"

    # ---------------------------------------------------------------- Werkzeuge

    async def unraid_stacks(self, __event_emitter__=None) -> str:
        """
        Listet die Docker-Compose-Stacks auf dem Unraid-Server mit Status (laufend, gestoppt, nie gestartet).
        :return: je Stack eine Zeile
        """
        q = shlex.quote
        o = self.valves.stacks_ordner.rstrip("/")
        try:
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        async with conn:
            _, liste = await self._sh(conn, f"cd {q(o)} 2>/dev/null && for d in */; do [ -f \"$d/docker-compose.yml\" ] && echo \"${{d%/}}\"; done")
            _, laufend = await self._sh(conn, "docker compose ls --all --format '{{.Name}}\t{{.Status}}' 2>/dev/null || docker compose ls --all")
        status = {}
        for z in laufend.splitlines():
            teile = z.split("\t") if "\t" in z else z.split(None, 1)
            if len(teile) == 2:
                status[teile[0].strip()] = teile[1].strip()
        namen = [n for n in liste.split() if n]
        if not namen and not status:
            return f"Keine Stacks in {o} und keine Compose-Projekte gefunden."
        zeilen = [f"- {n}: {status.get(n, 'nie gestartet')}" for n in namen]
        fremd = [f"- {n}: {s} (nicht in {o})" for n, s in status.items() if n not in namen]
        return "\n".join(zeilen + fremd)

    async def unraid_stack_lesen(self, name: str, __event_emitter__=None) -> str:
        """
        Zeigt docker-compose.yml, docker-compose.override.yml und .env eines Stacks. Werte in .env erscheinen als ***.
        :param name: Stack-Name, z. B. formbricks
        :return: Inhalt der Dateien
        """
        try:
            ordner = self._ordner(name)
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        q = shlex.quote
        async with conn:
            rc, compose = await self._sh(conn, f"cat {q(ordner + '/docker-compose.yml')}")
            if rc:
                return f"Fehler: Stack {name} hat keine docker-compose.yml in {ordner}."
            rc_env, env = await self._sh(conn, f"cat {q(ordner + '/.env')} 2>/dev/null")
            rc_ov, override = await self._sh(conn, f"cat {q(ordner + '/' + OVERRIDE)} 2>/dev/null")
        teile = [_anzeige(ordner + "/docker-compose.yml"), compose.rstrip()]
        if not rc_ov and override.strip():
            teile += ["", _anzeige(f"{ordner}/{OVERRIDE}", " (gilt zusätzlich, hier nur lesbar)"), override.rstrip()]
        if not rc_env and env.strip():
            teile += ["", _anzeige(ordner + "/.env", f" (Werte verdeckt; beim Schreiben {VERDECKT} lassen, um sie zu behalten)"),
                      self._env_verdecken(env)]
        return self._kurz("\n".join(teile))

    async def unraid_stack_schreiben(self, name: str, compose: Optional[str] = None, env: Optional[str] = None, neu: bool = False,
                                     sicherung: bool = True, __event_emitter__=None) -> str:
        """
        Legt einen Stack an (neu=true) oder ersetzt dessen docker-compose.yml und optional .env. Prüft vorher mit
        docker compose config; die bisherigen Dateien kommen nach backup/ im Stack-Ordner, außer bei sicherung=false. Startet nichts.
        Soll nur die .env anders werden (z. B. eine Version), compose weglassen: docker-compose.yml bleibt dann bytegenau.
        In env Werte mit *** lassen, um bisherige Geheimnisse zu behalten. Die Antwort nennt die geänderten Zeilen.
        :param name: Stack-Name, z. B. formbricks
        :param compose: vollständiger Inhalt der docker-compose.yml ohne die Anzeigezeilen (===); weglassen, wenn sie gleich bleibt
        :param env: optional vollständiger Inhalt der .env (KEY=Wert je Zeile)
        :param neu: true für einen neuen Stack; ein bestehender wird dann nicht überschrieben
        :param sicherung: false, wenn der Nutzer keine Sicherung möchte; dann ohne Rückfrage und ohne Kopie ändern
        :return: Ergebnis der Prüfung, geänderte Zeilen und abgelegte Sicherung
        """
        if not self.valves.schreiben_erlaubt:
            return "Fehler: Schreiben ist abgeschaltet (Ventil schreiben_erlaubt)."
        if compose is not None and not compose.strip():
            compose = None
        if compose is None and (neu or env is None):
            return "Fehler: " + ("Ein neuer Stack braucht compose." if neu else "Weder compose noch env angegeben, nichts zu tun.")
        try:
            ordner = self._ordner(name)
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        q = shlex.quote
        stempel = time.strftime("%Y%m%d-%H%M%S")
        async with conn:
            rc, _ = await self._sh(conn, f"test -f {q(ordner + '/docker-compose.yml')}")
            vorhanden = rc == 0
            if neu and vorhanden:
                return f"Fehler: Stack {name} gibt es schon. Zum Ändern neu=false."
            if not neu and not vorhanden:
                return f"Fehler: Stack {name} gibt es nicht. Zum Anlegen neu=true."
            alt_compose = alt_env = ""
            if vorhanden:
                rc, alt_compose = await self._sh(conn, f"cat {q(ordner + '/docker-compose.yml')}")
                if rc:
                    return "Fehler: bisherige docker-compose.yml nicht lesbar, nichts geändert."
                _, alt_env = await self._sh(conn, f"cat {q(ordner + '/.env')} 2>/dev/null")
            compose = alt_compose if compose is None else _ohne_anzeige(compose, ordner + "/docker-compose.yml", alt_compose)
            await self._sh(conn, f"mkdir -p {q(ordner)}")
            if VERDECKT in compose and compose != alt_compose:
                # geschwärzte Werte aus unraid_stack_lesen: bisherige Werte wieder einsetzen
                if not vorhanden:
                    return f"Fehler: compose enthält {VERDECKT}, aber es gibt keine bisherige Datei mit echten Werten."
                try:
                    compose = _wiederherstellen(compose, alt_compose, "docker-compose.yml")
                except ValueError as e:
                    return f"Fehler: {e} Nichts geändert."
            if env is not None:
                try:
                    env = self._env_zusammen(_ohne_anzeige(env, ordner + "/.env", alt_env), alt_env)
                except ValueError as e:
                    return f"Fehler: {e}"
            if vorhanden:
                compose = _wie_bisher(compose, alt_compose)
                env = env if env is None else _wie_bisher(env, alt_env)
                if env == alt_env:
                    env = None
                if compose == alt_compose and env is None:
                    return f"Unverändert: Inhalt ist gleich, {ordner} wurde nicht angefasst."
            gleich = vorhanden and compose == alt_compose
            # Entwurf neben die echten Dateien, prüfen, erst dann ersetzen
            await self._sh(conn, f"cat > {q(ordner + '/.entwurf.yml')}", compose)
            if env is not None:
                await self._sh(conn, f"cat > {q(ordner + '/.entwurf.env')}", env)
            env_arg = "--env-file .entwurf.env" if env is not None else "$( [ -f .env ] && echo --env-file .env )"
            rc, pruef = await self._sh(conn, f"cd {q(ordner)} && docker compose -p {q(name)} -f .entwurf.yml {MIT_OVERRIDE} {env_arg} config -q")
            if rc:
                await self._sh(conn, f"rm -f {q(ordner + '/.entwurf.yml')} {q(ordner + '/.entwurf.env')}")
                if not vorhanden:
                    await self._sh(conn, f"rmdir {q(ordner)} 2>/dev/null")
                return "Fehler: docker compose config lehnt die Datei ab, nichts geändert:\n" + self._kurz(pruef)
            schritte = []
            if vorhanden and not sicherung:
                schritte.append("ohne Sicherung")
            elif vorhanden:
                await self._sh(conn, f"mkdir -p {q(ordner + '/backup')} && cp -p {q(ordner + '/docker-compose.yml')} "
                                     f"{q(ordner + '/backup/docker-compose.' + stempel + '.yml')}")
                schritte.append(f"Sicherung backup/docker-compose.{stempel}.yml")
                if env is not None:
                    await self._sh(conn, f"[ -f {q(ordner + '/.env')} ] && cp -p {q(ordner + '/.env')} {q(ordner + '/backup/env.' + stempel)}")
            # Unveränderte Compose-Datei nicht neu schreiben: Sie bleibt so bytegenau.
            rc, aus = await self._sh(conn, (f"rm -f {q(ordner + '/.entwurf.yml')}" if gleich else
                                            f"mv {q(ordner + '/.entwurf.yml')} {q(ordner + '/docker-compose.yml')}")
                                           + (f" && mv {q(ordner + '/.entwurf.env')} {q(ordner + '/.env')} && chmod 600 {q(ordner + '/.env')}"
                                              if env is not None else ""))
            if rc:
                return "Fehler beim Ersetzen: " + self._kurz(aus)
            if not vorhanden:
                await self._sh(conn, f"[ -f {q(ordner + '/name')} ] || printf %s {q(name)} > {q(ordner + '/name')}")
        dateien = ([] if gleich else ["docker-compose.yml"]) + ([".env"] if env is not None else [])
        diff = ""
        if vorhanden:
            diff = ("\ndocker-compose.yml: bytegenau unverändert" if gleich else
                    "\nÄnderungen in docker-compose.yml:\n" + self._kurz(_unterschiede(alt_compose, compose, False)))
            if env is not None:
                diff += "\nÄnderungen in .env:\n" + self._kurz(_unterschiede(alt_env, env, True))
        return (f"{'Angelegt' if not vorhanden else 'Geändert'}: {ordner}/{' und '.join(dateien)}"
                + "; docker compose config ohne Fehler"
                + (f"; {', '.join(schritte)}" if schritte else "") + ". Gestartet wird erst mit unraid_stack_aktion(up)." + diff)

    async def unraid_stack_vergleichen(self, name: str, sicherung: str = "", wiederherstellen: Optional[list[str]] = None,
                                       __event_emitter__=None) -> str:
        """
        Vergleicht docker-compose.yml, docker-compose.override.yml und .env eines Stacks Byte für Byte mit einer Sicherung
        aus unraid_stack_sichern und zeigt die Unterschiede ohne Geheimnisse. Holt auf Wunsch einzelne dieser Dateien
        zurück (nur nach Bestätigung durch den Nutzer); die bisherige kommt vorher nach backup/. Startet nichts.
        :param name: Stack-Name, z. B. immich
        :param sicherung: Ordnername der Sicherung, z. B. immich-pre-v4.0.1-20261229-082708; leer = Liste der Sicherungen
        :param wiederherstellen: Dateinamen, die zurückgeholt werden sollen, z. B. ["docker-compose.yml"]; leer = nur vergleichen
        :return: je Datei bytegleich oder Unterschiede
        """
        if isinstance(wiederherstellen, str):
            wiederherstellen = [wiederherstellen]
        holen = [str(d).strip() for d in (wiederherstellen or []) if str(d).strip()]
        if any(d not in STACK_DATEIEN for d in holen):
            return f"Fehler: wiederherstellen nur mit {', '.join(STACK_DATEIEN)}. Nichts geändert."
        if holen and not self.valves.schreiben_erlaubt:
            return "Fehler: Schreiben ist abgeschaltet (Ventil schreiben_erlaubt)."
        basis = self.valves.sicherungs_ordner.strip().rstrip("/")
        if not PFAD_RE.match(basis) or ".." in basis:
            return "Fehler: Ventil sicherungs_ordner ist kein gültiger absoluter Pfad."
        sicherung = sicherung.strip().rstrip("/").removeprefix(basis + "/")
        try:
            ordner = self._ordner(name)
            muster = re.compile(re.escape(name) + r"-(?:[A-Za-z0-9._-]+-)?\d{8}-\d{6}")
            if sicherung and (not muster.fullmatch(sicherung) or ".." in sicherung):
                return f"Fehler: „{sicherung}“ ist kein Name einer fertigen Sicherung von {name}. Ohne sicherung aufrufen, um sie aufzulisten."
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        q = shlex.quote
        async with conn:
            if not sicherung:
                _, aus = await self._sh(conn, f"ls -1 {q(basis)} 2>/dev/null")
                alle = sorted((z for z in aus.splitlines() if muster.fullmatch(z)), key=lambda z: z[-15:], reverse=True)
                return "Sicherungen (neueste zuerst):\n" + "\n".join(alle[:20]) if alle else f"Keine fertige Sicherung von {name} in {basis}."
            quelle = f"{basis}/{sicherung}/stack"
            rc, _ = await self._sh(conn, f"cd {q(f'{basis}/{sicherung}')} && test -f stack/docker-compose.yml && test -f {q(ordner + '/docker-compose.yml')} && sha256sum -c --quiet SHA256SUMS")
            if rc:
                return "Fehler: Sicherung oder Stack fehlt, oder die Prüfsummen der Sicherung stimmen nicht. Nichts geändert."
            teile = []
            if holen:
                stempel = time.strftime("%Y%m%d-%H%M%S")
                for d in holen:
                    ziel, neu, weg = f"{ordner}/{d}", f"{ordner}/.entwurf.zurueck", f"{ordner}/backup/{d.lstrip('.')}.{stempel}"
                    rc, aus = await self._sh(conn, f"test -f {q(quelle + '/' + d)} && mkdir -p {q(ordner + '/backup')} && "
                                                   f"{{ [ ! -f {q(ziel)} ] || {{ cp -- {q(ziel)} {q(weg)} && cmp -s -- {q(ziel)} {q(weg)}; }}; }} && "
                                                   f"cp -- {q(quelle + '/' + d)} {q(neu)} && cmp -s -- {q(quelle + '/' + d)} {q(neu)} && mv -f -- {q(neu)} {q(ziel)}"
                                                   + (f" && chmod 600 {q(ziel)}" if d == ".env" else ""))
                    if rc:
                        return "\n".join(teile + [f"Fehler: {d} nicht wiederhergestellt. {self._kurz(aus)}"])
                    teile.append(f"{d}: wiederhergestellt, vorige Fassung unter {weg}")
            for d in STACK_DATEIEN:
                a, b = f"{quelle}/{d}", f"{ordner}/{d}"
                _, aus = await self._sh(conn, f"[ -f {q(a)} ] && echo A; [ -f {q(b)} ] && echo B; cmp -s -- {q(a)} {q(b)} && echo GLEICH")
                da = aus.split()
                if "GLEICH" in da:
                    teile.append(f"{d}: bytegleich")
                elif da == ["A"]:
                    teile.append(f"{d}: fehlt jetzt im Stack")
                elif da == ["B"]:
                    teile.append(f"{d}: neu, nicht in der Sicherung")
                elif da:
                    _, alt = await self._sh(conn, f"cat {q(a)}")
                    _, jetzt = await self._sh(conn, f"cat {q(b)}")
                    teile.append(f"{d}: ANDERS (- Sicherung, + jetzt)\n" + _unterschiede(alt, jetzt, d == ".env"))
            if holen:
                rc, aus = await self._sh(conn, self._compose(name, ordner) + "config -q")
                teile.append("docker compose config: " + ("ohne Fehler" if rc == 0 else "FEHLER\n" + aus))
        return self._kurz("\n".join(teile))

    async def unraid_stack_aktion(self, name: str, aktion: str, dienst: str = "", __event_emitter__=None) -> str:
        """
        Führt docker compose für einen Stack aus: ps, logs (letzte 200 Zeilen), config, pull, up (im Hintergrund),
        restart, start, stop, down (entfernt Container, keine Volumes). Optional nur für einen Dienst.
        :param name: Stack-Name, z. B. formbricks
        :param aktion: ps, logs, config, pull, up, restart, start, stop oder down
        :param dienst: optional ein Dienst aus der docker-compose.yml
        :return: Ausgabe von docker compose
        """
        aktion = (aktion or "").strip().lower()
        erlaubt = {a.strip() for a in self.valves.erlaubte_aktionen.split(",") if a.strip()}
        if aktion not in erlaubt:
            return f"Fehler: Aktion {aktion or '(leer)'} nicht erlaubt. Erlaubt: {', '.join(sorted(erlaubt))}."
        if dienst and not NAME_RE.match(dienst.lower()):
            return "Fehler: ungültiger Dienstname."
        try:
            ordner = self._ordner(name)
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        zusatz = {"up": "up -d --remove-orphans", "logs": "logs --no-color --tail 200", "config": "config",
                  "ps": "ps -a", "down": "down --remove-orphans"}.get(aktion, aktion)
        befehl = self._compose(name, ordner) + zusatz + (" " + shlex.quote(dienst) if dienst else "") + " 2>&1"
        if __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": f"Unraid: {name} {aktion}", "done": False}})
        try:
            async with conn:
                rc, _ = await self._sh(conn, f"test -f {shlex.quote(ordner + '/docker-compose.yml')}")
                if rc:
                    return f"Fehler: Stack {name} hat keine docker-compose.yml in {ordner}."
                rc, aus = await self._job(conn, befehl, f"stack {name} {aktion} {dienst}".strip())
        except asyncio.TimeoutError:
            return f"Fehler: {aktion} dauerte länger als {self.valves.timeout} s (Ventil timeout). Mit ps nachsehen."
        finally:
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": f"Unraid: {name} {aktion}", "done": True}})
        if rc is None:
            return self._kurz(aus)
        if aktion == "config":
            aus = re.sub(r"^(\s*[A-Za-z0-9_]*(?:PASS|KEY|SECRET|TOKEN)[A-Za-z0-9_]*\s*:\s*).+$", r"\1" + VERDECKT, aus, flags=re.M | re.I)
        return f"exit {rc}\n" + self._kurz(aus or "(keine Ausgabe)")

    async def unraid_stack_sichern(self, name: str, zweck: str = "", __event_emitter__=None) -> str:
        """
        Sichert einen Stack vor einem Update in einen neuen Ordner: alle Compose- und Env-Dateien bytegenau, die laufenden
        Image-Versionen und von jedem PostgreSQL-Container des Stacks einen geprüften Dump je Datenbank (gzip). Der Stack
        läuft dabei weiter. Überschreibt und löscht nichts. Nicht enthalten: Volumes, Uploads, Fotos und andere Datenbanken.
        :param name: Stack-Name, z. B. immich
        :param zweck: optional kurzer Zusatz für den Ordnernamen, z. B. pre-v4.0.1
        :return: Ordner, Dateien mit Größe und Prüfergebnis, oder Fehler
        """
        if not self.valves.sichern_erlaubt:
            return "Fehler: Sichern ist abgeschaltet (Ventil sichern_erlaubt). Nicht auf anderem Weg versuchen."
        if zweck and (not ZWECK_RE.match(zweck) or ".." in zweck):
            return "Fehler: zweck nur a–z, 0–9, Punkt, - und _, höchstens 61 Zeichen."
        basis = self.valves.sicherungs_ordner.strip().rstrip("/")
        if not PFAD_RE.match(basis) or ".." in basis:
            return "Fehler: Ventil sicherungs_ordner ist kein gültiger absoluter Pfad."
        try:
            ordner = self._ordner(name)
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        q = shlex.quote
        ziel = f"{basis}/{name}-{zweck + '-' if zweck else ''}{time.strftime('%Y%m%d-%H%M%S')}"
        # Erst nach <ziel>.unvollstaendig schreiben, am Ende umbenennen: Ein fertiger Name heißt vollständig und geprüft.
        skript = SICHERN_SH.replace("@STACK@", q(ordner)).replace("@NAME@", q(name)).replace("@BASIS@", q(basis)).replace("@ZIEL@", q(ziel))
        if __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": f"Unraid: {name} sichern", "done": False}})
        try:
            async with conn:
                rc, aus = await self._job(conn, "bash -c " + q(skript) + " 2>&1", f"sichern {name}")
        except asyncio.TimeoutError:
            return f"Fehler: dauerte länger als {self.valves.timeout} s (Ventil timeout)."
        finally:
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": f"Unraid: {name} sichern", "done": True}})
        if rc is None:
            return self._kurz(aus) + "\nFertig ist die Sicherung erst, wenn dort „VOLLSTÄNDIG“ steht."
        return ("" if rc == 0 else "Fehler: Sicherung NICHT vollständig, Update nicht beginnen.\n") + self._kurz(aus or "(keine Ausgabe)")

    async def unraid_ordner_holen(self, pfad: str, unterordner: Optional[list[str]] = None, __event_emitter__=None) -> str:
        """
        Kopiert einen freigegebenen Ordner vom Unraid-Server bytegenau in einen neuen Ordner der Inbox, wo das Terminal ihn lesen kann,
        z. B. für eine Migration: pfad="/mnt/user/appdata/dokuwiki/dokuwiki/data", unterordner=["pages", "meta", "media"].
        Jede Datei wird per SHA-256 mit dem Original verglichen. Auf Unraid wird nur gelesen. Dafür nicht cat oder base64 über unraid_exec nehmen.
        Den genauen Pfad vorher mit unraid_host ("ls …") nachsehen. Dateien mit Zugangsdaten und Symlinks werden ausgelassen und gezählt.
        :param pfad: absoluter Ordner auf Unraid (Host-Pfad, nicht der Pfad im Container)
        :param unterordner: optional nur diese Unterordner von pfad (Liste), sonst alles
        :return: Zielordner mit Anzahl und Größe, oder Fehler
        """
        v = self.valves
        frei = [o.strip().rstrip("/") for o in v.kopie_ordner.split(",") if o.strip().rstrip("/")]
        if not frei:
            return "Fehler: Kein Ordner zum Kopieren freigegeben. Der Nutzer trägt ihn im Ventil kopie_ordner ein."
        if isinstance(unterordner, str):
            unterordner = [u for u in re.split(r"[,\n]", unterordner) if u.strip()]
        unter = [str(u).strip().strip("/") for u in unterordner or []]
        for x in [pfad or "", *("/" + u for u in unter)]:
            if not PFAD_RE.match(x) or ".." in x or x == "/":
                return f"Fehler: ungültiger Pfad {x!r} (absolut, ohne '..' und ohne Sonderzeichen; unterordner relativ zu pfad)."
        basis = Path(v.kopie_ziel)
        if not basis.is_dir():
            return f"Fehler: Zielordner {basis} gibt es nicht (Ventil kopie_ziel)."
        try:
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"

        async def status(text, fertig=False):
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": f"Unraid: {text}", "done": fertig}})

        async def roh(befehl, **k):
            return await asyncio.wait_for(conn.run(befehl, check=False, encoding=None, **k), timeout=v.timeout)

        q = shlex.quote
        ziel = teil = archiv = None
        try:
            async with conn:
                echte = []
                for x in [pfad] + [pfad.rstrip("/") + "/" + u for u in unter]:
                    rc, e = await self._sh(conn, f"realpath -e -- {q(x)}")
                    e = e.strip()
                    if rc or not any(e == o or e.startswith(o + "/") for o in frei):
                        return f"Fehler: {x} nicht vorhanden oder nicht freigegeben (Ventil kopie_ordner: {', '.join(frei)}). Nichts kopiert."
                    rc, _ = await self._sh(conn, f"test -d {q(e)}")
                    if rc:
                        return f"Fehler: {x} ist kein Ordner. Nichts kopiert."
                    echte.append(e)
                wurzel = echte[0]
                if any(not e.startswith(wurzel + "/") for e in echte[1:]):
                    return "Fehler: Ein Unterordner liegt über einen Symlink außerhalb von pfad. Nichts kopiert."
                was = " ".join(q("./" + e[len(wurzel) + 1:]) for e in echte[1:]) or "."
                geheim = "\\( " + " -o ".join(f"-iname {q(m)}" for m in HOLEN_AUSSER) + " \\)"
                finde = f"cd {q(wurzel)} && find {was} -type f ! {geheim}"
                await status("Dateien zählen")
                rc, aus = await self._sh(conn, f"{finde} -printf '%s\\n' | awk '{{n++; s+=$1}} END {{printf \"%d %.0f\\n\", n, s}}'; "
                                               f"find {was} -type f {geheim} | wc -l; find {was} -type l | wc -l")
                zahlen = aus.split()
                if rc or len(zahlen) != 4 or not all(z.isdigit() for z in zahlen):
                    return f"Fehler: Ordner nicht lesbar: {self._kurz(aus)}"
                n, groesse, aus_geheim, links = map(int, zahlen)
                _, aus = await self._sh(conn, f"cd {q(wurzel)} && find {was} \\( -type f {geheim} -o -type l \\) | head -n 30")
                fehlt = ", ".join(z[2:] for z in aus.splitlines())
                if not n:
                    return f"Fehler: keine kopierbaren Dateien in {pfad} (ausgelassen: {aus_geheim} mit Zugangsdaten, {links} Symlinks)."
                if groesse > v.kopie_max_mb * 1_000_000:
                    return f"Fehler: {groesse / 1e6:.0f} MB, erlaubt sind {v.kopie_max_mb} MB (Ventil kopie_max_mb). Mit unterordner eingrenzen."
                if shutil.disk_usage(basis).free < groesse * 2.2 + 200_000_000:
                    return "Fehler: zu wenig freier Platz im Zielordner. Nichts kopiert."
                name = re.sub(r"[^A-Za-z0-9._-]", "_", wurzel.rsplit("/", 1)[-1]).lstrip(".") or "ordner"
                ziel = basis / time.strftime("%Y-%m-%d") / f"unraid-{name}-{time.strftime('%H%M%S')}-{secrets.token_hex(2)}"
                ziel.parent.mkdir(exist_ok=True)
                teil, archiv = Path(f"{ziel}.unvollstaendig"), Path(f"{ziel}.tar.gz.teil")
                await status(f"{n} Dateien kopieren ({groesse / 1e6:.1f} MB)")
                r = await roh(f"set -o pipefail; {finde} -print0 | tar --null --no-recursion -T - -czf -", stdout=str(archiv))
                if r.exit_status:
                    return f"Fehler: Kopieren abgebrochen (exit {r.exit_status}): {self._kurz((r.stderr or b'').decode('utf-8', 'replace'))}"
                await status("Prüfsummen vergleichen")
                s = await roh(f"set -o pipefail; {finde} -print0 | xargs -0 sha256sum -z --")
                if s.exit_status:
                    return f"Fehler: Prüfsummen auf Unraid nicht lesbar: {self._kurz((s.stderr or b'').decode('utf-8', 'replace'))}"
            soll = {}
            for z in s.stdout.split(b"\0"):
                if z:
                    soll[os.path.normpath(os.fsdecode(z[66:]))] = z[:64].decode()

            def auspacken():
                ist = {}
                teil.mkdir()
                with tarfile.open(archiv, "r:gz") as t:
                    for m in t:
                        rel = os.path.normpath(m.name)
                        if not m.isfile() or rel.startswith(("/", "..")):
                            raise ValueError(f"unerwarteter Eintrag im Archiv: {m.name!r}")
                        d = teil / rel
                        d.parent.mkdir(parents=True, exist_ok=True)
                        h = hashlib.sha256()
                        with t.extractfile(m) as quelle, open(d, "xb") as f:
                            while b := quelle.read(1 << 20):
                                h.update(b)
                                f.write(b)
                        os.utime(d, (m.mtime, m.mtime))
                        ist[rel] = h.hexdigest()
                return ist

            ist = await asyncio.to_thread(auspacken)
            if ist != soll:
                falsch = sorted(k for k in soll.keys() | ist.keys() if soll.get(k) != ist.get(k))
                return (f"Fehler: {len(falsch)} Dateien weichen vom Original ab, z. B. {', '.join(ascii(k) for k in falsch[:5])}. "
                        "Kopie verworfen. Vermutlich wurde währenddessen geschrieben: noch einmal versuchen.")
            teil.rename(ziel)
            je: dict = {}
            for k in ist:
                je[k.split("/", 1)[0] if "/" in k else "(oberste Ebene)"] = je.get(k.split("/", 1)[0] if "/" in k else "(oberste Ebene)", 0) + 1
            return (f"VOLLSTÄNDIG: {ziel}\n{len(ist)} Dateien, {groesse / 1e6:.1f} MB, alle per SHA-256 mit dem Original verglichen.\n"
                    + "Je Ordner: " + ", ".join(f"{k} {c}" for k, c in sorted(je.items())[:40])
                    + f"\nAusgelassen: {aus_geheim} Dateien mit Zugangsdaten, {links} Symlinks, leere Ordner."
                    + (f" Dem Nutzer nennen, falls davon etwas gebraucht wird: {_schwaerzen(fehlt)}" if fehlt else "")
                    + "\nDie Inbox wird regelmäßig aufgeräumt: Dauerhaftes woanders ablegen. Auf Unraid wurde nichts geändert.")
        except asyncio.TimeoutError:
            return f"Fehler: dauerte länger als {v.timeout} s (Ventil timeout). Mit unterordner eingrenzen."
        except (OSError, ValueError, tarfile.TarError) as e:
            return f"Fehler: {e}. Kopie verworfen."
        finally:
            if archiv:
                archiv.unlink(missing_ok=True)
                shutil.rmtree(teil, ignore_errors=True)
            await status("Kopieren beendet", True)

    async def unraid_docker(self, befehl: str, __event_emitter__=None) -> str:
        """
        Lesender Docker-Befehl auf Unraid zur Fehlersuche, ohne das Wort docker: z. B. "ps -a",
        "logs --tail 100 formbricks", "inspect formbricks", "stats --no-stream", "system df", "compose ls".
        :param befehl: Befehl nach "docker", nur ps, logs, inspect, images, stats, top, port, version, info, network ls/inspect, volume ls/inspect, system df, compose ls/ps
        :return: Ausgabe des Befehls
        """
        if re.search(r"[;&|`$<>\n\\]", befehl or ""):
            return "Fehler: keine Shell-Zeichen (; & | ` $ < > Zeilenumbruch)."
        try:
            teile = shlex.split(befehl or "")
        except ValueError as e:
            return f"Fehler: {e}"
        if teile and teile[0] == "docker":
            teile = teile[1:]
        if not teile or teile[0] not in DOCKER_LESEND:
            return ("Fehler: nur lesende Befehle: " + ", ".join(sorted(DOCKER_LESEND)) + ". Images löschen: unraid_image_loeschen. "
                    "Gesperrtes nicht auf anderem Weg (z. B. ssh) versuchen, sondern dem Nutzer sagen.")
        if teile[0] in DOCKER_UNTER and (len(teile) < 2 or teile[1] not in DOCKER_UNTER[teile[0]]):
            return f"Fehler: docker {teile[0]} nur mit {', '.join(sorted(DOCKER_UNTER[teile[0]]))}."
        if teile[0] == "stats" and "--no-stream" not in teile:
            teile.append("--no-stream")
        if teile[0] == "logs" and not any(t.startswith("--tail") or t == "-n" for t in teile):
            teile[1:1] = ["--tail", "200"]
        if teile[0] == "logs" and any(t in ("-f", "--follow") for t in teile):
            return "Fehler: logs ohne -f/--follow."
        try:
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        befehl = "docker " + " ".join(shlex.quote(t) for t in teile)
        async with conn:
            rc, aus = await self._job(conn, befehl + " 2>&1", befehl)
        if rc is None:
            return self._kurz(aus)
        if teile[0] == "inspect":
            aus = re.sub(r'("(?:[A-Z0-9_]*(?:PASS|KEY|SECRET|TOKEN)[A-Z0-9_]*)=)[^"]*"', r'\1' + VERDECKT + '"', aus, flags=re.I)
        return f"exit {rc}\n" + self._kurz(aus or "(keine Ausgabe)")

    async def unraid_host(self, befehle: list[str], __event_emitter__=None) -> str:
        """
        Lesende Host-Abfragen auf Unraid, mehrere in einer Verbindung, z. B. ["ls /mnt/user/appdata/nc", "du /mnt/user/appdata/nc", "free", "uptime"].
        Erlaubt: ls <pfad> (Ordnerinhalt mit Größen), du <pfad> (Gesamtgröße), du1 <pfad> (Größe je Unterordner), df, free, uptime, nproc.
        Pfade absolut unter den freigegebenen Ordnern (Ventil lese_ordner). Dateiinhalte werden nicht gelesen.
        :param befehle: Liste der Abfragen (als Liste, nicht als Text), höchstens 10
        :return: je Abfrage Exit-Code und Ausgabe
        """
        if isinstance(befehle, str):
            befehle = [b for b in befehle.splitlines() if b.strip()]
        if not isinstance(befehle, list) or not befehle or len(befehle) > 10:
            return "Fehler: befehle muss eine Liste mit 1 bis 10 Abfragen sein."
        erlaubt = [o.strip().rstrip("/") for o in self.valves.lese_ordner.split(",") if o.strip()]
        plan = []
        for b in befehle:
            b = " ".join(str(b).split())
            name, _, pfad = b.partition(" ")
            if name not in HOST_BEFEHLE:
                return f"Fehler bei „{b}“: erlaubt sind {', '.join(HOST_BEFEHLE)}. Nichts ausgeführt."
            cmd, braucht_pfad = HOST_BEFEHLE[name]
            if braucht_pfad:
                if not PFAD_RE.match(pfad) or ".." in pfad:
                    return f"Fehler bei „{b}“: absoluter Pfad ohne '..' und ohne Sonderzeichen nötig. Nichts ausgeführt."
            elif pfad:
                return f"Fehler bei „{b}“: {name} ohne Pfad. Nichts ausgeführt."
            plan.append((b, cmd, pfad.rstrip("/") or "/" if braucht_pfad else ""))
        try:
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        q = shlex.quote
        je = max(800, self.valves.max_zeichen // len(plan))
        teile = []
        async with conn:
            for i, (b, cmd, pfad) in enumerate(plan, 1):
                if __event_emitter__:
                    await __event_emitter__({"type": "status", "data": {"description": f"Unraid {i}/{len(plan)}: {b}", "done": False}})
                if pfad:
                    # Symlinks auflösen, dann gegen die freigegebenen Ordner prüfen
                    rc, echt = await self._sh(conn, f"realpath -e -- {q(pfad)}")
                    echt = echt.strip()
                    if rc or not any(echt == o or echt.startswith(o + "/") for o in erlaubt):
                        teile.append(f"## {b}\nFehler: Pfad nicht vorhanden oder nicht freigegeben (Ventil lese_ordner: {', '.join(erlaubt)}).")
                        continue
                    befehl = f"{cmd} {q(echt)} 2>&1"
                else:
                    befehl = cmd + " 2>&1"
                try:
                    rc, aus = await self._job(conn, befehl, f"host {b}")
                except asyncio.TimeoutError:
                    teile.append(f"## {b}\nFehler: länger als {self.valves.timeout} s (Ventil timeout).")
                    continue
                aus = _schwaerzen(aus.strip())
                if len(aus) > je:
                    aus = aus[: je * 3 // 4] + f"\n[…{len(aus)} Zeichen, gekürzt…]\n" + aus[-(je // 4):]
                teile.append(f"## {b}\n" + (aus if rc is None else f"exit {rc}\n{aus or '(keine Ausgabe)'}"))
        if __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": "Unraid: fertig", "done": True}})
        return "\n\n".join(teile)

    def _exec_pruefen(self, befehl: str) -> tuple:
        """Gibt (argumente, schreibend, fehler) zurück."""
        if re.search(r"[;&|`$<>\n\\]", befehl or ""):
            return None, False, "keine Shell-Zeichen (; & | ` $ < > Zeilenumbruch)"
        try:
            a = shlex.split(befehl or "")
        except ValueError as e:
            return None, False, str(e)
        if not a:
            return None, False, "leerer Befehl"
        if any(".." in x for x in a):
            return None, False, "'..' ist nicht erlaubt"
        cmd = a[0]
        if cmd == "occ":
            rest = " ".join(a[1:])
            unter = a[1] if len(a) > 1 else "list"
            if any(unter.startswith(g) for g in OCC_GESPERRT):
                return None, False, f"occ {unter} ist gesperrt (Benutzer, Verschlüsselung, Sicherheit, Löschen)"
            lesend = unter in ("status", "check", "list", "help") or any(rest == o or rest.startswith(o + " ") or unter == o for o in OCC_LESEND)
            return a, not lesend, None
        if tuple(a) in EXEC_GENAU:
            return a, False, None
        if cmd in EXEC_LESEND:
            if cmd == "find" and any(x in FIND_VERBOTEN for x in a):
                return None, False, f"find ohne {', '.join(sorted(FIND_VERBOTEN))}"
            if cmd == "tail" and any(x in ("-f", "-F", "--follow") for x in a):
                return None, False, "tail ohne -f"
            return a, False, None
        if cmd in EXEC_SCHREIBEND:
            pfade = [x for x in a[1:] if x.startswith("/")]
            erlaubt = [p.strip().rstrip("/") for p in self.valves.exec_schreibpfade.split(",") if p.strip()]
            if not pfade:
                return None, True, f"{cmd} braucht absolute Pfade"
            for x in pfade:
                if not any(x == p or x.startswith(p + "/") for p in erlaubt):
                    return None, True, f"Pfad {x} nicht freigegeben (Ventil exec_schreibpfade: {', '.join(erlaubt)})"
            if cmd == "cp":
                a = ["cp", "-n"] + [x for x in a[1:] if x != "-n"]   # nie überschreiben
            return a, True, None
        return None, False, (f"Befehl {cmd} nicht erlaubt. Lesend: occ (lesende Unterbefehle), {', '.join(sorted(EXEC_LESEND))}, "
                             f"php -v/-m, nginx -t; schreibend: {', '.join(sorted(EXEC_SCHREIBEND))} und ändernde occ-Befehle. "
                             f"Nicht möglich: rm, mv, sh, Skripte, Netzwerk. Datenbank-Dump und Sicherung vor Updates: unraid_stack_sichern.")

    async def unraid_exec(self, container: str, befehle: list[str], benutzer: str = "", __event_emitter__=None) -> str:
        """
        Führt Befehle in einem laufenden Container auf Unraid aus (docker exec), mehrere in einer Verbindung, z. B. container="nc", befehle=["occ status", "ls -ln /config/www/nextcloud/config", "tail -n 100 /data/nextcloud.log"].
        Erlaubt: occ (Nextcloud; lesend immer, ändernd per Ventil; Benutzer-, Verschlüsselungs- und Löschbefehle gesperrt), ls, cat, head, tail, grep, find, stat, readlink, realpath, id, whoami, ps, df, du, env, printenv, date, wc, which, test, php -v/-m, nginx -t; ändernd: chown, chmod, cp (überschreibt nie), mkdir, touch unter freigegebenen Pfaden.
        Keine Shell, kein rm/mv, keine Dateiübertragung (ganze Ordner kopiert unraid_ordner_holen). Passwörter, Tokens und Schlüssel in der Ausgabe werden durch *** ersetzt; Dateien mit Zugangsdaten (z. B. config.php) dürfen daher gelesen werden.
        :param container: Containername, z. B. nc
        :param befehle: Liste der Befehle (als Liste, nicht als Text), höchstens 10
        :param benutzer: optional Benutzer im Container (-u), z. B. abc oder 99:100
        :return: je Befehl Exit-Code und bereinigte Ausgabe
        """
        if isinstance(befehle, str):
            befehle = [b for b in befehle.splitlines() if b.strip()]
        if not isinstance(befehle, list) or not befehle or len(befehle) > 10:
            return "Fehler: befehle muss eine Liste mit 1 bis 10 Befehlen sein."
        if not CONTAINER_RE.match(container or ""):
            return "Fehler: ungültiger Containername."
        erlaubt_c = [c.strip() for c in self.valves.exec_container.split(",") if c.strip()]
        if "*" not in erlaubt_c and container not in erlaubt_c:
            return f"Fehler: Container {container} nicht freigegeben (Ventil exec_container: {', '.join(erlaubt_c)})."
        if benutzer and not re.fullmatch(r"[A-Za-z0-9_-]{1,32}(:[A-Za-z0-9_-]{1,32})?", benutzer):
            return "Fehler: ungültiger Benutzer."
        plan = []
        for b in befehle:
            a, schreibend, f = self._exec_pruefen(str(b))
            if f:
                return f"Fehler bei „{b}“: {f.rstrip('.')}. Nichts ausgeführt."
            if schreibend and not self.valves.exec_schreiben:
                return f"Fehler bei „{b}“: ändernde Befehle sind abgeschaltet (Ventil exec_schreiben). Nichts ausgeführt."
            plan.append((str(b), a))
        try:
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        q = shlex.quote
        u = f"-u {q(benutzer)} " if benutzer else ""
        je = max(800, self.valves.max_zeichen // len(plan))
        teile = []
        async with conn:
            rc, _ = await self._sh(conn, f"docker inspect -f '{{{{.State.Running}}}}' {q(container)} 2>/dev/null | grep -qx true")
            if rc:
                return f"Fehler: Container {container} läuft nicht oder existiert nicht."
            for i, (b, a) in enumerate(plan, 1):
                if __event_emitter__:
                    await __event_emitter__({"type": "status", "data": {"description": f"Unraid exec {i}/{len(plan)}: {b}", "done": False}})
                if a[0] == "occ":
                    args = " ".join(q(x) for x in a[1:]) + " --no-interaction"
                    # LinuxServer-Image: dessen occ-Hilfsskript zerlegt Argumente mit Leerzeichen ($*),
                    # deshalb dort occ direkt mit php als Benutzer abc aufrufen.
                    befehl = (f"if docker exec {q(container)} test -f /app/www/public/occ 2>/dev/null; "
                              f"then docker exec {u or '-u abc '}{q(container)} php /app/www/public/occ {args}; "
                              f"elif docker exec {q(container)} sh -c 'command -v occ' >/dev/null 2>&1; "
                              f"then docker exec {u}{q(container)} occ {args}; "
                              f"else docker exec {u or '-u www-data '}{q(container)} php occ {args}; fi 2>&1")
                else:
                    befehl = f"docker exec {u}{q(container)} " + " ".join(q(x) for x in a) + " 2>&1"
                try:
                    rc, aus = await self._job(conn, befehl, f"exec {container} {u}{b}")
                except asyncio.TimeoutError:
                    teile.append(f"## {b}\nFehler: länger als {self.valves.timeout} s (Ventil timeout).")
                    continue
                aus = _schwaerzen(aus.strip())
                if len(aus) > je:
                    aus = aus[: je * 3 // 4] + f"\n[…{len(aus)} Zeichen, gekürzt…]\n" + aus[-(je // 4):]
                teile.append(f"## {b}\n" + (aus if rc is None else f"exit {rc}\n{aus or '(keine Ausgabe)'}"))
                if rc is None:
                    # Nachfolgende Befehle hängen oft vom laufenden ab: nicht ausführen
                    rest = [x for x, _ in plan[i:]]
                    if rest:
                        teile.append("Nicht ausgeführt, weil der Job oben noch läuft: " + ", ".join(rest))
                    break
        if __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": "Unraid exec: fertig", "done": True}})
        return "\n\n".join(teile)

    async def _zustand(self, conn) -> tuple[dict, dict]:
        rc, a = await self._sh(conn, f"cat {VAR_INI}")
        if rc:
            raise ValueError(f"{VAR_INI} nicht lesbar, Unraid-Dienst emhttpd läuft vermutlich nicht.")
        _, b = await self._sh(conn, f"cat {DISKS_INI} 2>/dev/null")
        return _ini(a)[""], _ini(b)

    async def _warte_array(self, conn, ziel: str) -> tuple[dict, dict]:
        """Bis zum Ventil warten auf fsState = ziel warten; bricht ab, wenn der Vorgang ohne Erfolg endet."""
        ende = time.monotonic() + max(1, min(int(self.valves.warten), int(self.valves.timeout) - 5))
        gesehen = False
        while True:
            var, disks = await self._zustand(conn)
            st = var.get("fsState", "")
            gesehen = gesehen or st in ("Starting", "Stopping")
            if st == ziel or (gesehen and st in ("Started", "Stopped")) or time.monotonic() > ende:
                return var, disks
            await asyncio.sleep(1)

    async def _docker_laeuft(self, conn) -> bool:
        rc, _ = await self._sh(conn, "timeout 15 docker info >/dev/null 2>&1")
        return rc == 0

    async def _protokoll(self, conn, zeilen: int, suche: str = "") -> str:
        filt = f" | grep -iF -- {shlex.quote(suche)}" if suche else ""
        _, aus = await self._sh(conn, f"cat {SYSLOG}.1 {SYSLOG} 2>/dev/null{filt} | tail -n {zeilen}")
        return aus.strip()

    def _darf(self, aktion: str) -> Optional[str]:
        erlaubt = {a.strip() for a in self.valves.dienst_aktionen.split(",") if a.strip()}
        if aktion in erlaubt and aktion in DIENST_AKTIONEN:
            return None
        return (f"Fehler: {aktion} ist nicht freigegeben (Ventil dienst_aktionen, erlaubt: {', '.join(sorted(erlaubt)) or 'nichts'}). "
                "Nicht auf anderem Weg versuchen; der Nutzer kann es freigeben oder selbst in der Unraid-Oberfläche tun.")

    async def unraid_server_status(self, __event_emitter__=None) -> str:
        """
        Zustand des Unraid-Servers: Array (gestartet, gestoppt), ob ein Start gefahrlos möglich ist, Paritätscheck,
        Platten und Pools mit Fehlern und Temperatur, automatischer Start, Docker-Dienst, Laufzeit. Zuerst aufrufen,
        wenn Docker oder /mnt/user nicht erreichbar ist.
        :return: Zustand als Text
        """
        try:
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        async with conn:
            try:
                var, disks = await self._zustand(conn)
            except ValueError as e:
                return f"Fehler: {e}"
            docker = await self._docker_laeuft(conn)
            _, cfg = await self._sh(conn, f"cat {DOCKER_CFG} 2>/dev/null")
            _, lauf = await self._sh(conn, "uptime -p 2>/dev/null || uptime")
        z = [f"Server {var.get('NAME', '?')}, Unraid {var.get('version', '?')}, {lauf.strip()}",
             f"Array: {var.get('fsState', '?')} (Konfiguration {var.get('mdState', '?')}); automatischer Start beim Hochfahren: "
             + ("an" if var.get("startArray") == "yes" else "aus")]
        if var.get("fsState") == "Stopped":
            bed = _startbedenken(var, disks)
            z.append("Start: " + ("NICHT gefahrlos, bitte in der Unraid-Oberfläche entscheiden: " + "; ".join(bed) if bed
                                  else "möglich mit unraid_array(\"start\")"))
            if var.get("sbClean", "yes") != "yes":
                z.append("Zuletzt nicht sauber heruntergefahren: Der Start löst einen Paritätscheck aus.")
        try:
            pos, ges, laeuft = (int(float(var.get(k) or 0)) for k in ("mdResyncPos", "mdResyncSize", "mdResync"))
        except ValueError:
            pos = ges = laeuft = 0
        if pos:
            z.append(f"Vorgang: {var.get('mdResyncAction') or '?'} bei {pos * 100 // ges if ges else '?'} %" + ("" if laeuft else " (pausiert)"))
        an = _ini(cfg)[""].get("DOCKER_ENABLED", "?")
        z.append(f"Docker: {'läuft' if docker else 'läuft nicht'}; in den Einstellungen {'aktiviert' if an == 'yes' else 'abgeschaltet' if an == 'no' else 'unbekannt'}")
        z.append("Platten:")
        for name, d in disks.items():
            if name and d.get("status") not in ("DISK_NP", "DISK_NP_DSBL"):
                t = d.get("temp", "*")
                z.append(f"- {name}: {d.get('status', '?')}, Fehler {d.get('numErrors', '?')}, "
                         + ("schläft" if t in ("*", "") else f"{t} °C") + (f", {d['fsStatus']}" if d.get("fsStatus") else ""))
        return self._kurz("\n".join(z))

    async def unraid_syslog(self, zeilen: int = 100, suche: str = "", __event_emitter__=None) -> str:
        """
        Liest das Systemprotokoll von Unraid, z. B. warum das Array gestoppt ist oder Docker nicht startet. Beginnt nach
        einem Neustart des Servers neu. Von Passwörtern und Tokens bereinigt.
        :param zeilen: so viele Zeilen vom Ende, höchstens 400
        :param suche: optional nur Zeilen mit diesem Text (Groß-/Kleinschreibung egal), z. B. emhttpd, docker, error
        :return: Protokollzeilen
        """
        try:
            n = max(1, min(int(zeilen), 400))
        except (TypeError, ValueError):
            return "Fehler: zeilen muss eine Zahl sein."
        if len(suche or "") > 100 or re.search(r"[\r\n\0]", suche or ""):
            return "Fehler: suche höchstens 100 Zeichen, ohne Zeilenumbruch."
        try:
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        async with conn:
            aus = await self._protokoll(conn, n, (suche or "").strip())
        return self._kurz(aus) if aus else "Keine passenden Zeilen."

    async def unraid_array(self, aktion: str, __event_emitter__=None) -> str:
        """
        Startet oder stoppt das Unraid-Array. Start nur, wenn keine Platte fehlt, ersetzt oder neu ist; Docker startet
        danach von selbst mit, wenn es aktiviert ist. Stoppen beendet alle Container und Freigaben: nur, wenn der
        Nutzer genau das verlangt hat. Beides vorher vom Nutzer bestätigen lassen, wenn er es nicht schon verlangt hat.
        :param aktion: start oder stop
        :return: Ergebnis mit neuem Zustand oder Fehler mit Grund
        """
        aktion = (aktion or "").strip().lower()
        if aktion not in ("start", "stop"):
            return "Fehler: aktion ist start oder stop."
        if f := self._darf(f"array_{aktion}"):
            return f
        ziel = "Started" if aktion == "start" else "Stopped"
        try:
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        if __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": f"Unraid: Array {aktion}", "done": False}})
        try:
            async with conn:
                var, disks = await self._zustand(conn)
                st = var.get("fsState", "")
                if st == ziel:
                    return f"Nichts zu tun: Array ist schon {'gestartet' if aktion == 'start' else 'gestoppt'}."
                if st not in ("Started", "Stopped"):
                    return f"Fehler: Array ist gerade im Zustand {st or 'unbekannt'}. Später mit unraid_server_status nachsehen."
                hinweis = ""
                if aktion == "start":
                    if bed := _startbedenken(var, disks):
                        return ("Fehler: Nicht gestartet, weil der Start Daten verändern könnte: " + "; ".join(bed)
                                + ". Das entscheidet der Nutzer in der Unraid-Oberfläche (Main).")
                    if var.get("sbClean", "yes") != "yes":
                        hinweis = " Zuletzt nicht sauber heruntergefahren, deshalb läuft jetzt ein Paritätscheck."
                else:
                    try:
                        vorgang = float(var.get("mdResyncPos") or 0) > 0
                    except ValueError:
                        vorgang = True
                    if vorgang:
                        return f"Fehler: Nicht gestoppt, es läuft „{var.get('mdResyncAction') or 'ein Vorgang'}“. Erst in der Unraid-Oberfläche beenden."
                # startState wie in der Weboberfläche: ohne den aktuellen mdState lehnt emhttpd mit „stale configuration“ ab
                cmd = f"startState={var.get('mdState', '')}&cmd" + ("Start=Start" if aktion == "start" else "Stop=Stop")
                rc, aus = await self._job(conn, f"{EMCMD} {shlex.quote(cmd)} 2>&1", f"array {aktion}")
                if rc:
                    return f"Fehler: Unraid hat den Befehl abgelehnt (exit {rc}).\n" + self._kurz(aus or "(keine Ausgabe)")
                var, disks = await self._warte_array(conn, ziel)
                st = var.get("fsState", "")
                if st != ziel:
                    if st in ("Starting", "Stopping"):
                        return f"Array {aktion} läuft noch ({st}). Nicht erneut auslösen; später mit unraid_server_status nachsehen."
                    return (f"Fehler: Array ist weiter im Zustand {st}. Mögliche Gründe: verschlüsselte Platten ohne Schlüssel, "
                            "belegte Laufwerke. Protokoll:\n" + self._kurz(await self._protokoll(conn, 30, "emhttpd")))
                if aktion == "stop":
                    return "Array gestoppt. Container und Freigaben sind aus."
                nicht = [f"{n}: {d['fsStatus']}" for n, d in disks.items() if n and d.get("fsStatus", "").startswith("Unmountable")]
                docker = False
                for _ in range(10):
                    if docker := await self._docker_laeuft(conn):
                        break
                    await asyncio.sleep(DOCKER_PAUSE)
                return ("Array gestartet." + hinweis + (" ACHTUNG, nicht einbindbar: " + "; ".join(nicht) + ". Nicht formatieren, Nutzer informieren." if nicht else "")
                        + (" Docker läuft." if docker else " Docker läuft noch nicht: gleich unraid_server_status prüfen."))
        except ValueError as e:
            return f"Fehler: {e}"
        except asyncio.TimeoutError:
            return f"Fehler: dauerte länger als {self.valves.timeout} s. Mit unraid_server_status nachsehen, nicht erneut auslösen."
        finally:
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": f"Unraid: Array {aktion}", "done": True}})

    async def unraid_image_loeschen(self, images: list[str], bestaetigt: bool = False, __event_emitter__=None) -> str:
        """
        Löscht einzelne unbenutzte Docker-Images. Zuerst ohne bestaetigt aufrufen: prüft nur und zeigt, was gelöscht würde.
        Mit bestaetigt=true erst, wenn der Nutzer genau diese Images freigegeben hat. Abgelehnt werden Images, die ein
        Container (auch ein gestoppter) oder ein Stack verwendet, und selbst gebaute, die sich nicht neu laden lassen.
        :param images: Image-IDs oder Namen mit Tag, z. B. ["2c9064266ced"], höchstens 10
        :param bestaetigt: true = wirklich löschen
        :return: je Image Ergebnis oder Grund der Ablehnung, danach der Speicherstand
        """
        if not self.valves.images_loeschen:
            return "Fehler: Löschen ist abgeschaltet (Ventil images_loeschen). Nicht auf anderem Weg versuchen."
        if isinstance(images, str):
            images = [images]
        if not isinstance(images, list) or not images or len(images) > 10:
            return "Fehler: images muss eine Liste mit 1 bis 10 Images sein."
        images = [str(i).strip() for i in images]
        if falsch := [i for i in images if not IMAGE_RE.match(i)]:
            return f"Fehler: ungültige Angabe: {', '.join(falsch)[:200]}. Nichts gelöscht."
        try:
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        q, teile, frei = shlex.quote, [], []
        try:
            async with conn:
                if not await self._docker_laeuft(conn):
                    return "Fehler: Docker läuft nicht. Mit unraid_server_status nachsehen."
                rc, aus = await self._sh(conn, "ids=$(docker ps -aq) || exit 1; [ -z \"$ids\" ] || docker inspect --format "
                                               "'{{.Image}}|{{.Name}}|{{.State.Status}}' $ids")
                if rc:
                    return "Fehler: Container nicht prüfbar, nichts gelöscht.\n" + self._kurz(aus)
                container = [z.split("|") for z in aus.splitlines() if z.count("|") == 2]
                # Welche Images nennen die Stacks (auch gestoppte ohne Container)?
                _, aus = await self._sh(conn, (
                    f"for o in {q(self.valves.stacks_ordner.rstrip('/'))}/*/; do [ -f \"$o/docker-compose.yml\" ] || continue; n=$(basename \"$o\"); "
                    "l=$(cd \"$o\" && docker compose -f docker-compose.yml " + MIT_OVERRIDE + " $( [ -f .env ] && echo --env-file .env ) config --images 2>/dev/null) "
                    "|| { echo \"$n||\"; continue; }; "
                    "for r in $l; do echo \"$n|$r|$(docker image inspect --format '{{.Id}}' \"$r\" 2>/dev/null)\"; done; done"))
                stacks = [z.split("|") for z in aus.splitlines() if z.count("|") == 2]
                unklar = sorted({n for n, r, _ in stacks if not r})
                for i in images:
                    rc, aus = await self._sh(conn, "docker image inspect --format '{{.Id}}|{{json .RepoTags}}|{{json .RepoDigests}}|{{.Size}}|{{.Created}}' " + q(i))
                    felder = aus.strip().split("|")
                    if rc or len(felder) != 5:
                        teile.append(f"- {i}: nicht vorhanden oder nicht eindeutig")
                        continue
                    iid, tags, digests, groesse, erstellt = felder
                    tags = [t for t in re.findall(r'"([^"]+)"', tags)]
                    name = ", ".join(tags) or ", ".join(d.split("@")[0] for d in re.findall(r'"([^"]+)"', digests)) or "ohne Namen"
                    was = f"{i} ({name}, {int(groesse) / 1e9:.2f} GB, vom {erstellt[:10]})"
                    if benutzt := [f"{n.lstrip('/')} ({st})" for im, n, st in container if im == iid]:
                        teile.append(f"- {was}: BLEIBT, benutzt von Container {', '.join(benutzt)}")
                    elif benutzt := sorted({n for n, _, im in stacks if im == iid}):
                        teile.append(f"- {was}: BLEIBT, benutzt von Stack {', '.join(benutzt)}")
                    elif "@" not in digests:
                        teile.append(f"- {was}: BLEIBT, selbst gebaut und nicht neu ladbar; das löscht nur der Nutzer")
                    elif len(tags) > 1:
                        teile.append(f"- {was}: BLEIBT, hat mehrere Namen; das löscht nur der Nutzer")
                    elif iid not in [x for x, _ in frei]:
                        frei.append((iid, was))
                if unklar:
                    teile.append(f"- Hinweis: Stack nicht auswertbar, dort selbst nachsehen: {', '.join(unklar)}")
                if not bestaetigt:
                    return self._kurz("Nur geprüft, nichts gelöscht.\n" + "\n".join([f"- {w}: unbenutzt, kann gelöscht werden" for _, w in frei] + teile)
                                      + ("\nNach Freigabe des Nutzers erneut mit bestaetigt=true aufrufen." if frei else ""))
                df = "docker system df --format '{{.Type}}: {{.Size}}, davon frei machbar {{.Reclaimable}}' | grep -i ^images"
                _, vorher = await self._sh(conn, df)
                for iid, was in frei:
                    # ohne -f: Docker lehnt selbst ab, wenn inzwischen doch etwas daran hängt
                    rc, aus = await self._job(conn, f"docker image rm {q(iid)} 2>&1", f"image rm {iid[:19]}")
                    teile.append(f"- {was}: " + ("GELÖSCHT" if rc == 0 else aus if rc is None else f"Fehler, nicht gelöscht: {aus.strip()[-300:]}"))
                _, nachher = await self._sh(conn, df)
        except asyncio.TimeoutError:
            return f"Fehler: dauerte länger als {self.valves.timeout} s. Mit unraid_docker(\"images\") nachsehen."
        return self._kurz("\n".join(teile) + f"\nVorher {vorher.strip()}\nNachher {nachher.strip()}")

    async def unraid_docker_dienst(self, aktion: str, __event_emitter__=None) -> str:
        """
        Startet, stoppt oder startet den Docker-Dienst von Unraid neu (nicht einzelne Container: dafür
        unraid_stack_aktion). restart und stop unterbrechen ALLE Container: nur nach Bestätigung des Nutzers.
        :param aktion: start, restart oder stop
        :return: Ergebnis oder Fehler mit Grund
        """
        aktion = (aktion or "").strip().lower()
        if aktion not in ("start", "restart", "stop"):
            return "Fehler: aktion ist start, restart oder stop."
        if f := self._darf(f"docker_{aktion}"):
            return f
        try:
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        try:
            async with conn:
                var, _ = await self._zustand(conn)
                laeuft = await self._docker_laeuft(conn)
                if aktion != "stop":
                    if var.get("fsState") != "Started":
                        return f"Fehler: Docker braucht das Array, das ist im Zustand {var.get('fsState') or 'unbekannt'}. Zuerst unraid_array(\"start\")."
                    _, cfg = await self._sh(conn, f"cat {DOCKER_CFG} 2>/dev/null")
                    if _ini(cfg)[""].get("DOCKER_ENABLED") == "no":
                        return "Fehler: Docker ist in Unraid abgeschaltet (Einstellungen → Docker). Das ändert der Nutzer dort."
                if (aktion == "start") == laeuft and aktion != "restart":
                    return f"Nichts zu tun: Docker {'läuft schon' if laeuft else 'ist schon gestoppt'}."
                rc, aus = await self._job(conn, f"{RC_DOCKER} {aktion} 2>&1", f"docker-dienst {aktion}")
                if rc is None:
                    return self._kurz(aus)
                laeuft = await self._docker_laeuft(conn)
        except ValueError as e:
            return f"Fehler: {e}"
        except asyncio.TimeoutError:
            return f"Fehler: dauerte länger als {self.valves.timeout} s. Mit unraid_server_status nachsehen."
        if laeuft != (aktion != "stop"):
            return (f"Fehler: Docker {'läuft noch' if laeuft else 'läuft nicht'} (exit {rc}).\n" + self._kurz(aus or "(keine Ausgabe)")
                    + "\nMeldet Unraid „No image mounted“, hilft Docker in den Einstellungen aus- und wieder einschalten (Nutzer).")
        return {"start": "Docker läuft. Container mit Autostart kommen in den nächsten Minuten hoch.",
                "restart": "Docker neu gestartet. Container mit Autostart kommen in den nächsten Minuten hoch.",
                "stop": "Docker gestoppt, alle Container sind aus."}[aktion]

    async def unraid_job_status(self, job: str = "", __event_emitter__=None) -> str:
        """
        Stand von Hintergrund-Jobs auf Unraid. Mit Job-ID (aus einer früheren Antwort): läuft noch oder fertig mit
        Exit-Code, dazu die Ausgabe (bereinigt). Ohne Job-ID: Liste der laufenden und kürzlich beendeten Jobs.
        :param job: Job-ID, z. B. 1795452000-1a2b3c4d; leer = alle auflisten
        :return: Stand und Ausgabe
        """
        q, d = shlex.quote, JOB_ORDNER
        if job and not JOB_RE.match(job.strip()):
            return "Fehler: ungültige Job-ID (Form 1795452000-1a2b3c4d)."
        try:
            conn = await self._verbinden()
        except Exception as e:
            return f"Fehler: {e}"
        async with conn:
            if not job:
                _, aus = await self._sh(conn, (
                    f"now=$(date +%s); for t in {d}/*.titel; do [ -f \"$t\" ] || continue; j=${{t%.titel}}; "
                    f"s=$(cat \"$j.start\" 2>/dev/null || echo $now); "
                    f"if [ -f \"$j.rc\" ]; then st=\"fertig, exit $(cat \"$j.rc\")\"; else st=\"läuft seit $((now-s)) s\"; fi; "
                    f"echo \"${{j##*/}} | $st | $(cat \"$t\")\"; done"))
                return self._kurz(aus) if aus.strip() else "Keine Jobs."
            f = f"{d}/{job.strip()}"
            _, aus = await self._sh(conn, (
                f"[ -f {f}.titel ] || {{ echo UNBEKANNT; exit 0; }}; now=$(date +%s); s=$(cat {f}.start 2>/dev/null || echo $now); "
                f"echo \"TITEL=$(cat {f}.titel)\"; "
                f"if [ -f {f}.rc ]; then echo \"RC=$(cat {f}.rc)\"; tail -n 300 {f}.log; rm -f {f}.*; "
                f"else echo \"LAEUFT=$((now-s))\"; tail -n 40 {f}.log; fi"))
        if aus.startswith("UNBEKANNT"):
            return f"Job {job} gibt es nicht (abgeschlossene Jobs werden nach der Abfrage entfernt, nach 2 Tagen alle)."
        zeilen = aus.split("\n", 2)
        titel = zeilen[0].removeprefix("TITEL=")
        stand = zeilen[1] if len(zeilen) > 1 else ""
        rest = zeilen[2] if len(zeilen) > 2 else ""
        if stand.startswith("RC="):
            return f"Job {job} ({titel}): fertig, exit {stand[3:]}\n" + self._kurz(rest or "(keine Ausgabe)")
        return (f"Job {job} ({titel}): läuft seit {stand.removeprefix('LAEUFT=')} s. Nicht erneut starten; "
                f"später wieder abfragen.\nLetzte Ausgabe:\n" + self._kurz(rest or "(noch keine)"))
