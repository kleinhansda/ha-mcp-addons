#!/usr/bin/env python3
"""Tests für unraid_image_loeschen gegen ein nachgebautes docker (lokal mit bash statt SSH).

  python3 homeassistant/openwebui/tests/test_unraid_images.py
"""
import asyncio, importlib.util, json, os, sys, tempfile
from pathlib import Path
spec = importlib.util.spec_from_file_location("u", Path(__file__).resolve().parents[1] / "unraid_tool.py")
u = importlib.util.module_from_spec(spec); spec.loader.exec_module(u)
d = Path(tempfile.mkdtemp()); u.JOB_ORDNER = str(d / "jobs")
for st in ("web", "chat", "kaputt"):
    (d / "stacks" / st).mkdir(parents=True); (d / "stacks" / st / "docker-compose.yml").write_text("x")
sid = lambda k: "sha256:" + k * 64
IMG = {sid("a"): (["app:neu"], ["app@sha256:1"]), sid("b"): ([], ["app@sha256:2"]), sid("c"): (["chat:1"], ["chat@sha256:3"]),
       sid("d"): (["eigen:1"], []), sid("e"): (["x:1", "x:2"], ["x@sha256:4"]), sid("f"): (["alt:1"], ["alt@sha256:5"])}
(d / "docker").write_text(f"#!{sys.executable}\n" + f"D={str(d)!r}\n" + '''
import json, os, sys
a = sys.argv[1:]; f = D + "/img.json"; img = json.load(open(f))
def finde(r): return [i for i, (t, g) in img.items() if r in t or i.startswith(r) or i[7:].startswith(r)]
if a[0] == "info": sys.exit(0)
if a[0] == "ps": print("c1\\nc2"); sys.exit(0)
if a[0] == "inspect": print("sha256:" + "a"*64 + "|/web|running\\nsha256:" + "f"*64 + "|/alt|exited"); sys.exit(0)
if a[0] == "system": print(f"Images: {len(img)}GB, davon frei machbar 1GB"); sys.exit(0)
if a[0] == "compose":
    n = os.path.basename(os.getcwd())
    if n == "kaputt": sys.exit(1)
    print({"web": "app:neu", "chat": "chat:1"}[n]); sys.exit(0)
if a[:2] == ["image", "inspect"]:
    x = finde(a[-1])
    if len(x) != 1: print("Error: No such image"); sys.exit(1)
    t, g = img[x[0]]
    print(x[0] if a[3] == "{{.Id}}" else f"{x[0]}|{json.dumps(t)}|{json.dumps(g)}|1500000000|2026-10-01T00:00:00Z"); sys.exit(0)
if a[:2] == ["image", "rm"]:
    open(D + "/rm", "a").write(" ".join(a[2:]) + "\\n")
    if os.path.exists(D + "/weigert"): print("conflict: image is being used"); sys.exit(1)
    del img[a[2]]; json.dump(img, open(f, "w")); print("Deleted"); sys.exit(0)
sys.exit(9)
''')
(d / "docker").chmod(0o755); os.environ["PATH"] = f"{d}:{os.environ['PATH']}"
class R:
    def __init__(s, rc, out): s.exit_status, s.stdout, s.stderr = rc, out, ""
class Conn:
    async def run(s, cmd, input=None, check=False):
        p = await asyncio.create_subprocess_exec("bash", "-c", cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        o, _ = await p.communicate(); return R(p.returncode, o.decode())
    async def __aenter__(s): return s
    async def __aexit__(s, *a): pass
def neu():
    (d / "img.json").write_text(json.dumps(IMG)); (d / "rm").unlink(missing_ok=True); (d / "weigert").unlink(missing_ok=True)
rm = lambda: (d / "rm").read_text().split() if (d / "rm").exists() else []
ok = 0
def check(b, w, r=""):
    global ok
    assert b, f"{w}\n-> {r}"; ok += 1; print("ok  ", w)
async def main():
    t = u.Tools(); t.valves.stacks_ordner = str(d / "stacks"); t.valves.warten = 5; t.valves.timeout = 30
    async def verb(): return Conn()
    t._verbinden = verb
    neu(); r = await t.unraid_image_loeschen(["b" * 12])
    check("nichts gelöscht" in r and "kann gelöscht werden" in r and "1.50 GB" in r and not rm(), "ohne Bestätigung: nur Prüfung", r)
    check("kaputt" in r, "nicht auswertbarer Stack wird genannt", r)
    r = await t.unraid_image_loeschen(["b" * 12], True); check("GELÖSCHT" in r and rm() == [sid("b")] and "Vorher Images: 6GB" in r and "Nachher Images: 5GB" in r, "unbenutztes Image gelöscht, ohne -f", r)
    for i, w, g in (("app:neu", "laufender Container", "Container web"), ("alt:1", "gestoppter Container", "Container alt (exited)"), ("c" * 12, "Stack ohne Container", "Stack chat"),
                    ("eigen:1", "selbst gebaut", "selbst gebaut"), ("x:1", "mehrere Namen", "mehrere Namen"), ("gibtsnicht", "unbekannt", "nicht vorhanden")):
        neu(); r = await t.unraid_image_loeschen([i], True); check(g in r and not rm(), f"bleibt: {w}", r)
    neu(); r = await t.unraid_image_loeschen(["b" * 12, sid("b"), "app:neu"], True); check(rm() == [sid("b")] and "BLEIBT" in r, "gemischte Liste: nur das freie, einmal", r)
    neu(); (d / "weigert").touch(); r = await t.unraid_image_loeschen(["b" * 12], True); check("nicht gelöscht: conflict" in r, "Docker weigert sich: gemeldet", r)
    neu()
    for i in ("-f", "a; rm -rf /", "$(id)", ""): check((await t.unraid_image_loeschen([i], True)).startswith("Fehler") and not rm(), f"abgelehnt: {i!r}")
    t.valves.images_loeschen = False; check("abgeschaltet" in await t.unraid_image_loeschen(["b" * 12], True) and not rm(), "Ventil aus")
    check("unraid_image_loeschen" in await t.unraid_docker("image rm x"), "unraid_docker verweist auf das Werkzeug")
asyncio.run(main()); print(ok, "Prüfungen bestanden")
