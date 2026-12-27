"""Heruntergeladene Dateien mit 0660 statt 0600 ablegen und nicht nach einer Stunde löschen.

workspace-mcp legt Anhänge und Drive-Dateien mit 0600 an. Hat der Zielordner Vorgabe-ACLs (z. B.
Schreibrecht für das Konto von Open Terminal), wird daraus eine leere ACL-Maske: Die geerbten
Einträge stehen da, wirken aber nicht ("Permission denied"). Mit 0660 gelten sie. Für alle anderen
bleibt die Datei gesperrt.

Außerdem löscht workspace-mcp vor jedem Download alle Dateien direkt im Zielordner, die älter als eine
Stunde sind, auch fremde. Hier ist das ein Arbeitsordner unter /share, deshalb: Ablauf nach 100 Jahren.

Aufruf: download_rechte.py <site-packages>
"""
import pathlib
import sys

ERSETZEN = (
    ("DEFAULT_EXPIRATION_SECONDS = 3600\n", "3600", "100 * 365 * 86400"),
    ('                os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0),\n                0o600,\n',
     "0o600", "0o660"),
    ("            os.chmod(file_path, 0o600)\n", "0o600", "0o660"),
)

datei = pathlib.Path(sys.argv[1]) / "core" / "attachment_storage.py"
text = datei.read_text(encoding="utf-8")
for a, alt, neu in ERSETZEN:
    if text.count(a) != 1:
        sys.exit(f"download_rechte: Stelle nicht eindeutig gefunden ({text.count(a)}x): {a.strip()!r}")
    text = text.replace(a, a.replace(alt, neu))
compile(text, str(datei), "exec")
datei.write_text(text, encoding="utf-8")
print("download_rechte: ok")
