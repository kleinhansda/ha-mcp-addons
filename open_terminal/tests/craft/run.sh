#!/usr/bin/env bash
# shellcheck disable=SC2016,SC2034  # check() wertet die Bedingung mit eval aus, rc nutzt sie
# Test von /usr/local/bin/terminal-craft (Option craft_apps) mit nachgebauten Releases über einen
# lokalen HTTP-Server: Laden mit Prüfsumme, Link, Wiederholung ohne Download, neue Version ersetzt die
# alte, falsche Prüfsumme, Abwählen entfernt.
set -euo pipefail
hier="$(cd "$(dirname "$0")" && pwd)"
skript="$hier/../../rootfs/usr/local/bin/terminal-craft"
tmp="$(mktemp -d)"
trap 'kill "$server" 2>/dev/null || true; rm -rf "$tmp"' EXIT
case "$(uname -m)" in x86_64) A=x86_64 ;; aarch64|arm64) A=aarch64 ;; esac
fehler=0
check() { if eval "$1"; then echo "ok   $2"; else echo "FEHL $2"; fehler=$((fehler + 1)); fi; }

# release <app> <version> <asset> <inner> [kaputt]: Archiv mit einer Mini-Kommandozeile und SHA256SUMS.txt
release() {
  local app=$1 v=$2 inner=$4 d="$tmp/www/$1/releases/download/v$2" n="$3-$2-linux-$A"
  mkdir -p "$d" "$tmp/bau/$n/$(dirname "$inner")"
  printf '#!/bin/sh\necho "%s %s"\n' "$app" "$v" > "$tmp/bau/$n/$inner"
  chmod 755 "$tmp/bau/$n/$inner"
  tar czf "$d/$n.tar.gz" -C "$tmp/bau" "$n"
  (cd "$d" && sha256sum "$n.tar.gz" > SHA256SUMS.txt)
  [ "${5:-}" = kaputt ] && echo "kaputt" >> "$d/$n.tar.gz"
  return 0
}
release vectorcraft 1.0.0 vectorcraft bin/vectorcraft-cli
release vectorcraft 1.1.0 vectorcraft bin/vectorcraft-cli
release pdfcraft 2.0.0 pdfcraft-cli pdfcraft-cli
release photocraft 3.0.0 photocraft bin/photocraft-cli kaputt

port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$tmp/www" >/dev/null 2>&1 &
server=$!
for _ in $(seq 50); do curl -fs "http://127.0.0.1:$port/" >/dev/null && break; sleep 0.1; done

export CRAFT_DIR="$tmp/craft" CRAFT_BIN="$tmp/bin" CRAFT_BASE="http://127.0.0.1:$port" CRAFT_VERSIONEN="$tmp/versionen"
export CRAFT_SCHUTZ="$hier/../../rootfs/usr/local/bin/craft-schutz" CRAFT_SICHERUNG="$tmp/sicherung"
mkdir -p "$CRAFT_BIN"
versionen() { printf '%s\n' "# app version asset inner" \
  "vectorcraft $1 vectorcraft bin/vectorcraft-cli" \
  "photocraft 3.0.0 photocraft bin/photocraft-cli" \
  "pdfcraft 2.0.0 pdfcraft-cli pdfcraft-cli" > "$CRAFT_VERSIONEN"; }

versionen 1.0.0
rc=0; bash "$skript" vectorcraft pdfcraft > "$tmp/log1" 2>&1 || rc=$?
check '[ "$rc" = 0 ]' "Laden: Exit 0"
check '[ "$("$CRAFT_BIN/vectorcraft-cli")" = "vectorcraft 1.0.0" ]' "vectorcraft-cli über den Wrapper lauffähig"
check 'grep -q "terminal-craft: Wrapper" "$CRAFT_BIN/vectorcraft-cli" && grep -q "craft-schutz" "$CRAFT_BIN/vectorcraft-cli"' "Wrapper ruft craft-schutz auf"
check '[ "$("$CRAFT_BIN/pdfcraft-cli")" = "pdfcraft 2.0.0" ]' "pdfcraft-cli (Archiv ohne bin/) verlinkt"
check '[ ! -e "$CRAFT_BIN/photocraft-cli" ]' "nicht gewählte App nicht geladen"
check '[ "$(stat -c %a "$CRAFT_DIR/vectorcraft-1.0.0")" = 755 ] && [ "$(stat -c %a "$CRAFT_DIR/vectorcraft-1.0.0/vectorcraft-cli")" = 755 ]' "Rechte 755 für alle Konten"

rm -f "$CRAFT_BIN"/*-cli
bash "$skript" vectorcraft pdfcraft > "$tmp/log2" 2>&1
check '! grep -q "lade" "$tmp/log2" && [ -x "$CRAFT_BIN/vectorcraft-cli" ]' "Neustart: kein Download, Link wieder da"

versionen 1.1.0
bash "$skript" vectorcraft pdfcraft > "$tmp/log3" 2>&1
check '[ "$("$CRAFT_BIN/vectorcraft-cli")" = "vectorcraft 1.1.0" ] && [ ! -e "$CRAFT_DIR/vectorcraft-1.0.0" ]' "neue Version ersetzt die alte"

rc=0; bash "$skript" vectorcraft pdfcraft photocraft > "$tmp/log4" 2>&1 || rc=$?
check '[ "$rc" != 0 ] && grep -q "FEHLER: photocraft" "$tmp/log4" && [ ! -e "$CRAFT_BIN/photocraft-cli" ] && [ ! -e "$CRAFT_DIR/photocraft-3.0.0" ]' "falsche Prüfsumme: nichts installiert, Exit ungleich 0"
check '[ -x "$CRAFT_BIN/vectorcraft-cli" ]' "Fehler bei einer App lässt die anderen stehen"

ln -s /bin/true "$CRAFT_BIN/pdfcraft-cli.fremd"
# alter Link aus 0.19.1.x wird durch den Wrapper ersetzt
ln -sfn "$CRAFT_DIR/vectorcraft-1.1.0/vectorcraft-cli" "$CRAFT_BIN/vectorcraft-cli"
bash "$skript" vectorcraft pdfcraft > "$tmp/log4b" 2>&1 || true
check '[ ! -L "$CRAFT_BIN/vectorcraft-cli" ] && grep -q "terminal-craft: Wrapper" "$CRAFT_BIN/vectorcraft-cli"' "alter Link wird zum Wrapper"
printf '#!/bin/sh\necho eigenes\n' > "$tmp/eigenes"; cp "$tmp/eigenes" "$CRAFT_BIN/pdfcraft-cli"; chmod 755 "$CRAFT_BIN/pdfcraft-cli"
bash "$skript" vectorcraft pdfcraft > "$tmp/log4c" 2>&1 || true
check '[ "$("$CRAFT_BIN/pdfcraft-cli")" = eigenes ] && grep -q "WARNUNG: .*pdfcraft-cli gehört nicht" "$tmp/log4c"' "fremde Datei gleichen Namens bleibt stehen"
rm -f "$CRAFT_BIN/pdfcraft-cli"
bash "$skript" vectorcraft pdfcraft > /dev/null 2>&1 || true
bash "$skript" vectorcraft > "$tmp/log5" 2>&1
check '[ ! -e "$CRAFT_BIN/pdfcraft-cli" ] && [ ! -e "$CRAFT_DIR/pdfcraft-2.0.0" ] && [ -L "$CRAFT_BIN/pdfcraft-cli.fremd" ]' "Abwählen entfernt Link und Dateien, fremde Links bleiben"
bash "$skript" > "$tmp/log6" 2>&1
check '[ -z "$(ls "$CRAFT_DIR")" ] && [ ! -e "$CRAFT_BIN/vectorcraft-cli" ]' "ohne Auswahl ist alles entfernt"

# App aus einem anderen Repo (Spalte 5, z. B. SolidCraft bei tangency-labs)
release tangency-labs/solidcraft 0.68.0 solidcraft-cli solidcraft-cli
export CRAFT_GITHUB="http://127.0.0.1:$port"
printf '%s\n' "solidcraft 0.68.0 solidcraft-cli solidcraft-cli tangency-labs/solidcraft" > "$CRAFT_VERSIONEN"
rc=0; bash "$skript" solidcraft > "$tmp/log7" 2>&1 || rc=$?
check '[ "$rc" = 0 ] && [ "$("$CRAFT_BIN/solidcraft-cli")" = "tangency-labs/solidcraft 0.68.0" ]' "App aus anderem Repo (Spalte 5) geladen"
bash "$skript" > /dev/null 2>&1
check '[ ! -e "$CRAFT_BIN/solidcraft-cli" ] && [ -z "$(ls "$CRAFT_DIR")" ]' "App aus anderem Repo abgewählt entfernt"

# Image und Option passen zusammen: jede App aus dem Dockerfile ist wählbar und umgekehrt
ot="$hier/../.."
apps_docker=$(grep -oE '^    "[a-z]+ \$\{[A-Z]+_VERSION\} ' "$ot/Dockerfile" | grep -oE '"[a-z]+' | tr -d '"' | sort | tr '\n' ' ')
apps_option=$(grep -A1 '^  craft_apps:$' "$ot/config.yaml" | grep -oE 'list\([a-z|]+\)' | sed 's/list(//; s/)//' | tr '|' '\n' | sort | tr '\n' ' ')
check '[ -n "$apps_docker" ] && [ "$apps_docker" = "$apps_option" ]' "Dockerfile und craft_apps nennen dieselben Apps ($apps_docker)"
for arg in $(grep -E '^    "[a-z]+ \$\{' "$ot/Dockerfile" | grep -oE '\$\{[A-Z]+_VERSION\}' | sort -u | tr -d '${}'); do
  check 'grep -qE "^ARG $arg=[0-9]" "$ot/Dockerfile"' "ARG $arg gesetzt"
done

if [ "$fehler" = 0 ]; then echo 'alle Prüfungen bestanden'; else echo "$fehler Fehler"; fi
exit "$fehler"
