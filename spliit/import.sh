#!/bin/sh
# Einmaliger Umzug: SQL-Dump aus /backup in eine noch leere App übernehmen (Option import_datei).
# Eingespielt wird in eine eigene Datenbank, erst nach allen Prüfungen wird getauscht. Schlägt etwas fehl,
# läuft die App mit ihren bisherigen Daten weiter; die bisherige Datenbank bleibt als spliit_vor_import_… erhalten.
set -u
NAME=$1
DATA=${SPLIIT_DATA:-/data}
BACKUP=${SPLIIT_BACKUP:-/backup}
QUELLE=$BACKUP/$NAME
MARKE=$DATA/import_fertig
KOPIE=$DATA/import.sql
log() { echo "[spliit] Import: $*"; }
sql() { psql -U spliit -h 127.0.0.1 -XAtq -v ON_ERROR_STOP=1 "$@"; }
weg() { rm -f "$KOPIE"; sql -d postgres -c 'DROP DATABASE IF EXISTS spliit_import' >/dev/null 2>&1; }
abbruch() { weg; log "FEHLER: $*. Nichts übernommen, die App läuft mit den bisherigen Daten."; exit 1; }
anzahl() { sql -d "$1" -c "SELECT count(*) FROM \"$2\"" 2>/dev/null || echo 0; }

case $NAME in
  */*|.*|*[!A-Za-z0-9._-]*) abbruch "import_datei darf nur ein Dateiname sein" ;;
  *.sql) ;;
  *) abbruch "import_datei muss auf .sql enden" ;;
esac
if [ -f "$MARKE" ] && [ "$(head -n 1 "$MARKE")" = "$NAME" ]; then
  log "$NAME wurde schon übernommen ($(sed -n 2p "$MARKE")). Option import_datei kann geleert werden."
  exit 0
fi
[ -f "$QUELLE" ] || abbruch "$NAME liegt nicht im Backup-Ordner"
n=$(anzahl spliit Group)
[ "$n" = 0 ] || abbruch "diese App enthält schon $n Gruppen"

# Erst kopieren: Die tägliche Sicherung dieser App kann denselben Dateinamen verwenden.
cp "$QUELLE" "$KOPIE" || abbruch "$NAME nicht lesbar"
tail -n 20 "$KOPIE" | grep -q 'PostgreSQL database dump complete' || abbruch "$NAME ist unvollständig"
log "$NAME vom $(date -r "$QUELLE" '+%F %T') wird geprüft"
sql -d postgres -c 'DROP DATABASE IF EXISTS spliit_import' && sql -d postgres -c 'CREATE DATABASE spliit_import' || abbruch "Datenbank nicht anlegbar"
sql -d spliit_import --single-transaction -f "$KOPIE" >/dev/null || abbruch "Dump nicht einspielbar"
g=$(anzahl spliit_import Group)
[ "$g" != 0 ] || abbruch "$NAME enthält keine Gruppen, vermutlich stammt die Datei nicht aus der alten App"
url=postgresql://spliit@127.0.0.1:5432/spliit_import
POSTGRES_PRISMA_URL=$url POSTGRES_URL_NON_POOLING=$url npx prisma migrate deploy || abbruch "Schema passt nicht zu dieser Spliit-Version"
[ "$(anzahl spliit_import Group)" = "$g" ] || abbruch "Gruppenzahl nach der Migration verändert"
stand="$g Gruppen, $(anzahl spliit_import Participant) Teilnehmer, $(anzahl spliit_import Expense) Ausgaben"

alt=spliit_vor_import_$(date +%Y%m%d_%H%M%S)
sql -d postgres --single-transaction -c "ALTER DATABASE spliit RENAME TO $alt" -c 'ALTER DATABASE spliit_import RENAME TO spliit' || abbruch "Datenbanken nicht tauschbar"
printf '%s\n%s\n' "$NAME" "$(date '+%F %T'), $stand" > "$MARKE"
rm -f "$KOPIE" "$DATA/spliit_last_activity"   # sonst meldet ha_events alle alten Aktivitäten als neu
log "fertig: $stand. Bisherige Datenbank: $alt"
