#!/usr/bin/env bash
# shellcheck disable=SC2016,SC2034,SC2227  # check() wertet die Bedingung mit eval aus (nutzt rc, out, gesichert)
# Test von /usr/local/bin/craft-schutz mit nachgebauten Kommandozeilen: Sicherung vorhandener Ziele,
# kein convert in die Eingabe, Schriftprüfung vor Text in Pfade, weißer Hintergrund für Rasterbilder.
set -euo pipefail
hier="$(cd "$(dirname "$0")" && pwd)"
schutz="$hier/../../rootfs/usr/local/bin/craft-schutz"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
fehler=0
check() { if eval "$1"; then echo "ok   $2"; else echo "FEHL $2"; fehler=$((fehler + 1)); fi; }
export CRAFT_SICHERUNG="$tmp/sicherung" FAKE_INFO="$tmp/info.json" CRAFT_OHNE_SICHERUNG=/tmp/craft_schutz_
mkdir -p "$tmp/prog" "$tmp/arbeit"
for p in vectorcraft-cli lightcraft-cli photocraft-cli pdfcraft-cli solidcraft-cli; do
  printf '#!/bin/sh\nif [ "$1" = info ]; then cat "$FAKE_INFO"; exit 0; fi\necho "ARGS: $*"\n' > "$tmp/prog/$p"
  chmod 755 "$tmp/prog/$p"
done
vc() { "$schutz" "$tmp/prog/vectorcraft-cli" "$@"; }
A="$tmp/arbeit"
echo '{"fonts":[{"family":"Sofia Sans","status":"ok"}]}' > "$FAKE_INFO"
echo alt > "$A/etikett.svg"; echo vorlage > "$A/etikett.vectorcraft"

rc=0; out=$(vc convert "$A/etikett.svg" "$A/etikett.svg" 2>&1) || rc=$?
check '[ "$rc" = 2 ] && [[ "$out" == *"Eingabedatei selbst"* ]] && [[ "$out" != *ARGS* ]]' "convert in die Eingabe: abgelehnt, nichts ausgeführt"

out=$(vc convert "$A/etikett.vectorcraft" "$A/etikett.svg" 2>&1)
gesichert=$(find "$tmp/sicherung" -name etikett.svg -type f 2>/dev/null | head -1)
check '[ -n "$gesichert" ] && [ "$(cat "$gesichert")" = alt ] && [[ "$out" == *"Sicherung:"* ]] && [[ "$out" == *"ARGS: convert"* ]]' "vorhandenes Ziel vorher gesichert, dann ausgeführt"

echo x > /tmp/craft_schutz_test.png
vc convert "$A/etikett.vectorcraft" /tmp/craft_schutz_test.png > /dev/null 2>&1
check '[ -z "$(find "$tmp/sicherung" -name craft_schutz_test.png)" ]' "unter /tmp keine Sicherung"
rm -f /tmp/craft_schutz_test.png

out=$(vc convert "$A/etikett.vectorcraft" "$A/v.png" 2>&1)
check '[[ "$out" == *"--background white"* ]]' "PNG ohne --background: weißer Hintergrund"
out=$(vc convert "$A/etikett.vectorcraft" "$A/v.png" --background transparent 2>&1)
check '[[ "$out" == *"--background transparent"* ]] && [[ "$out" != *"white"* ]]' "angegebener Hintergrund bleibt"
out=$(vc convert "$A/etikett.vectorcraft" "$A/v.pdf" 2>&1)
check '[[ "$out" != *"--background"* ]]' "PDF: kein Hintergrund ergänzt"

echo '{"fonts":[{"family":"Univers Condensed","style":"Regular","status":"missing"},{"family":"Sofia Sans","status":"ok"}]}' > "$FAKE_INFO"
rc=0; out=$(vc convert "$A/etikett.vectorcraft" "$A/neu.svg" --outline-text 2>&1) || rc=$?
check '[ "$rc" = 2 ] && [[ "$out" == *"Univers Condensed Regular"* ]] && [[ "$out" != *ARGS* ]]' "Text in Pfade mit fehlender Schrift: abgelehnt"
rc=0; vc run --in "$A/etikett.vectorcraft" --cmd type.createOutlines --export "$A/neu.svg" > /dev/null 2>&1 || rc=$?
check '[ "$rc" = 2 ]' "auch type.createOutlines in run"
out=$(vc convert "$A/etikett.vectorcraft" "$A/neu.svg" --outline-text --fehlende-schriften-ok 2>&1)
check '[[ "$out" == *"ARGS: convert"* ]] && [[ "$out" != *"fehlende-schriften-ok"* ]]' "mit Freigabe: ausgeführt, Freigabe nicht weitergegeben"
check 'vc convert "$A/etikett.vectorcraft" "$A/neu2.svg" 2>&1 | grep -q "ARGS: convert"' "ohne Pfade: fehlende Schrift stört nicht"

rm -rf "$tmp/sicherung"
printf '[{"command":"document.export","params":{"path":"%s"}}]' "$A/etikett.svg" > "$A/schritte.json"
vc run --in "$A/etikett.vectorcraft" --commands "$A/schritte.json" --export "$A/etikett.vectorcraft" > /dev/null 2>&1
check '[ -n "$(find "$tmp/sicherung" -name etikett.vectorcraft)" ] && [ -n "$(find "$tmp/sicherung" -name etikett.svg)" ]' "run: --export und Pfade in der Schritte-Datei gesichert"

rm -rf "$tmp/sicherung"; echo foto > "$A/foto_lc.jpg"
"$schutz" "$tmp/prog/lightcraft-cli" run --import "$A/foto.jpg" develop.auto app.export "path=$A/foto_lc.jpg" longEdge=0 > /dev/null 2>&1
check '[ -n "$(find "$tmp/sicherung" -name foto_lc.jpg)" ]' "lightcraft app.export path= gesichert"
rm -rf "$tmp/sicherung"; echo bild > "$A/bild.psd"
"$schutz" "$tmp/prog/photocraft-cli" run "$A/bild.psd" --cmd image.autoTone --in-place > /dev/null 2>&1
check '[ -n "$(find "$tmp/sicherung" -name bild.psd)" ]' "photocraft --in-place: Eingabe gesichert"
rm -rf "$tmp/sicherung"; echo seite > "$A/s1.png"
"$schutz" "$tmp/prog/pdfcraft-cli" render "$A/x.pdf" --page 1 --out "$A/s1.png" > /dev/null 2>&1
check '[ -n "$(find "$tmp/sicherung" -name s1.png)" ]' "pdfcraft --out gesichert"

sc() { "$schutz" "$tmp/prog/solidcraft-cli" "$@"; }
rm -rf "$tmp/sicherung"; echo teil > "$A/teil.sc"; echo plan > "$A/plan.pdf"; echo bild > "$A/teil.png"; echo stl > "$A/teil.stl"
printf '{"commands":[{"command":"drawing.export","params":{"sheet":"S1","format":"pdf","path":"%s"}}]}' "$A/plan.pdf" > "$A/zeichnung.json"
sc run "$A/zeichnung.json" --in "$A/teil.sc" --save "$A/teil.sc" --out "$A/teil.stl" > /dev/null 2>&1
check '[ -n "$(find "$tmp/sicherung" -name plan.pdf)" ] && [ -n "$(find "$tmp/sicherung" -name teil.sc)" ] && [ -n "$(find "$tmp/sicherung" -name teil.stl)" ]' "solidcraft run: Pfad im Skript, --save und --out gesichert"
rm -rf "$tmp/sicherung"
sc snapshot "$A/teil.sc" --out "$A/teil.png" --width 800 > /dev/null 2>&1
check '[ -n "$(find "$tmp/sicherung" -name teil.png)" ]' "solidcraft snapshot --out gesichert"
rm -rf "$tmp/sicherung"
sc exec --in "$A/teil.sc" drawing.export "{\"sheet\":\"S1\",\"format\":\"pdf\",\"path\":\"$A/plan.pdf\"}" > /dev/null 2>&1
check '[ -n "$(find "$tmp/sicherung" -name plan.pdf)" ]' "solidcraft exec mit JSON-Parametern: Ziel gesichert"

mkdir -p "$tmp/sicherung/20000101-000000"; touch -d '30 days ago' "$tmp/sicherung/20000101-000000"
vc info "$A/etikett.vectorcraft" > /dev/null 2>&1
check '[ ! -e "$tmp/sicherung/20000101-000000" ]' "Sicherungen älter als 14 Tage fallen weg"

if [ "$fehler" = 0 ]; then echo "alle Prüfungen bestanden"; else echo "$fehler Fehler"; fi
exit "$fehler"
