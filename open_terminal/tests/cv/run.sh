#!/usr/bin/env bash
# shellcheck disable=SC2016,SC2034  # check() wertet die Bedingung mit eval aus (nutzt rc, out)
# Test von /usr/local/bin/cv-pruefen mit einer erfundenen Lebenslauf-YAML (gleiches Schema wie Davids
# Template) und einem dazu erzeugten PDF, in dem das kaputte Bullet fehlt (wie beim echten Fehler).
set -euo pipefail
hier="$(cd "$(dirname "$0")" && pwd)"
pruefen="$hier/../../rootfs/usr/local/bin/cv-pruefen"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
fehler=0
check() { if eval "$1"; then echo "ok   $2"; else echo "FEHL $2"; fehler=$((fehler + 1)); fi; }

cat > "$tmp/gut.yml" <<'YML'
Professional Experience:
  Beispiel GmbH:
    info:
      location: Frankfurt am Main
      country: Germany
    levels:
      Data Scientist, Sr.:
        from: "2024-07-01"
        till: today
        experience:
          - Led the **reporting** workstream for 12 markets and three re-platforming waves
          - "Cut monthly delivery time: from five days to two"
Education:
  Beispiel-Universität:
    info: {location: Mainz, country: Germany}
    levels:
      Dr. rer. nat.:
        occupation: Biologie
        from: "2014-10-01"
        till: "2019-09-30"
Miscellaneous:
  Additional Training:
    Databricks Lakehouse Fundamentals: {from: "2025-01-01", till: "2025-01-31"}
YML
sed -e 's|          - "Cut monthly delivery time: from five days to two"|          - Built the quality checks [TODO: Zahl] for all deliveries\n          - "Cut monthly delivery time: from five days to two"|' \
    -e 's|        from: "2024-07-01"|        from: 2024-07-01|' "$tmp/gut.yml" > "$tmp/kaputt.yml"
printf 'data;data_lvl;tools;tools_lvl\nData Architecture;3;R & SQL;3\nStatistics;3;Python (GenAI-assisted);2\nReporting;2;Databricks;2\nBiology;3;Git;2\n' > "$tmp/skills.csv"

# PDF wie vom Template: Bullets als Text (ohne Markdown), mit Silbentrennung; das kaputte Bullet fehlt
python3 - "$tmp" <<'PY'
import sys
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
t = sys.argv[1]
for name, zeilen in {
    "gut.pdf": ["Led the reporting workstream for 12 markets and three re-",
                "platforming waves", "Cut monthly delivery time: from five days to two",
                "Data Architecture R & SQL Statistics Python (GenAI-assisted) Reporting Databricks Biology Git"],
    "kaputt.pdf": ["Led the reporting workstream for 12 markets and three re-platforming waves",
                   "* Zahl] for all deliveries", "Cut monthly delivery time: from five days to two"],
}.items():
    c = canvas.Canvas(f"{t}/{name}", pagesize=A4)
    for seite in range(2):
        y = 800
        for z in (zeilen if seite == 0 else ["Seite 2"]):
            c.drawString(50, y, z); y -= 20
        c.showPage()
    c.save()
PY

rc=0; out=$("$pruefen" "$tmp/gut.yml" "$tmp/gut.pdf" --skills "$tmp/skills.csv") || rc=$?
check '[ "$rc" = 0 ] && [[ "$out" == *"2 Bullets geprüft"*"0 Fehler"* ]]' "saubere Daten: keine Fehler, Bullets trotz Markdown und Silbentrennung gefunden"
rc=0; out=$("$pruefen" "$tmp/kaputt.yml" "$tmp/kaputt.pdf") || rc=$?
check '[ "$rc" = 1 ]' "kaputte Daten: Exit 1"
check '[[ "$out" == *"Zeile 12: Bullet wird als Schlüssel-Wert-Paar gelesen"* ]]' 'unzitiertes ": " mit Zeilennummer gemeldet'
check '[[ "$out" == *"Datum 2024-07-01 ohne Anführungszeichen"* ]]' "Datum ohne Anführungszeichen gemeldet"
rc=0; out=$("$pruefen" "$tmp/gut.yml" "$tmp/kaputt.pdf" --skills "$tmp/skills.csv") || rc=$?
check '[[ "$out" == *"Skill fehlt im PDF: „Statistics“"* ]]' "fehlende Skill-Zeile im PDF gemeldet"
printf '          - "[TODO: Zahl] dashboards"\n' > "$tmp/todo.txt"
sed '/Led the/r '"$tmp/todo.txt" "$tmp/gut.yml" > "$tmp/todo.yml"
rc=0; out=$("$pruefen" "$tmp/todo.yml") || rc=$?
check '[ "$rc" = 0 ] && [[ "$out" == *"WARNUNG  Zeile 12: Platzhalter [TODO: Zahl]"* ]]' "zitierter Platzhalter: nur Warnung"
printf '          - [TODO: Zahl] dashboards\n' > "$tmp/todo2.txt"
sed '/Led the/r '"$tmp/todo2.txt" "$tmp/gut.yml" > "$tmp/todo2.yml"
rc=0; out=$("$pruefen" "$tmp/todo2.yml") || rc=$?
check '[ "$rc" = 1 ] && [[ "$out" == *"YAML nicht lesbar"*"beginnt mit"* ]]' "unzitierter Platzhalter am Anfang: Fehler mit Hinweis"
printf 'data;lvl\n' > "$tmp/schlecht.csv"
rc=0; out=$("$pruefen" "$tmp/gut.yml" --skills "$tmp/schlecht.csv") || rc=$?
check '[ "$rc" = 1 ] && [[ "$out" == *"Kopfzeile muss genau"* ]]' "falsche CSV-Kopfzeile"
printf -- '---\nart: anschreiben\n---\nKurz — zu kurz.\n' > "$tmp/brief.md"
rc=0; out=$("$pruefen" "$tmp/gut.yml" --anschreiben "$tmp/brief.md") || rc=$?
check '[[ "$out" == *"Wörter Brieftext, erwartet 250 bis 350"* ]] && [[ "$out" == *"„—“ im Text"* ]]' "Anschreiben: Länge und Gedankenstrich"
sed '/^    info:$/,/^      country: Germany$/d' "$tmp/gut.yml" > "$tmp/ohneinfo.yml"
out=$("$pruefen" "$tmp/ohneinfo.yml" || true)
check '[[ "$out" == *"„Beispiel GmbH“ ohne info"* ]]' "Station ohne info: Warnung"

if [ "$fehler" = 0 ]; then echo "alle Prüfungen bestanden"; else echo "$fehler Fehler"; fi
exit "$fehler"
