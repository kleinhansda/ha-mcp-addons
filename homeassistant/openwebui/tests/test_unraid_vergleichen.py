#!/usr/bin/env python3
"""Tests für unraid_stack_lesen/_schreiben/_vergleichen: echte Dateien, docker nur nachgebaut (lokal mit bash statt SSH).

  python3 homeassistant/openwebui/tests/test_unraid_vergleichen.py
"""
import asyncio, importlib.util, os, shutil, subprocess, tempfile
from pathlib import Path
spec = importlib.util.spec_from_file_location("u", Path(__file__).resolve().parents[1] / "unraid_tool.py")
u = importlib.util.module_from_spec(spec); spec.loader.exec_module(u)
d = Path(tempfile.mkdtemp()); st = d / "stacks/immich"; st.mkdir(parents=True)
(d / "bin").mkdir(); (d / "bin/docker").write_text('#!/bin/sh\n! grep -q KAPUTT docker-compose.yml .entwurf.yml 2>/dev/null\n'); (d / "bin/docker").chmod(0o755)
os.environ["PATH"] = f"{d / 'bin'}:{os.environ['PATH']}"
G = "Geheim4711"; C = b"services:\n  a:\n    image: x:${V}\n    environment:\n      DB_PASSWORD: Geheim4711\n"; E = b"# Version\nIMMICH_VERSION=v3.2.4\nDB_PASSWORD=Geheim4711\n"
b = d / "backups/immich-pre-20261229-091839"; (b / "stack").mkdir(parents=True)
(b / "stack/docker-compose.yml").write_bytes(C); (b / "stack/.env").write_bytes(E); (d / "backups/immich-x-20261229-101010.unvollstaendig").mkdir()
subprocess.run("find . -type f ! -name SHA256SUMS -print0 | xargs -0 sha256sum > SHA256SUMS", shell=True, cwd=b, check=True)
class R:
    def __init__(s, rc, out): s.exit_status, s.stdout, s.stderr = rc, out, ""
class Conn:
    async def run(s, cmd, input=None, check=False):
        p = await asyncio.create_subprocess_exec("bash", "-c", cmd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        o, _ = await p.communicate((input or "").encode()); return R(p.returncode, o.decode())
    async def __aenter__(s): return s
    async def __aexit__(s, *a): pass
ok = 0
def check(x, w, r=""):
    global ok
    assert x, f"{w}\n-> {r}"; ok += 1; print("ok  ", w)
def frisch(c=C, e=E):
    shutil.rmtree(st); st.mkdir(); (st / "docker-compose.yml").write_bytes(c); (st / ".env").write_bytes(e)
def cy(): return (st / "docker-compose.yml").read_bytes()
def ey(): return (st / ".env").read_bytes()
async def main():
    t = u.Tools(); t.valves.stacks_ordner = str(d / "stacks"); t.valves.sicherungs_ordner = str(d / "backups")
    async def verb(): return Conn()
    t._verbinden = verb; w, v, N = t.unraid_stack_schreiben, t.unraid_stack_vergleichen, b.name
    for y in ("environment:\n  DB_PASSWORD: Geheim4711\n", "environment:\n  - DB_PASSWORD=Geheim4711\n", 'environment:\n  - "DB_PASSWORD=Geheim4711"\n', "a:\n\n  'API_KEY': Geheim4711\nb: c\n", "secrets:\r\n  TOKEN: Geheim4711\r\n", "command: --password=Geheim4711\n"):
        check(G not in u._schwaerzen(y) and u._wiederherstellen(u._schwaerzen(y), y, "x").splitlines() == y.splitlines(), f"verdeckt und zurückgeholt: {y!r}", u._schwaerzen(y))
    y = "environment:\n  TZ: Europe/Berlin\nvolumes:\n  - /a:/b\n"; check(u._schwaerzen(y) == y, "Harmloses bleibt lesbar")
    frisch(); r = await t.unraid_stack_lesen("immich"); check(G not in r and "Anzeigezeile" in r, "Lesen: ohne Geheimnis, Anzeigezeile erkennbar", r)
    cteil, eteil = r.split("\n\n==="); eteil = "===" + eteil
    r = await w("immich", cteil, eteil); check(r.startswith("Unverändert") and cy() == C and ey() == E and not (st / "backup").exists(), "Gelesenes mit Anzeigezeilen zurückgeschrieben: nichts ändert sich", r)
    r = await w("immich", f"# {st}/docker-compose.yml\n" + cteil.split("\n", 1)[1]); check(r.startswith("Unverändert") and cy() == C, "alte Anzeigezeile (#) wird auch entfernt", r)
    r = await w("immich", env=eteil.replace("v3.2.4", "v4.0.1").replace("IMMICH_VERSION=***", "IMMICH_VERSION=v4.0.1"))
    check(cy() == C and ey() == E.replace(b"v3.2.4", b"v4.0.1") and "v3.2.4 → v4.0.1" in r and "bytegenau unverändert" in r and G not in r, "nur .env: Compose bytegenau, eine Zeile geändert", r)
    r = await v("immich", N); check("docker-compose.yml: bytegleich" in r and "v3.2.4 → v4.0.1" in r and "DB_PASSWORD" not in r and G not in r, "Vergleich zeigt nur die Version", r)
    frisch(C.replace(b"Geheim4711", b"Anders99")); r = await v("immich", N); check("ANDERS" in r and "verdeckte" in r and "Anders99" not in r and G not in r, "geändertes Geheimnis gemeldet, nicht gezeigt", r)
    kopf = f"# {st}/docker-compose.yml\n".encode(); frisch(kopf + C); r = await v("immich", N); check("ANDERS" in r and "+# " in r, "überzählige Zeile gefunden", r)
    r = await v("immich", N, ["docker-compose.yml"]); alt = list((st / "backup").iterdir())
    check(cy() == C and len(alt) == 1 and alt[0].read_bytes() == kopf + C and "docker-compose.yml: bytegleich" in r and "ohne Fehler" in r, "wiederhergestellt, vorige Fassung gesichert", r)
    frisch(kopf + C); r = await w("immich", (kopf + C).decode()); check(r.startswith("Unverändert") and cy() == kopf + C, "steht die Zeile wirklich in der Datei, bleibt sie", r)
    frisch(C.replace(b"\n", b"\r\n")); r = await w("immich", C.decode().replace("image: x", "image: y")); check(cy() == C.replace(b"image: x", b"image: y").replace(b"\n", b"\r\n"), "Zeilenenden bleiben", r)
    frisch(C.rstrip()); r = await w("immich", C.decode().replace("image: x", "image: y")); check(cy() == C.rstrip().replace(b"image: x", b"image: y"), "Dateiende bleibt", r)
    frisch(); r = await w("immich", C.decode() + "# KAPUTT\n"); check(r.startswith("Fehler") and cy() == C and not list(st.glob(".entwurf*")), "ungültige Datei: nichts geändert", r)
    r = await w("immich"); check(r.startswith("Fehler") and cy() == C, "ohne compose und env: Fehler", r)
    r = await w("neu1", env="A=1", neu=True); check(r.startswith("Fehler") and not (d / "stacks/neu1").exists(), "neuer Stack ohne compose: Fehler", r)
    r = await w("neu1", C.decode(), "A=1", True); check(r.startswith("Angelegt") and (d / "stacks/neu1/docker-compose.yml").read_bytes() == C, "neuer Stack", r)
    r = await v("immich"); check(N in r and "unvollstaendig" not in r, "Sicherungen auflisten, nur fertige", r)
    for s, h in (("../immich-pre-20261229-091839", None), ("nc-20261229-091839", None), ("immich-x-20261229-101010.unvollstaendig", None), ("immich-20200101-000000", None), (N, ["../x"]), (N, ["name"]), (N, [u.OVERRIDE])):
        r = await v("immich", s, h); check(r.startswith("Fehler") and cy() == C and ey() == E, f"abgelehnt: {s} {h}", r)
    frisch(); r = await w("immich", C.decode().replace("x:", "y:"), env=E.decode().replace("v3.2.4", "v4.0.1"), sicherung=False)
    check(b"image: y:" in cy() and b"v4.0.1" in ey() and not (st / "backup").exists() and "ohne Sicherung" in r and sorted(x.name for x in st.iterdir()) == [".env", "docker-compose.yml"], "sicherung=False: geändert, keine Kopie", r)
    frisch(); r = await w("immich", C.decode() + "# KAPUTT\n", sicherung=False); check(r.startswith("Fehler") and cy() == C, "sicherung=False: Prüfung bleibt", r)
    frisch(); r = await w("immich", C.decode().replace("x:", "y:")); check(len(list((st / "backup").iterdir())) == 1, "Vorgabe: mit Kopie", r); frisch()
    t.valves.schreiben_erlaubt = False; r = await v("immich", N, [".env"]); check("abgeschaltet" in r, "Ventil schreiben_erlaubt gilt", r)
    t.valves.schreiben_erlaubt = True; (b / "stack/.env").write_bytes(b"kaputt"); r = await v("immich", N, [".env"]); check(r.startswith("Fehler") and ey() == E, "beschädigte Sicherung wird nicht eingespielt", r)
try:
    asyncio.run(main()); print(ok, "Prüfungen bestanden")
finally:
    shutil.rmtree(d, ignore_errors=True)
