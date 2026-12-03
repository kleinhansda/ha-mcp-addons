"""Beim Bau: Schwelle für „abwesend“ einstellbar (Benachrichtigungen per Webhook).

Open WebUI schickt Benachrichtigungen mit Zustellung „Wenn abwesend“ nur, wenn der letzte
Heartbeat des Nutzers länger als 3 Minuten zurückliegt (Users.is_user_active, fest 180 s).
Dieser Patch liest die Schwelle aus ABWESEND_NACH_SEKUNDEN (Standard 180, mindestens 10).
Kürzere Schwellen brauchen einen kürzeren Heartbeat (WEBSOCKET_HEARTBEAT_INTERVAL, 5–90 s),
sonst gilt eine offene Seite zwischen zwei Heartbeats als abwesend.
Passt die Stelle nach einem Update nicht mehr, bricht der Bau ab.
"""
import sys

DATEI = sys.argv[1] if len(sys.argv) > 1 else "/app/backend/open_webui/models/users.py"
ANKER = (
    "            last_active_at = await session.scalar(select(User.last_active_at).where(User.id == user_id))\n"
    "            if last_active_at:\n"
    "                # Consider user active if last_active_at within the last 3 minutes\n"
    "                three_minutes_ago = int(time.time()) - 180\n"
)
MARKE = "# [ha-addons] Abwesend-Schwelle"
EINSATZ = (
    "            last_active_at = await session.scalar(select(User.last_active_at).where(User.id == user_id))\n"
    "            if last_active_at:\n"
    f"                {MARKE}: ABWESEND_NACH_SEKUNDEN statt fest 3 Minuten\n"
    "                import os as _os\n"
    "                try:\n"
    "                    _schwelle = max(10, int(_os.environ.get('ABWESEND_NACH_SEKUNDEN') or 180))\n"
    "                except ValueError:\n"
    "                    _schwelle = 180\n"
    "                three_minutes_ago = int(time.time()) - _schwelle\n"
)

text = open(DATEI, encoding="utf-8").read()
if MARKE in text:
    print("abwesend_schwelle: schon gepatcht")
    sys.exit(0)
if text.count(ANKER) != 1:
    sys.exit(f"abwesend_schwelle: Stelle in is_user_active {text.count(ANKER)}x gefunden statt 1x – Patch an neue Open-WebUI-Version anpassen")
text = text.replace(ANKER, EINSATZ)
compile(text, DATEI, "exec")
open(DATEI, "w", encoding="utf-8").write(text)
print("abwesend_schwelle: eingesetzt")
