#!/usr/bin/env python3
"""Tests für Status, Protokoll, Array und Docker-Dienst des Unraid-Werkzeugs. Statt SSH läuft alles lokal mit
bash gegen nachgebaute Zustandsdateien, emcmd, rc.docker und docker.

  python3 homeassistant/openwebui/tests/test_unraid_array.py
"""
import asyncio, importlib.util, os, tempfile
from pathlib import Path
spec = importlib.util.spec_from_file_location("u", Path(__file__).resolve().parents[1] / "unraid_tool.py")
u = importlib.util.module_from_spec(spec); spec.loader.exec_module(u)
d = Path(tempfile.mkdtemp())
u.JOB_ORDNER, u.VAR_INI, u.DISKS_INI, u.DOCKER_CFG = str(d / "jobs"), str(d / "var.ini"), str(d / "disks.ini"), str(d / "docker.cfg")
u.SYSLOG, u.EMCMD, u.RC_DOCKER, u.DOCKER_PAUSE = str(d / "syslog"), str(d / "emcmd"), str(d / "rc.docker"), 0.1
def skript(n, t): (d / n).write_text("#!/bin/bash\n" + t); (d / n).chmod(0o755)
skript("docker", f"[ -e {d}/docker.an ]\n")
skript("rc.docker", f"echo rc $1 >> {d}/befehle\ncase $1 in start|restart) [ -e {d}/kein_image ] && {{ echo 'No image mounted'; exit 0; }}; touch {d}/docker.an;; stop) rm -f {d}/docker.an;; esac\n")
skript("emcmd", f"""echo em $1 >> {d}/befehle
st() {{ sed -i "s/^fsState=.*/fsState=\\"$1\\"/" {d}/var.ini; }}
md=$(sed -n 's/^mdState="\\(.*\\)"/\\1/p' {d}/var.ini)
[[ $1 == "startState=$md&"* ]] || {{ echo "emhttpd: stale configuration" >> {d}/syslog; exit 0; }}
case ${{1#*&}} in
cmdStart=Start) st Starting; (sleep 1.5; if [ -e {d}/scheitert ]; then st Stopped; else st Started; touch {d}/docker.an; fi) >/dev/null 2>&1 & ;;
cmdStop=Stop) st Stopping; (sleep 1.5; st Stopped; rm -f {d}/docker.an) >/dev/null 2>&1 & ;;
esac
""")
os.environ["PATH"] = f"{d}:{os.environ['PATH']}"
class R:
    def __init__(s, rc, out): s.exit_status, s.stdout, s.stderr = rc, out, ""
class Conn:
    async def run(s, cmd, input=None, check=False):
        p = await asyncio.create_subprocess_exec("bash", "-c", cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        o, _ = await p.communicate(); return R(p.returncode, o.decode())
    async def __aenter__(s): return s
    async def __aexit__(s, *a): pass
VAR = dict(NAME="Test", version="7.3.2", csrf_token="GEHEIM0123456789ABCDEF", fsState="Stopped", mdState="STOPPED", configValid="yes",
           sbClean="yes", mdResyncAction="check P", mdResync="0", mdResyncPos="0", mdResyncSize="100", startArray="no")
DISKS = dict(parity="DISK_OK", parity2="DISK_NP_DSBL", disk1="DISK_OK", disk2="DISK_NP", ssds="DISK_OK")
def lage(docker=False, disks=None, state="", **v):
    for f in ("befehle", "docker.an", "scheitert", "kein_image"): (d / f).unlink(missing_ok=True)
    (d / "var.ini").write_text("".join(f'{k}="{w}"\n' for k, w in {**VAR, **v}.items()))
    (d / "disks.ini").write_text("".join(f'["{n}"]\nname="{n}"\nstatus="{s}"\ntemp="*"\nnumErrors="0"\nstate="{state if n == "ssds" else ""}"\n' for n, s in {**DISKS, **(disks or {})}.items()))
    (d / "docker.cfg").write_text('DOCKER_ENABLED="yes"\n')
    if docker: (d / "docker.an").touch()
befehle = lambda: (d / "befehle").read_text().split("\n")[:-1] if (d / "befehle").exists() else []
ok = 0
def check(b, w, r=""):
    global ok
    assert b, f"{w}\n-> {r}"; ok += 1; print("ok  ", w)
async def main():
    t = u.Tools(); t.valves.warten = 8; t.valves.timeout = 30
    async def verb(): return Conn()
    t._verbinden = verb
    (d / "syslog").write_text("a emhttpd: start\nb kernel: password=supergeheim99\nc Emhttpd: stop\n")
    lage(); r = await t.unraid_server_status()
    check("Array: Stopped" in r and 'möglich mit unraid_array("start")' in r and "läuft nicht" in r, "Status gestoppt, Start möglich", r)
    check("GEHEIM" not in r and "disk2" not in r and "parity2" not in r, "Status ohne csrf_token und leere Plätze", r)
    r = await t.unraid_array("start"); check(r.startswith("Array gestartet.") and "Docker läuft." in r and befehle() == ["em startState=STOPPED&cmdStart=Start"], "Array starten", r)
    r = await t.unraid_array("start"); check("Nichts zu tun" in r and len(befehle()) == 1, "läuft schon: kein zweiter Befehl", r)
    for w, kw in {"fehlende Platte": dict(disks={"disk1": "DISK_NP_MISSING"}, mdState="DISABLE_DISK"), "deaktivierte Platte": dict(disks={"disk1": "DISK_DSBL"}),
                  "fehlende emulierte Platte": dict(disks={"disk1": "DISK_NP_DSBL"}), "neue Platte": dict(mdResyncAction="clear"), "Wiederherstellung": dict(mdResyncAction="recon D1"),
                  "neues Array": dict(mdState="NEW_ARRAY"), "fehlende Pool-Platte": dict(disks={"ssds": "DISK_NP_MISSING"}), "Lizenz": dict(configValid="error"),
                  "Pool-Fehler": dict(state="ERROR: too many missing")}.items():
        lage(**kw); r = await t.unraid_array("start")
        check(r.startswith("Fehler: Nicht gestartet") and not befehle(), f"kein Start: {w}", r)
        check("NICHT gefahrlos" in await t.unraid_server_status(), f"Status warnt: {w}")
    lage(sbClean="no"); r = await t.unraid_array("start"); check("gestartet" in r and "Paritätscheck" in r, "unsauber heruntergefahren: Hinweis", r)
    lage(); (d / "scheitert").touch(); r = await t.unraid_array("start"); check(r.startswith("Fehler: Array ist weiter") and "emhttpd: start" in r, "Start scheitert: Protokoll dabei", r)
    lage(fsState="Starting"); r = await t.unraid_array("start"); check("gerade im Zustand Starting" in r and not befehle(), "Übergang: nichts auslösen", r)
    lage(True, fsState="Started", mdState="STARTED"); r = await t.unraid_array("stop"); check("nicht freigegeben" in r and not befehle(), "Stoppen ab Werk gesperrt", r)
    t.valves.dienst_aktionen += ",array_stop,docker_stop"
    lage(True, fsState="Started", mdState="STARTED", mdResyncPos="50", mdResync="100"); r = await t.unraid_array("stop"); check("Nicht gestoppt" in r and not befehle(), "kein Stopp bei Paritätscheck", r)
    check("check P bei 50 %" in await t.unraid_server_status(), "Status zeigt Paritätscheck")
    lage(True, fsState="Started", mdState="STARTED"); r = await t.unraid_array("stop"); check(r.startswith("Array gestoppt"), "Stoppen nach Freigabe", r)
    lage(); r = await t.unraid_docker_dienst("start"); check("braucht das Array" in r and not befehle(), "Docker ohne Array abgelehnt", r)
    lage(fsState="Started", mdState="STARTED"); r = await t.unraid_docker_dienst("start"); check(r.startswith("Docker läuft") and befehle() == ["rc start"], "Docker starten", r)
    r = await t.unraid_docker_dienst("start"); check("läuft schon" in r and len(befehle()) == 1, "Docker läuft schon", r)
    r = await t.unraid_docker_dienst("restart"); check("neu gestartet" in r, "Docker neu starten", r)
    r = await t.unraid_docker_dienst("stop"); check("gestoppt" in r, "Docker stoppen nach Freigabe", r)
    lage(fsState="Started", mdState="STARTED"); (d / "kein_image").touch(); r = await t.unraid_docker_dienst("start"); check(r.startswith("Fehler: Docker läuft nicht") and "No image" in r, "Docker startet nicht: Grund", r)
    lage(fsState="Started", mdState="STARTED"); (d / "docker.cfg").write_text('DOCKER_ENABLED="no"\n'); r = await t.unraid_docker_dienst("start"); check("abgeschaltet" in r and not befehle(), "Docker abgeschaltet", r)
    r = await t.unraid_syslog(50, "emhttpd"); check(r.count("\n") == 1 and "stop" in r, "Protokoll gefiltert", r)
    r = await t.unraid_syslog(); check("supergeheim99" not in r, "Protokoll bereinigt", r)
    r = await t.unraid_syslog(5, "x'; touch " + str(d / "boese") + " #"); check(not (d / "boese").exists() and "Keine" in r, "Suchtext wird nicht ausgeführt", r)
asyncio.run(main()); print(ok, "Prüfungen bestanden")
