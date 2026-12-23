"""Selbsttest für `reise` (beim Bau): Dawarich, Immich, Kartenkacheln und Nominatim als lokaler
Ersatzserver; prüft daten → fotos → fotos holen → karten → bericht und, wenn vorhanden, dokument."""
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image

REISE = os.environ.get("REISE_BIN", "/usr/local/bin/reise")
fehler = []


def soll(bedingung, text, r=None):
    print(("ok    " if bedingung else "FEHLER ") + text)
    if not bedingung:
        fehler.append(text)
        if r is not None:
            print((r.stdout or "")[-1500:], (r.stderr or "")[-1500:])


# Segeltörn: Tag 1 Split → Milna (Brač), Tag 2 Hafentag, Tag 3 Milna → Hvar; Zeitzone Europe/Zagreb
TOERN = [
    ("2026-06-01", (43.5040, 16.4350), (43.3270, 16.4510), 9),
    ("2026-06-03", (43.3270, 16.4510), (43.1720, 16.4420), 8),
]


def punkte():
    out = []
    for datum, (la1, lo1), (la2, lo2), start_h in TOERN:
        t0 = int(time.mktime(time.strptime(datum + f" {start_h - 2:02d}:00", "%Y-%m-%d %H:%M")))  # UTC+2
        n = 240
        for i in range(n + 1):
            f = i / n
            la = la1 + (la2 - la1) * f + 0.01 * math.sin(f * math.pi * 3)
            lo = lo1 + (lo2 - lo1) * f + 0.02 * math.sin(f * math.pi)
            out.append({"latitude": str(la), "longitude": str(lo), "timestamp": t0 + i * 60 - time.timezone, "accuracy": 8})
    return out


PUNKTE = punkte()
FOTOS = [{"id": f"00000000-0000-4000-8000-{i:012d}", "localDateTime": ts, "fileCreatedAt": ts, "isFavorite": i == 2,
          "width": 4000, "height": 3000, "type": "IMAGE",
          "exifInfo": {"latitude": 43.4 - i * 0.02, "longitude": 16.44, "city": "Milna", "description": "Ankerbucht" if i == 1 else ""}}
         for i, ts in enumerate(["2026-06-01T11:00:00.000Z", "2026-06-01T15:30:00.000Z", "2026-06-02T10:00:00.000Z",
                                 "2026-06-03T09:15:00.000Z", "2026-06-03T13:40:00.000Z"])]
ANFRAGEN = {"dawarich": 0, "immich": 0, "kachel": 0, "nominatim": 0}


def jpeg(farbe, groesse=(800, 600)):
    b = io.BytesIO()
    Image.new("RGB", groesse, farbe).save(b, "JPEG")
    return b.getvalue()


class Ersatz(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def senden(self, daten, typ="application/json", code=200):
        if not isinstance(daten, bytes):
            daten = json.dumps(daten).encode()
        self.send_response(code)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(daten)))
        self.end_headers()
        self.wfile.write(daten)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == "/api/v1/points":
            ANFRAGEN["dawarich"] += 1
            if self.headers.get("Authorization") != "Bearer dawa":
                return self.senden({"error": "unauthorized"}, code=401)
            s, n = int(q.get("page", 1)), int(q.get("per_page", 100))
            return self.senden(PUNKTE[(s - 1) * n: s * n])
        if u.path.startswith("/api/assets/"):
            ANFRAGEN["immich"] += 1
            if self.headers.get("x-api-key") != "imm":
                return self.senden({"error": "unauthorized"}, code=401)
            return self.senden(jpeg("#3388cc", (1440, 1080) if "preview" in u.query else (250, 188)), "image/jpeg")
        if u.path.startswith("/kacheln/") or u.path.startswith("/see/"):
            ANFRAGEN["kachel"] += 1
            b = io.BytesIO()
            Image.new("RGBA", (256, 256), (170, 211, 223, 255) if u.path.startswith("/kacheln/") else (0, 0, 0, 0)).save(b, "PNG")
            return self.senden(b.getvalue(), "image/png")
        if u.path == "/reverse":
            ANFRAGEN["nominatim"] += 1
            la = float(q["lat"])
            ort = "Split" if la > 43.45 else ("Milna" if la > 43.25 else "Hvar")
            return self.senden({"address": {"town": ort}})
        self.senden({"error": "?"}, code=404)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        laenge = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(laenge) or b"{}")
        if u.path == "/api/search/metadata":
            ANFRAGEN["immich"] += 1
            if self.headers.get("x-api-key") != "imm":
                return self.senden({"error": "unauthorized"}, code=401)
            seite, groesse = int(body.get("page", 1)), int(body.get("size", 250))
            teil = FOTOS[(seite - 1) * groesse: seite * groesse]
            weiter = str(seite + 1) if seite * groesse < len(FOTOS) else None
            return self.senden({"assets": {"items": teil, "count": len(teil), "nextPage": weiter}})
        self.senden({"error": "?"}, code=404)


server = ThreadingHTTPServer(("127.0.0.1", 0), Ersatz)
threading.Thread(target=server.serve_forever, daemon=True).start()
basis = f"http://127.0.0.1:{server.server_address[1]}"

with tempfile.TemporaryDirectory() as tmp:
    t = Path(os.environ.get("REISE_TEST_ORDNER") or tmp)
    (t / "zugang.json").write_text(json.dumps({"dawarich": {"url": basis, "api_key": "dawa"},
                                               "immich": {"url": basis, "api_key": "imm"}}))
    env = {**os.environ, "REISE_ZUGANG": str(t / "zugang.json"), "REISE_CACHE": str(t / "cache"),
           "REISE_KACHELN_URL": basis + "/kacheln/{z}/{x}/{y}.png", "REISE_SEEZEICHEN_URL": basis + "/see/{z}/{x}/{y}.png",
           "REISE_NOMINATIM_URL": basis, "HOME": str(t)}
    o = t / "toern"

    def lauf(*args):
        return subprocess.run([REISE, *args, "--ordner", str(o)], capture_output=True, text=True, env=env, timeout=300)

    r = lauf("daten", "--von", "2026-06-01", "--bis", "2026-06-03", "--art", "segeln", "--zeitzone", "Europe/Zagreb")
    soll(r.returncode == 0 and (o / "reise.json").exists(), "daten aus Dawarich", r)
    rj = json.loads((o / "reise.json").read_text()) if (o / "reise.json").exists() else {"tage": []}
    tage = rj["tage"]
    soll(len(tage) == 3 and not tage[1].get("strecke_m"), "drei Tage, Tag 2 ohne Strecke")
    if len(tage) == 3 and tage[0].get("strecke_m"):
        sm = tage[0]["strecke_m"] / 1852
        soll(9 < sm < 14 and 3.5 * 3600 < tage[0]["unterwegs_s"] <= 4 * 3600 + 60,
             f"Tag 1: Strecke {sm:.1f} sm und Zeit {tage[0]['unterwegs_s'] / 3600:.1f} h plausibel")
        soll(tage[0]["start"].get("ort") == "Split" and tage[0]["ziel"].get("ort") == "Milna", "Ortsnamen Split → Milna")
        soll(len(tage[0]["track"]) < 241, "Track vereinfacht")

    r = lauf("fotos")
    soll(r.returncode == 0 and (o / "fotos" / "kontakt-T1.jpg").exists() and (o / "fotos" / "kontakt-T3.jpg").exists(),
         "fotos: Vorschauen und Kontaktbögen je Tag", r)
    rj = json.loads((o / "reise.json").read_text())
    nr = [f["nr"] for f in rj.get("fotos", [])]
    soll(nr == ["T1-01", "T1-02", "T2-01", "T3-01", "T3-02"], f"Fotos nach Tag nummeriert ({nr})")

    r = lauf("fotos", "holen", "T1-02", "T3-01")
    soll(r.returncode == 0 and Image.open(o / "fotos" / "T1-02.jpg").width == 1440, "fotos holen: Vorschaugröße", r)

    r = lauf("karten")
    soll(r.returncode == 0 and (o / "karten" / "uebersicht.jpg").exists() and (o / "karten" / "tag-3.jpg").exists()
         and not (o / "karten" / "tag-2.jpg").exists(), "karten: Übersicht und je Tag mit Strecke", r)
    soll("Kartengrund" not in r.stderr and ANFRAGEN["kachel"] > 0, "Kartenkacheln geladen (mit Seezeichen)")
    if (o / "karten" / "tag-1.jpg").exists():
        bild = Image.open(o / "karten" / "tag-1.jpg").convert("RGB")
        roh = bild.tobytes()
        blau = sum(1 for i in range(0, len(roh), 3) if roh[i + 2] > 200 and roh[i] < 60)
        soll(blau > 500, "Track auf der Karte sichtbar")

    vor = ANFRAGEN["kachel"]
    r = lauf("karten")
    soll(r.returncode == 0 and ANFRAGEN["kachel"] == vor, "Kacheln aus dem Zwischenspeicher", r)

    r = lauf("bericht", "--titel", "Mitteldalmatien")
    md = (o / "reise.md").read_text() if (o / "reise.md").exists() else ""
    soll(r.returncode == 0 and md.startswith("---\nstil: persoenlich\nart: reise"), "bericht: reise.md", r)
    erste = md.split("---", 2)[-1].lstrip().splitlines()
    soll(erste[:3] == ["# Überblick", "", "| Tag | Datum | Etappe | Art | Strecke | Unterwegs | Ø Tempo |"],
         "beginnt mit der Zusammenfassung")
    soll("Split → Milna" in md and " sm |" in md and " kn |" in md and "**Gesamt**" in md and "Ruhetag" in md,
         "Zusammenfassung mit Etappen, sm/kn, Ruhetag und Summe")
    soll("![Route" in md and "karten/tag-1.jpg" in md and "fotos/T1-02.jpg" in md and "titelbild: fotos/T1-02.jpg" in md,
         "Übersichtskarte, Tageskarten, gewählte Fotos, Titelbild")
    r = lauf("bericht")
    soll(r.returncode != 0 and "ueberschreiben" in r.stderr, "bericht überschreibt nicht ohne --ueberschreiben", r)

    (t / "falsch.json").write_text(json.dumps({"dawarich": {"url": basis, "api_key": "x"}}))
    r = subprocess.run([REISE, "daten", "--von", "2026-06-01", "--bis", "2026-06-01", "--ordner", str(t / "f")],
                       capture_output=True, text=True, env={**env, "REISE_ZUGANG": str(t / "falsch.json")})
    soll(r.returncode != 0 and "HTTP 401" in r.stderr, "falscher Schlüssel: klare Meldung", r)
    r = subprocess.run([REISE, "fotos", "--ordner", str(o)], capture_output=True, text=True,
                       env={**env, "REISE_ZUGANG": str(t / "falsch.json")})
    soll(r.returncode != 0 and "immich ist nicht eingerichtet" in r.stderr, "Immich fehlt: klare Meldung", r)

    if shutil.which("dokument") and os.environ.get("REISE_OHNE_DOKUMENT") != "1":
        r = subprocess.run(["dokument", "reise.md", "-f", "pdf"], cwd=o, capture_output=True, text=True, timeout=600)
        txt = subprocess.run(["pdftotext", str(o / "reise.pdf"), "-"], capture_output=True, text=True).stdout if (o / "reise.pdf").exists() else ""
        soll(r.returncode == 0 and "Überblick" in txt and "Split → Milna" in txt and "Gesamt" in txt, "dokument setzt den Reisebericht", r)

server.shutdown()
if fehler:
    print(f"{len(fehler)} Fehler")
    sys.exit(1)
print("reise: alle Tests bestanden")
