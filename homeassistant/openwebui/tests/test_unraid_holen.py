#!/usr/bin/env python3
"""Tests für unraid_ordner_holen gegen einen echten SSH-Server (asyncssh, lokal).

  python3 homeassistant/openwebui/tests/test_unraid_holen.py
"""
import asyncio, importlib.util, os, shutil, tempfile
from pathlib import Path
import asyncssh
spec = importlib.util.spec_from_file_location("u", Path(__file__).resolve().parents[1] / "unraid_tool.py")
u = importlib.util.module_from_spec(spec); spec.loader.exec_module(u)
d = Path(tempfile.mkdtemp()).resolve(); q = d / "appdata" / "dokuwiki" / "data"; inbox = d / "inbox"
ok = 0
def check(b, w, r=""):
    global ok
    assert b, f"{w}\n-> {r}"; ok += 1; print("ok  ", w)
def reste(): return [p for p in inbox.rglob("*") if ".teil" in p.name or "unvollstaendig" in p.name]
def leeren(): shutil.rmtree(inbox, ignore_errors=True); inbox.mkdir()
def ordner(): return [p for p in inbox.glob("*/*")]
stoer = {"an": ""}
async def bedienen(p):
    b = p.command
    if stoer["an"] == "aendern" and "sha256sum" in b: (q / "pages/start.txt").write_text("inzwischen geändert")
    if stoer["an"] == "abbruch" and "tar --null" in b: b = f"( {b} ) | head -c 200; exit 1"
    k = await asyncio.create_subprocess_exec("bash", "-c", b, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    o, e = await k.communicate(); p.stdout.write(o); p.stderr.write(e); p.exit(k.returncode)
class S(asyncssh.SSHServer):
    def begin_auth(self, n): return True
    def public_key_auth_supported(self): return True
    def validate_public_key(self, n, k): return True
async def main():
    for n in ("pages/projekt", "media", "meta", "conf"): (q / n).mkdir(parents=True)
    (q / "pages/start.txt").write_text("====== Äpfel ======\n"); (q / "pages/projekt/über uns.txt").write_text("x\r\n")
    (q / "media/bild.png").write_bytes(os.urandom(3_000_000)); (q / "media/leer.bin").write_bytes(b"")
    (q / "meta" / "zeile\num.meta").write_text("m"); open(os.fsencode(str(q / "media")) + b"/\xe4lt.png", "wb").write(b"\x00\xff")
    (q / "meta/-rf").write_text("Strich")
    (q / "conf/users.auth.php").write_text("david:hash"); (q / "conf/.env").write_text("A=b"); (q / "conf/local.php").write_text("titel")
    (d / "geheim").mkdir(); (d / "geheim/x").write_text("nein"); (q / "raus").symlink_to(d / "geheim"); (q / "media/link").symlink_to(d / "geheim/x")
    (d / "appdata/dokuwiki2").mkdir(); (d / "appdata/dokuwiki2/x").write_text("nein"); (q / "nichts").mkdir()
    hk, ck = asyncssh.generate_private_key("ssh-ed25519"), asyncssh.generate_private_key("ssh-ed25519")
    srv = await asyncssh.create_server(S, "127.0.0.1", 0, server_host_keys=[hk], process_factory=bedienen, encoding=None)
    t = u.Tools(); v = t.valves; v.host, v.port = "127.0.0.1", srv.sockets[0].getsockname()[1]
    v.privater_schluessel = ck.export_private_key().decode(); v.host_fingerprint = hk.get_fingerprint("sha256"); v.kopie_ziel = str(inbox)
    h = t.unraid_ordner_holen; leeren()
    r = await h(str(q)); check("kopie_ordner" in r and not ordner(), "ohne Freigabe abgeschaltet", r)
    v.kopie_ordner = str(d / "appdata/dokuwiki")
    r = await h(str(q), ["pages", "media", "meta"]); check(r.startswith("VOLLSTÄNDIG") and "7 Dateien" in r and "1 Symlinks" in r, "drei Unterordner", r)
    z = ordner()[0]
    a = {os.path.relpath(os.fsencode(p), os.fsencode(z)): p.read_bytes() for p in z.rglob("*") if p.is_file()}
    b = {os.path.relpath(os.fsencode(p), os.fsencode(q)): p.read_bytes() for n in ("pages", "media", "meta") for p in (q / n).rglob("*") if p.is_file() and not p.is_symlink()}
    check(a == b and len(a) == 7, "bytegenau, auch Umlaute, Latin-1-Namen, Zeilenumbruch im Namen, leere Datei"); check(not reste(), "keine Reste")
    check(int((z / "pages/start.txt").stat().st_mtime) == int((q / "pages/start.txt").stat().st_mtime), "Datum erhalten")
    leeren(); r = await h(str(q)); z = ordner()[0]; namen = {p.name for p in z.rglob("*")}
    check("users.auth.php" not in namen and ".env" not in namen and "local.php" in namen and "2 Dateien mit Zugangsdaten" in r and "raus" not in namen and "conf/users.auth.php" in r and "media/link" in r, "ganzer Ordner ohne Zugangsdaten und Symlinks", r)
    leeren()
    for p, un, w in ((d / "geheim", None, "fremder Ordner"), (d / "appdata/dokuwiki2", None, "ähnlicher Name"), (q / "raus", None, "Symlink nach außen"), (q, ["raus"], "Unterordner als Symlink"),
                     (str(q) + "/../../../geheim", None, "'..'"), (q, ["../../dokuwiki2"], "'..' im Unterordner"), (str(q) + "; id", None, "Shell-Zeichen"), ("/", None, "Wurzel"), (q / "gibtsnicht", None, "fehlt"), (q / "pages/start.txt", None, "Datei statt Ordner"), (q / "nichts", None, "leer")):
        r = await h(str(p), un); check(r.startswith("Fehler") and not ordner() and "nein" not in r, f"abgelehnt: {w}", r)
    v.kopie_max_mb = 1; r = await h(str(q)); check("kopie_max_mb" in r and not ordner(), "zu groß", r); v.kopie_max_mb = 2000
    for m, g in (("aendern", "weichen vom Original ab"), ("abbruch", "abgebrochen")):
        stoer["an"] = m; r = await h(str(q)); check(r.startswith("Fehler") and g in r and not ordner(), f"Störung {m}: nichts bleibt liegen", r)
    stoer["an"] = ""; srv.close()
try:
    asyncio.run(main()); print(ok, "Prüfungen bestanden")
finally: shutil.rmtree(d, ignore_errors=True)
