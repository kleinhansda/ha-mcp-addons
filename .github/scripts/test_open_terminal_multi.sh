#!/usr/bin/env bash
# Test des Mehrbenutzer-Modus der App Open Terminal:
#   Administrator (aus admin_users) liest /share und schreibt in beschreibbare Ordner,
#   Familienkonto sieht von /share nur den Familienordner, hat ein eigenes Home, kein sudo,
#   kommt nicht ins Home des anderen; nach einem Neustart behalten die Konten ihre UID.
#   WebDAV-Zugang (rclone) nur für den Administrator, weder für die Familie noch über die
#   Datei-API (liest als "user") lesbar, ebenso options.json.
#   Arbeitsbereiche: je Konto privat unter familie/<konto>, gemeinsam/ für alle, alter
#   Familienordner wird umgestellt; Datei-API für Familienkonten auf Home und Arbeitsbereich
#   beschränkt (auch über Links); Speichergrenze quota_gb sperrt neue Dateien und gibt sie frei.
#   bash .github/scripts/test_open_terminal_multi.sh <open-terminal-image>
set -euo pipefail
IMG=${1:?Image fehlt}
W=$(mktemp -d)
KEY=testschluessel-1234
ADMIN=0928ab8c-3c96-4e3c-a2ef-ba1859ed330e
FAM=f00dbabe-1111-2222-3333-444455556666
FAM2=a11ce000-1111-2222-3333-444455556666
WDPW=sehr-geheimes-webdav-pw
SAKEY=GEHEIMER-SA-SCHLUESSEL-42
MBPW=mbox-webdav-pw-77
WD2PW=zweite-wolke-pw-55
cleanup() { docker rm -f ot-multi >/dev/null 2>&1 || true; sudo rm -rf "$W" 2>/dev/null || true; }
trap cleanup EXIT
mkdir -p "$W/data" "$W/share/geheim" "$W/share/hannesbraeu"
echo vertraulich > "$W/share/geheim/notiz.txt"
mkdir -p "$W/share/familie" && echo alt > "$W/share/familie/alt.txt"   # alter Familienordner
mkdir -p "$W/share/dokumente/absender"                                  # Absender des Administrators
printf 'absender:\n  name: Admin Absender\n  ort: 12345 Adminort\n' > "$W/share/dokumente/absender/ich.yaml"
cat > "$W/data/options.json" <<JSON
{"api_key":"$KEY","work_dir":"/share","writable_dirs":["hannesbraeu"],"python_bundles":[],"python_packages":[],
 "update_packages":false,"r_packages":[],"multi_user":true,"admin_users":["$ADMIN"],"family_dir":"familie","quota_gb":1,
 "webdav":{"name":"wolke","url":"https://dav.example.invalid/remote.php/dav/files/david/","user":"david",
           "password":"$WDPW","vendor":"nextcloud"},
 "webdav2":{"name":"neuwolke","url":"https://neu.example.invalid/remote.php/dav/files/david/","user":"david",
           "password":"$WD2PW","vendor":"nextcloud"},
 "mailbox_drive":{"name":"mbox","user":"anna@example.invalid","password":"$MBPW"},
 "gdrive":{"name":"hbdrive","shared_drive_id":"0AbCdEfGhIjKlUk9PVA",
           "service_account":"{\"type\":\"service_account\",\"client_email\":\"terminal@p.iam.gserviceaccount.com\",\"private_key\":\"$SAKEY\"}"}}
JSON

start() {
  docker rm -f ot-multi >/dev/null 2>&1 || true
  docker run -d --name ot-multi -p 18001:8000 -v "$W/data:/data" -v "$W/share:/share" "$IMG" >/dev/null
  for i in $(seq 1 40); do
    curl -fsS http://127.0.0.1:18001/health >/dev/null 2>&1 && { echo "gesund nach $((i * 3)) s"; return 0; }
    sleep 3
  done
  docker logs ot-multi 2>&1 | tail -n 60; echo "FEHLER: nicht gesund"; exit 1
}

als() { # $1 Nutzer-ID, $2 Befehl → Ausgabe; Rückgabe = Exit-Code des Befehls
  local r
  r=$(curl -fsS -X POST "http://127.0.0.1:18001/execute?wait=30" -H "Authorization: Bearer $KEY" \
      -H "X-User-Id: $1" -H 'Content-Type: application/json' -d "$(jq -n --arg c "$2" '{command:$c}')")
  jq -r '[.output[]?.data] | join("")' <<<"$r" | tr -d '\r'
  return "$(jq -r '.exit_code // 99' <<<"$r")"
}
datei() { # $1 Nutzer-ID, $2 Pfad → HTTP-Status der Datei-API (Open Terminal liest als "user")
  curl -s -o /dev/null -w '%{http_code}' -G "http://127.0.0.1:18001/files/read" --data-urlencode "path=$2" \
    -H "Authorization: Bearer $KEY" -H "X-User-Id: $1"
}
ok() { echo "ok    $1"; }
fail() { echo "FEHLER: $1"; docker logs ot-multi 2>&1 | tail -n 40; exit 1; }

start
docker logs ot-multi 2>&1 | grep "Mehrbenutzer: an" >/dev/null || fail "Mehrbenutzer nicht eingeschaltet"
n=$(curl -fsS -G http://127.0.0.1:18001/agents --data-urlencode cwd=/data/home -H "Authorization: Bearer $KEY" \
  -H "X-User-Id: $ADMIN" | jq '.agents | length') || fail "Liste der Coding-Agenten nicht abrufbar"
[ "$n" = 0 ] || fail "Coding-Agenten trotz leerer Option angeboten ($n)"
ok "Coding-Agenten aus (Option leer)"

out=$(als "$ADMIN" 'whoami; cat /share/geheim/notiz.txt; echo x > /share/hannesbraeu/admin.txt && echo geschrieben; pwd') \
  || fail "Administrator: Befehl fehlgeschlagen: $out"
grep -q '^u0928ab8c$' <<<"$out" && grep -q vertraulich <<<"$out" && grep -q geschrieben <<<"$out" \
  && grep -q '^/data/home$' <<<"$out" && ok "Administrator: eigenes Konto, liest /share, schreibt in hannesbraeu, Home /data/home" \
  || fail "Administrator: $out"

out=$(als "$FAM" 'whoami; pwd') || fail "Familie: $out"
FAMK=$(head -n1 <<<"$out"); FAMH=$(sed -n 2p <<<"$out")
[ "$FAMK" = f00dbabe ] && [ "$FAMH" = /home/f00dbabe ] && ok "Familie: eigenes Konto und Home" || fail "Familie: $out"
sleep 5   # Wächter richtet das neue Konto ein

als "$FAM" 'cat /share/geheim/notiz.txt' >/dev/null 2>&1 && fail "Familie liest /share/geheim"
als "$FAM" 'ls /share' >/dev/null 2>&1 && fail "Familie listet /share"
ok "Familie: /share gesperrt"
out=$(als "$FAM" 'echo hallo > ~/gemeinsam/von-fam.txt && cat /share/familie/gemeinsam/von-fam.txt && cat ~/familie/alt.txt') \
  || fail "gemeinsam: $out"
grep -q hallo <<<"$out" && grep -q alt <<<"$out" \
  && ok "Familie: gemeinsam/ les- und schreibbar (~/gemeinsam, ~/familie), alter Inhalt dorthin verschoben" || fail "gemeinsam: $out"
out=$(als "$FAM" 'echo meins > ~/dokumente/brief.txt && cat /share/familie/f00dbabe/dokumente/brief.txt && ls ~/inbox ~/work >/dev/null && echo da') \
  || fail "Arbeitsbereich: $out"
grep -q meins <<<"$out" && grep -q da <<<"$out" && ok "Familie: eigener Arbeitsbereich mit dokumente, inbox, work" || fail "Arbeitsbereich: $out"

# dokument: Absender je Person, nie der des Administrators
BRIEF='printf -- "---\nart: brief\nempfaenger: [Firma, 12345 Ort]\nbetreff: Test\n---\n\nText.\n" > ~/brief.md'
out=$(als "$FAM" "$BRIEF && dokument ~/brief.md" 2>&1) && fail "dokument: Familie ohne ich.yaml setzt trotzdem: $out"
grep -q "ich.yaml" <<<"$out" && ok "dokument: Familie ohne eigenen Absender bekommt Hinweis auf ich.yaml" || fail "dokument ohne Absender: $out"
out=$(als "$FAM" 'mkdir -p ~/dokumente/absender && cp -n /usr/local/share/dokumente/absender/beispiel.yaml ~/dokumente/absender/ich.yaml && dokument ~/brief.md --ueberschreiben && pdftotext ~/brief.pdf -') \
  || fail "dokument Familie: $out"
grep -q "Max Mustermann" <<<"$out" && ! grep -q "Admin Absender" <<<"$out" \
  && ok "dokument: Familie setzt Brief mit eigenem ich.yaml" || fail "dokument Familie: $out"
als "$FAM" 'dokument ~/brief.md -s hannesbraeu' >/dev/null 2>&1 && fail "dokument: Familie darf Stil hannesbraeu ohne eigenen Absender"
out=$(als "$ADMIN" "$BRIEF && dokument ~/brief.md --ueberschreiben && pdftotext ~/brief.pdf -") || fail "dokument Administrator: $out"
grep -q "Admin Absender" <<<"$out" && ok "dokument: Administrator nimmt /share/dokumente/absender/ich.yaml" || fail "dokument Administrator: $out"
als "$FAM" 'ls /share/familie' >/dev/null 2>&1 && fail "Familie listet den Familienordner"
ok "Familie: Familienordner selbst nicht lesbar"
als "$ADMIN" 'cat /share/familie/gemeinsam/von-fam.txt /share/familie/f00dbabe/dokumente/brief.txt' | grep -c . | grep -q 2 \
  && ok "Administrator liest gemeinsam/ und Arbeitsbereiche" || fail "Administrator liest Familienordner nicht"
als "$FAM2" 'whoami' >/dev/null || fail "zweites Familienkonto"
sleep 5
als "$FAM2" 'cat /share/familie/f00dbabe/dokumente/brief.txt' >/dev/null 2>&1 && fail "Familie 2 liest Arbeitsbereich von Familie 1"
als "$FAM2" 'cat ~/gemeinsam/von-fam.txt' | grep -q hallo || fail "Familie 2 liest gemeinsam/ nicht"
ok "Arbeitsbereiche gegenseitig geschützt, gemeinsam/ geteilt"

# Datei-API (Open Terminal liest als "user"): für Familienkonten nur eigener Bereich
[ "$(datei "$FAM" /share/familie/f00dbabe/dokumente/brief.txt)" = 200 ] || fail "Datei-API: eigenes Dokument nicht lesbar"
[ "$(datei "$FAM" /home/f00dbabe/dokumente/brief.txt)" = 200 ] || fail "Datei-API: ~/dokumente nicht lesbar"
[ "$(datei "$FAM" /share/familie/gemeinsam/von-fam.txt)" = 200 ] || fail "Datei-API: gemeinsam/ nicht lesbar"
for p in /share/geheim/notiz.txt /share/familie/f00dbabe/dokumente/brief.txt; do
  [ "$(datei "$FAM2" "$p")" = 200 ] && fail "Datei-API liefert $p an Familie 2"
done
[ "$(datei "$FAM" /share/geheim/notiz.txt)" = 200 ] && fail "Datei-API liefert /share/geheim an Familie"
als "$FAM" 'ln -sfn /share/geheim ~/abkuerzung' >/dev/null
[ "$(datei "$FAM" /home/f00dbabe/abkuerzung/notiz.txt)" = 200 ] && fail "Datei-API folgt Link aus dem Home hinaus"
[ "$(datei "$ADMIN" /share/geheim/notiz.txt)" = 200 ] || fail "Datei-API: Administrator liest /share nicht"
ok "Datei-API: Familie nur Home, Arbeitsbereich, gemeinsam/ (auch nicht über Links); Administrator wie bisher"
als "$FAM" 'sudo -n true' >/dev/null 2>&1 && fail "Familie hat sudo"
ok "Familie: kein sudo"
als "$FAM" 'ls /data/home/ 2>&1; cat /data/options.json' >/dev/null 2>&1 && fail "Familie liest Home des Administrators oder options.json"
ok "Familie: kein Zugriff auf /data/home und options.json"
als "$FAM" 'echo geheim > ~/privat.txt' >/dev/null || fail "Familie schreibt nicht ins eigene Home"
als "$ADMIN" 'cat /home/f00dbabe/privat.txt' >/dev/null 2>&1 && fail "Administrator-Konto liest Home der Familie (über Shell)"
ok "Homes gegenseitig geschützt (Shell)"

# WebDAV
docker logs ot-multi 2>&1 | grep "WebDAV: Ziel wolke: (https://dav.example.invalid)" >/dev/null || fail "WebDAV nicht eingerichtet"
docker logs ot-multi 2>&1 | grep "$WDPW" >/dev/null && fail "WebDAV-Passwort im Protokoll"
out=$(als "$ADMIN" 'rclone listremotes; rclone config show wolke; rclone reveal -- "$(rclone config dump | jq -r .wolke.pass)"') \
  || fail "Administrator: rclone: $out"
grep -q '^wolke:$' <<<"$out" && grep -q 'vendor = nextcloud' <<<"$out" && grep -q "^$WDPW$" <<<"$out" \
  && ok "WebDAV: Administrator hat das Ziel wolke: mit Passwort" || fail "WebDAV Administrator: $out"
out=$(als "$FAM" 'rclone listremotes; cat /data/webdav/rclone.conf' 2>&1) && fail "Familie liest WebDAV-Zugang: $out"
grep -q wolke <<<"$out" && fail "Familie sieht das WebDAV-Ziel: $out"
ok "WebDAV: Familie sieht das Ziel nicht"
docker logs ot-multi 2>&1 | grep "WebDAV: Ziel mbox: (https://dav.mailbox.org)" >/dev/null || fail "mailbox.org Drive nicht eingerichtet"
docker logs ot-multi 2>&1 | grep "$MBPW" >/dev/null && fail "mailbox.org-Passwort im Protokoll"
out=$(als "$ADMIN" 'rclone config show mbox; rclone reveal -- "$(rclone config dump | jq -r .mbox.pass)"') || fail "mbox: $out"
grep -q 'url = https://dav.mailbox.org/servlet/webdav.infostore/' <<<"$out" && grep -q 'user = anna@example.invalid' <<<"$out" && grep -q "^$MBPW$" <<<"$out" \
  && ok "mailbox.org Drive: zweites WebDAV-Ziel mbox: neben wolke:" || fail "mailbox.org Drive: $out"
docker logs ot-multi 2>&1 | grep "WebDAV: Ziel neuwolke: (https://neu.example.invalid)" >/dev/null || fail "Zweites WebDAV nicht eingerichtet"
docker logs ot-multi 2>&1 | grep "$WD2PW" >/dev/null && fail "Passwort des zweiten WebDAV im Protokoll"
out=$(als "$ADMIN" 'rclone config show neuwolke; rclone reveal -- "$(rclone config dump | jq -r .neuwolke.pass)"') || fail "neuwolke: $out"
grep -q 'url = https://neu.example.invalid/remote.php/dav/files/david/' <<<"$out" && grep -q 'vendor = nextcloud' <<<"$out" && grep -q "^$WD2PW$" <<<"$out" \
  && ok "Zweites WebDAV: Ziel neuwolke: neben wolke:" || fail "Zweites WebDAV: $out"
out=$(als "$FAM" 'rclone listremotes' 2>&1) || true
grep -q neuwolke <<<"$out" && fail "Familie sieht das zweite WebDAV-Ziel: $out"

# Google Drive (geteilte Ablage über Service-Account)
docker logs ot-multi 2>&1 | grep "Google Drive: Ziel hbdrive: (geteilte Ablage 0AbCdE…, Service-Account terminal@p.iam.gserviceaccount.com)" >/dev/null \
  || fail "Google Drive nicht eingerichtet: $(docker logs ot-multi 2>&1 | grep -i drive)"
docker logs ot-multi 2>&1 | grep "$SAKEY" >/dev/null && fail "Service-Account-Schlüssel im Protokoll"
out=$(als "$ADMIN" 'rclone listremotes; rclone config show hbdrive') || fail "Administrator: rclone Drive: $out"
grep -q '^hbdrive:$' <<<"$out" && grep -q '^wolke:$' <<<"$out" && grep -q 'type = drive' <<<"$out" \
  && grep -q 'team_drive = 0AbCdEfGhIjKlUk9PVA' <<<"$out" && grep -q "$SAKEY" <<<"$out" \
  && ok "Google Drive: Administrator hat das Ziel hbdrive: neben wolke:" || fail "Google Drive Administrator: $out"
out=$(als "$FAM" 'rclone listremotes; grep -r team_drive /data/webdav' 2>&1) || true
grep -q -e hbdrive -e "$SAKEY" <<<"$out" && fail "Familie sieht das Drive-Ziel: $out"
ok "Google Drive: Familie sieht das Ziel nicht"
for p in /data/webdav/rclone.conf /data/home/.config/rclone/rclone.conf /data/options.json; do
  for u in "$FAM" "$ADMIN"; do
    c=$(datei "$u" "$p"); [ "$c" = 200 ] && fail "Datei-API liefert $p an $u"
  done
done
ok "Datei-API: WebDAV-Zugang und options.json für niemanden lesbar (Status $c)"

# Speichergrenze (quota_gb 1): Familie belegt 1,1 GB, Wächter sperrt, Löschen über die Datei-API gibt frei
schreiben() { curl -s -o /dev/null -w '%{http_code}' -X POST http://127.0.0.1:18001/files/write -H "Authorization: Bearer $KEY" \
  -H "X-User-Id: $1" -H 'Content-Type: application/json' -d "$(jq -n --arg p "$2" '{path:$p,content:"x"}')"; }
als "$FAM" 'fallocate -l 1100M ~/work/gross.bin || dd if=/dev/zero of=~/work/gross.bin bs=1M count=1100 status=none' >/dev/null \
  || fail "Speicher: Testdatei nicht angelegt"
for i in $(seq 1 30); do docker exec ot-multi test -e /share/familie/f00dbabe/.speicher-voll && break; sleep 3; done
docker exec ot-multi test -e /share/familie/f00dbabe/.speicher-voll || fail "Speicher: Grenze nicht erkannt"
[ "$(schreiben "$FAM" /home/f00dbabe/dokumente/neu.txt)" = 200 ] && fail "Speicher voll: Datei-API schreibt trotzdem"
als "$FAM" 'echo x > ~/dokumente/neu2.txt' >/dev/null 2>&1 && fail "Speicher voll: Shell schreibt in den Arbeitsbereich"
[ "$(schreiben "$FAM2" /home/a11ce000/dokumente/neu.txt)" = 200 ] || fail "Speicher: anderes Konto mitgesperrt"
ok "Speicher voll: Datei-API und Shell nehmen nichts Neues an, andere Konten unberührt"
c=$(curl -s -o /dev/null -w '%{http_code}' -X DELETE -G http://127.0.0.1:18001/files/delete --data-urlencode "path=/home/f00dbabe/work/gross.bin" \
  -H "Authorization: Bearer $KEY" -H "X-User-Id: $FAM")
[ "$c" = 200 ] || fail "Speicher voll: Löschen über die Datei-API: $c"
for i in $(seq 1 30); do docker exec ot-multi test -e /share/familie/f00dbabe/.speicher-voll || break; sleep 3; done
docker exec ot-multi test -e /share/familie/f00dbabe/.speicher-voll && fail "Speicher: Sperre nach dem Löschen nicht aufgehoben"
[ "$(schreiben "$FAM" /home/f00dbabe/dokumente/neu.txt)" = 200 ] || fail "Speicher: nach dem Löschen nicht wieder beschreibbar"
ok "Speicher: nach dem Löschen wieder frei"

uid1=$(docker exec ot-multi id -u f00dbabe)
start
sleep 2
out=$(als "$FAM" 'id -u; cat ~/privat.txt') || fail "nach Neustart: $out"
[ "$(head -n1 <<<"$out")" = "$uid1" ] && grep -q geheim <<<"$out" \
  && ok "Neustart: gleiche UID ($uid1), Home erhalten" || fail "Neustart: $out (vorher UID $uid1)"
als "$FAM" 'cat /share/geheim/notiz.txt' >/dev/null 2>&1 && fail "nach Neustart: Familie liest /share/geheim"
ok "Neustart: /share bleibt gesperrt"
als "$FAM" 'cat ~/dokumente/brief.txt' | grep -q meins && [ "$(datei "$FAM" /share/geheim/notiz.txt)" != 200 ] \
  && [ "$(datei "$FAM2" /share/familie/f00dbabe/dokumente/brief.txt)" != 200 ] \
  && ok "Neustart: Arbeitsbereiche und Schutz der Datei-API bleiben" || fail "Neustart: Arbeitsbereich oder Datei-API"
if docker logs ot-multi 2>&1 | grep -q "Familienordner auf Arbeitsbereiche umgestellt"; then fail "Neustart: Familienordner erneut umgestellt"; fi
als "$ADMIN" 'rclone listremotes' | grep -q '^wolke:$' && ok "Neustart: WebDAV-Ziel bleibt" || fail "Neustart: WebDAV fehlt"

# WebDAV ohne Mehrbenutzer: wird nicht eingerichtet, alter Zugang entfernt
sudo jq ".multi_user=false" "$W/data/options.json" > "$W/o.json" && sudo cp "$W/o.json" "$W/data/options.json"
start
docker logs ot-multi 2>&1 | grep "WARNUNG: WebDAV/Google Drive nicht eingerichtet" >/dev/null || fail "keine Warnung ohne Mehrbenutzer"
docker exec ot-multi test -e /data/webdav && fail "WebDAV-Zugang ohne Mehrbenutzer nicht entfernt"
ok "WebDAV: ohne Mehrbenutzer entfernt, mit Warnung"
echo "Mehrbenutzer-Test bestanden"
