#!/usr/bin/env python3
"""Tests für unraid_stack_sichern: echtes PostgreSQL, nachgebautes docker (lokal mit bash statt SSH).

  python3 homeassistant/openwebui/tests/test_unraid_sichern.py
"""
import asyncio, glob, importlib.util, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
spec = importlib.util.spec_from_file_location("u", Path(__file__).resolve().parents[1] / "unraid_tool.py")
u = importlib.util.module_from_spec(spec); spec.loader.exec_module(u)
d = Path(tempfile.mkdtemp()); d.chmod(0o755); u.JOB_ORDNER = str(d / "jobs")
PG = sorted(glob.glob("/usr/lib/postgresql/*/bin"))[-1]
als = ["runuser", "-u", "postgres", "--"] if os.geteuid() == 0 else []
pgd = d / "pg"; pgd.mkdir()
if als: shutil.chown(pgd, "postgres")
def lauf(*a): subprocess.run([*als, *map(str, a)], check=True, stdout=subprocess.DEVNULL, cwd="/tmp")
lauf(f"{PG}/initdb", "-D", pgd / "data", "-U", "chef", "-A", "trust")
lauf(f"{PG}/pg_ctl", "-D", pgd / "data", "-w", "-l", pgd / "log", "-o", f"-c listen_addresses='' -k {pgd}", "start")
def sql(q, db="template1"): return subprocess.run([f"{PG}/psql", "-h", str(pgd), "-U", "chef", "-d", db, "-XAtc", q], check=True, capture_output=True, text=True).stdout.strip()
sql("create database fotos"); sql("create table bild(id int, name text); insert into bild select g, 'Müller '||g from generate_series(1,5000) g; create table leer(x int)", "fotos")
# Programme „im Container“: die echten, aber mit dem Socket des Testservers
for ort, namen in (("db", ("psql", "pg_dump", "pg_dumpall", "pg_isready")), ("app", ("pg_dump", "pg_isready"))):
    (d / ort).mkdir()
    for n in namen:
        sock = pgd if ort == "db" else d / "keinserver"
        (d / ort / n).write_text(f'#!/bin/sh\nif [ {n} = pg_dump ] && [ -e {d}/halb ]; then {PG}/{n} -h {sock} "$@" | head -c 900; exit 0; fi\n'
                                 f'if [ {n} = pg_dump ] && [ -e {d}/kaputt ]; then echo Fehler >&2; exit 1; fi\nexec {PG}/{n} -h {sock} "$@"\n'); (d / ort / n).chmod(0o755)
(d / "maria").mkdir(); (d / "maria" / "mariadbd").write_text("#!/bin/sh\n"); (d / "maria" / "mariadbd").chmod(0o755)
(d / "bin").mkdir()
(d / "bin" / "docker").write_text(f"#!{sys.executable}\nD={str(d)!r}\n" + '''
import json, os, sys
a = sys.argv[1:]; c = json.load(open(D + "/container.json"))
if a[0] == "ps":
    p = a[-1].split("project=")[1]; print("\\n".join(k for k, v in c.items() if v["stack"] == p)); sys.exit(0)
if a[0] == "inspect":
    f = a[2]
    for k in a[3:]:
        v = c[k]; r = "true" if v["an"] else "false"
        print(f.replace("{{.Name}}", "/" + k).replace("{{.Config.Image}}", v["img"]).replace("{{.Image}}", "sha256:" + "a" * 64).replace("{{.State.Running}}", r).replace("{{.State.Status}}", "running" if v["an"] else "exited"))
    sys.exit(0)
if a[0] == "exec":
    env = {"PATH": "", "POSTGRES_USER": "chef", "PGHOST": "woanders"}; a = a[1:]
    if a[0] == "-e": k, _, w = a[1].partition("="); env[k] = w; a = a[2:]
    env["PATH"] = D + "/" + c[a[0]]["art"] + ":/nichts"
    os.execve("/bin/sh", ["sh", *a[2:]], env)
sys.exit(9)
''')
(d / "bin" / "docker").chmod(0o755); os.environ["PATH"] = f"{d / 'bin'}:{os.environ['PATH']}"
st = d / "stacks" / "immich"; st.mkdir(parents=True); ziel = d / "backups"
GEHEIM = "SehrGeheim-äß-4711"
(st / "docker-compose.yml").write_text("services: {}\n"); (st / u.OVERRIDE).write_text("services: {}\r\n# ohne Zeilenende"); (st / ".env").write_text(f"DB_PASSWORD={GEHEIM}\n"); (st / ".entwurf.yml").write_text("x")
(d / "stacks" / "nurdatei").mkdir(); (d / "stacks" / "nurdatei" / "docker-compose.yml").write_text("x")
C = {"immich_postgres": dict(stack="immich", img="ghcr.io/immich-app/postgres:14", an=True, art="db"), "immich_server": dict(stack="immich", img="immich-server:v3", an=True, art="app"),
     "fremd_db": dict(stack="anderer", img="postgres:16", an=True, art="db"), "web": dict(stack="nurdatei", img="nginx", an=True, art="app")}
def cont(**k): (d / "container.json").write_text(json.dumps({**C, **k}))
class R:
    def __init__(s, rc, out): s.exit_status, s.stdout, s.stderr = rc, out, ""
class Conn:
    async def run(s, cmd, input=None, check=False):
        p = await asyncio.create_subprocess_exec("bash", "-c", cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        o, _ = await p.communicate(); return R(p.returncode, o.decode())
    async def __aenter__(s): return s
    async def __aexit__(s, *a): pass
ok = 0
def check(b, w, r=""):
    global ok
    assert b, f"{w}\n-> {r}"; ok += 1; print("ok  ", w)
def leeren(): shutil.rmtree(ziel, ignore_errors=True); ziel.mkdir()
def fertig(): return [p for p in ziel.iterdir() if not p.name.endswith(".unvollstaendig")]
async def main():
    t = u.Tools(); t.valves.stacks_ordner = str(d / "stacks"); t.valves.warten = 30; t.valves.sicherungs_ordner = str(ziel)
    async def verb(): return Conn()
    t._verbinden = verb; s = t.unraid_stack_sichern; cont()
    r = await s("immich"); check("gibt es nicht" in r and not ziel.exists(), "Zielordner fehlt: nichts angelegt", r)
    leeren(); r = await s("immich", "pre-v4.0.1"); f = fertig()
    check(len(f) == 1 and f[0].name.startswith("immich-pre-v4.0.1-") and "VOLLSTÄNDIG" in r and not r.startswith("Fehler"), "vollständige Sicherung", r)
    f = f[0]; check(all((f / "stack" / n).read_bytes() == (st / n).read_bytes() for n in ("docker-compose.yml", u.OVERRIDE, ".env")) and not (f / "stack/.entwurf.yml").exists(), "Compose, Override und .env bytegenau")
    check(GEHEIM not in r, "Ausgabe ohne Passwort", r)
    check(sorted(p.name for p in f.glob("*.sql.gz")) == ["immich_postgres.fotos.sql.gz", "immich_postgres.postgres.sql.gz"], "nur Datenbanken dieses Stacks, Programm-Container übergangen", r)
    check("fotos: " in r and "2 Tabellen" in r, "Tabellen gezählt", r)
    check("immich-server:v3" in (f / "images.txt").read_text() and f.stat().st_mode & 0o77 == 0, "Versionen notiert, Ordner nur für den Besitzer")
    check(subprocess.run(["sha256sum", "-c", "--quiet", "SHA256SUMS"], cwd=f).returncode == 0, "Prüfsummen stimmen")
    sql("create database zurueck"); subprocess.run(f"gzip -dc {f}/immich_postgres.fotos.sql.gz | {PG}/psql -q -h {pgd} -U chef -d zurueck -v ON_ERROR_STOP=1 >/dev/null", shell=True, check=True)
    q = "select count(*), md5(string_agg(id||name, ',' order by id)) from bild"; check(sql(q, "zurueck") == sql(q, "fotos") and sql(q, "fotos").startswith("5000|"), "Dump lässt sich einspielen, Daten gleich"); sql("drop database zurueck")
    for m, w, g in (("kaputt", "pg_dump scheitert", "pg_dump fehlgeschlagen"), ("halb", "abgeschnittener Dump trotz Exit 0", "ohne Abschlusszeile")):
        leeren(); (d / m).touch(); r = await s("immich"); (d / m).unlink(); check(r.startswith("Fehler") and g in r and not fertig(), w, r)
    leeren(); cont(immich_postgres={**C["immich_postgres"], "an": False}); r = await s("immich"); check(r.startswith("Fehler") and "läuft nicht" in r and not fertig(), "Datenbank gestoppt: Fehler statt Lücke", r)
    leeren(); cont(immich_m=dict(stack="immich", img="mariadb", an=True, art="maria")); r = await s("immich"); check(r.startswith("Fehler") and "MariaDB" in r and not fertig(), "MariaDB: Fehler statt Lücke", r)
    leeren(); cont(immich_postgres={**C["immich_postgres"], "stack": "x"}, immich_server={**C["immich_server"], "stack": "x"}); r = await s("immich"); check("keine Container" in r and not fertig(), "keine Container: Fehler", r)
    leeren(); cont(); r = await s("nurdatei"); check("kein PostgreSQL" in r and len(fertig()) == 1, "Stack ohne Datenbank", r)
    leeren()
    for n, z in (("gibtsnicht", ""), ("../immich", ""), ("immich", "a/b"), ("immich", "../x"), ("immich", "$(id)"), ("immich", "a..b")):
        r = await s(n, z); check(r.startswith("Fehler") and not fertig(), f"abgelehnt: {n!r} {z!r}", r)
    t.valves.sichern_erlaubt = False; check("abgeschaltet" in await s("immich") and not list(ziel.iterdir()), "Ventil aus")
    # Override muss bei compose-Aktionen dabei sein (docker compose config braucht keinen Dienst)
    echt = shutil.which("docker", path=":".join(p for p in os.environ["PATH"].split(":") if p != str(d / "bin")))
    if echt and subprocess.run([echt, "compose", "version"], capture_output=True).returncode == 0:
        (st / "docker-compose.yml").write_text("services:\n  a:\n    image: x:1\n"); (st / u.OVERRIDE).write_text("services:\n  a:\n    volumes: ['/mnt/user/fotos:/data']\n")
        b = t._compose("immich", str(st)).replace("docker compose", f"{echt} compose") + "config"
        o = subprocess.run(["bash", "-c", b], capture_output=True, text=True); check("/mnt/user/fotos" in o.stdout, "Override wird angewendet", o.stdout + o.stderr)
        (st / u.OVERRIDE).unlink(); o = subprocess.run(["bash", "-c", b], capture_output=True, text=True); check(o.returncode == 0 and "x:1" in o.stdout, "ohne Override wie bisher", o.stderr)
try:
    asyncio.run(main()); print(ok, "Prüfungen bestanden")
finally:
    lauf(f"{PG}/pg_ctl", "-D", pgd / "data", "-m", "immediate", "stop"); shutil.rmtree(d, ignore_errors=True)
