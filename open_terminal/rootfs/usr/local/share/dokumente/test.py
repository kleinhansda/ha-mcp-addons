#!/usr/bin/env python3
"""Selbsttest für `dokument` (läuft beim Bau des Images): alle Beispiele in allen Formaten, dazu
Absender je Person, Stil hannesbraeu nur mit eigenem Absender, absolute Bildpfade, dass
vorhandene Dateien im Eingabeordner unberührt bleiben, und Analyse-Berichte mit R und Python."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BASIS = Path(os.environ.get("DOKUMENT_BASIS", "/usr/local/share/dokumente"))
DOKUMENT = os.environ.get("DOKUMENT_BIN", "dokument")
fehler = []


def lauf(args, eigene, cwd, **env):
    e = dict(os.environ, DOKUMENT_EIGENE=str(eigene), **env)
    return subprocess.run([sys.executable, shutil.which(DOKUMENT) or DOKUMENT, *args],
                          cwd=cwd, env=e, capture_output=True, text=True)


def soll(bed, text, r=None):
    print(("ok    " if bed else "FEHLER ") + text)
    if not bed:
        fehler.append(text)
        if r is not None:
            print(r.stdout + r.stderr)


with tempfile.TemporaryDirectory() as tmp:
    t = Path(tmp)
    leer = t / "leer"           # Person ohne eigene Absender
    eigene = t / "eigene"       # Person mit ich.yaml
    (eigene / "absender").mkdir(parents=True)
    leer.mkdir()
    shutil.copyfile(BASIS / "absender" / "beispiel.yaml", eigene / "absender" / "ich.yaml")
    (eigene / "absender" / "verein.yaml").write_text("absender:\n  name: Verein Beispiel e. V.\n  ort: 12345 Beispielort\n")

    # 1. Alle Beispiele (Absender stehen im Kopf; hannesbraeu für den Test freigegeben)
    b = t / "beispiele"
    shutil.copytree(BASIS / "beispiele", b)
    for md in sorted(b.glob("*.md")):
        r = lauf([md.name, "-f", "pdf,docx,html"], leer, b, DOKUMENT_ALLE_STILE="1")
        soll(r.returncode == 0 and all((b / f"{md.stem}.{f}").stat().st_size > 1000 for f in ("pdf", "docx", "html")),
             f"Beispiel {md.name} als PDF, Word und HTML", r)

    # 2. Absender je Person
    a = t / "arbeit"
    a.mkdir()
    (a / "brief.md").write_text("---\nart: brief\nempfaenger: [Firma, Weg 1, 12345 Ort]\nbetreff: Test\n---\n\nText.\n")
    r = lauf(["brief.md"], leer, a)
    soll(r.returncode == 1 and "ich.yaml" in r.stderr, "Brief ohne eigenen Absender bricht mit Hinweis auf ich.yaml ab", r)
    vs = t / "vorschau"
    r = lauf(["brief.md", "--vorschau"], eigene, a, VORSCHAU_ORDNER=str(vs))
    txt = subprocess.run(["pdftotext", str(a / "brief.pdf"), "-"], capture_output=True, text=True).stdout
    soll(r.returncode == 0 and "Max Mustermann" in txt, "Brief nimmt ich.yaml der Person", r)
    soll((vs / "brief_vorschau-1.png").exists() and not list(a.glob("*.png")),
         "Vorschau als PNG im Vorschau-Ordner, nicht neben dem PDF")
    r = lauf(["brief.md", "--absender", "verein"], eigene, a)
    txt = subprocess.run(["pdftotext", str(a / "brief_2.pdf"), "-"], capture_output=True, text=True).stdout
    soll(r.returncode == 0 and "Verein Beispiel" in txt, "--absender verein, vorhandenes brief.pdf bleibt (brief_2.pdf)", r)
    r = lauf(["brief.md", "-s", "hannesbraeu"], eigene, a)
    soll(r.returncode == 1 and "hannesbraeu.yaml" in r.stderr, "Stil hannesbraeu ohne eigenen Absender abgelehnt", r)
    r = lauf(["--liste"], eigene, a)
    soll(r.returncode == 0 and "hannesbraeu" not in r.stdout.split("\n")[0] and "ich, verein" in r.stdout,
         "--liste zeigt nur eigene Absender und verfügbare Stile", r)

    # 3. Bilder relativ und absolut; Dateien im Eingabeordner mit gleichem Namen bleiben unberührt
    shutil.copytree(BASIS / "beispiele" / "reise-bilder", a / "bilder")
    absolut = a / "bilder" / "abend.jpg"
    (a / "notiz.md").write_text(f"---\nart: notiz\ntitle: Bilder\n---\n\n![relativ](bilder/fluss.jpg)\n\n![absolut]({absolut})\n")
    (a / "notiz.html").write_text("ALT")
    os.mkdir(a / "notiz_files")
    r = lauf(["notiz.md", "-f", "pdf,html"], leer, a)
    bilder = subprocess.run(["pdfimages", "-list", str(a / "notiz.pdf")], capture_output=True, text=True).stdout
    soll(r.returncode == 0 and len(bilder.strip().splitlines()) >= 4, "Bilder mit relativem und absolutem Pfad im PDF", r)
    soll((a / "notiz.html").read_text() == "ALT" and (a / "notiz_2.html").exists(),
         "vorhandene notiz.html unverändert, Ausgabe als notiz_2.html")

    # 4. Analyse-Berichte: Code aus, Hausstil, Steckbrief, Querverweise; im HTML Code zum Aufklappen
    def pdftext(p):
        return subprocess.run(["pdftotext", str(p), "-"], capture_output=True, text=True).stdout

    an = t / "analyse"
    an.mkdir()
    py_da = subprocess.run([sys.executable, "-c", "import ipykernel, matplotlib, pandas"], capture_output=True).returncode == 0
    for name, sprache, code, html_code, paket in (("analyse.qmd", "R", "ggplot(", "geom_point", "ggplot2"),
                                                  ("analyse-py.qmd", "Python", "plt.subplots", "subplots", "matplotlib")):
        if sprache == "Python" and not py_da:
            print("Hinweis: Python-Analyse übersprungen (ipykernel, matplotlib oder pandas fehlen)")
            continue
        shutil.copyfile(BASIS / "beispiele" / name, an / name)
        stamm = Path(name).stem
        r = lauf([name, "-f", "pdf,docx,html"], leer, an)
        soll(r.returncode == 0 and all((an / f"{stamm}.{f}").exists() for f in ("pdf", "docx", "html")),
             f"Analyse mit {sprache} als PDF, Word und HTML", r)
        if r.returncode:
            continue
        txt = pdftext(an / f"{stamm}.pdf")
        soll(all(x in txt for x in ("Fragestellung", "Abbildung 1", "Tabelle 1", "Reproduzierbarkeit", paket)),
             f"Analyse {sprache}: Steckbrief, Abbildungs- und Tabellenverweise, Paketliste im PDF")
        soll(code not in txt and "stil." not in txt, f"Analyse {sprache}: kein Code im PDF")
        bilder = subprocess.run(["pdfimages", "-list", str(an / f"{stamm}.pdf")], capture_output=True, text=True).stdout
        soll(len(bilder.strip().splitlines()) >= 3, f"Analyse {sprache}: Diagramm im PDF")
        html = (an / f"{stamm}.html").read_text(encoding="utf-8")
        soll("<details" in html and 'class="steckbrief"' in html and html_code in html,
             f"Analyse {sprache}: HTML mit Steckbrief und aufklappbarem Code")
        import zipfile
        docx = zipfile.ZipFile(an / f"{stamm}.docx").read("word/document.xml").decode()
        soll("Steckbrief" in docx and code not in docx, f"Analyse {sprache}: Word mit Steckbrief, ohne Code")
    shutil.copyfile(BASIS / "beispiele" / "analyse.qmd", an / "hb.qmd")
    r = lauf(["hb.qmd", "-s", "hannesbraeu"], leer, an, DOKUMENT_ALLE_STILE="1")
    soll(r.returncode == 0 and "HANNESBRÄU" in pdftext(an / "hb.pdf"), "Analyse im Stil hannesbraeu", r)
    (an / "bericht.qmd").write_text("---\nart: bericht\ntitle: Code sichtbar\n---\n\n```{r}\nsumme <- 40 + 2\n```\n")
    r = lauf(["bericht.qmd"], leer, an)
    soll(r.returncode == 0 and "40 + 2" in pdftext(an / "bericht.pdf"),
         "Bericht mit R-Code bleibt unverändert (Code sichtbar, kein Hausstil-Block)", r)

if fehler:
    print(f"{len(fehler)} Fehler")
    sys.exit(1)
print("dokument: alle Tests bestanden")
