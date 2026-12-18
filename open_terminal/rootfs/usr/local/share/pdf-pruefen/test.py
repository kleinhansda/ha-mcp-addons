"""Selbsttest für pdf-pruefen (beim Bau des Images): kleine PDFs von Hand schreiben, Prüfung laufen lassen.

Nachgestellt ist ein Unterschriftsblock wie bei dokument art: vertrag: Linie, „Ort, Datum“, Unterschrift
als Bild, Linie, Rolle. Geprüft wird, dass ein Datum auf dem Etikett „Ort, Datum“ und eine Linie durch
Text als FEHLER erkannt werden, das richtig gesetzte Datum nicht, und dass --vorher ein verschobenes Bild
und neuen Text meldet und Ausschnitte rendert.

Aufruf: python3 test.py <ordner>
"""
import subprocess
import sys
import zlib
from pathlib import Path

MM = 72 / 25.4
H = 297 * MM


def pdf(pfad: Path, texte, linien, bilder):
    """texte: (x_mm, y_mm_oben, größe, text); linien: (x0, x1, y) mm; bilder: (x, y_oben, b, h) mm."""
    s = []
    for x0, x1, y in linien:
        s.append(f"0.5 w {x0*MM:.2f} {H - y*MM:.2f} m {x1*MM:.2f} {H - y*MM:.2f} l S")
    for x, y, b, h in bilder:
        s.append(f"q {b*MM:.2f} 0 0 {h*MM:.2f} {x*MM:.2f} {H - (y + h)*MM:.2f} cm /Im1 Do Q")
    for x, y, g, t in texte:
        t = t.replace("(", r"\(").replace(")", r"\)")
        s.append(f"BT /F1 {g} Tf {x*MM:.2f} {H - y*MM - g*0.8:.2f} Td ({t}) Tj ET")
    inhalt = "\n".join(s).encode("latin-1")
    pixel = zlib.compress(bytes([40, 40, 40]) * 4)
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.28 {H:.2f}] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> /XObject << /Im1 6 0 R >> >> >>".encode(),
        b"<< /Length %d >>\nstream\n" % len(inhalt) + inhalt + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /XObject /Subtype /Image /Width 2 /Height 2 /ColorSpace /DeviceRGB /BitsPerComponent 8 "
        b"/Filter /FlateDecode /Length %d >>\nstream\n" % len(pixel) + pixel + b"\nendstream",
    ]
    aus = bytearray(b"%PDF-1.4\n")
    lagen = []
    for i, o in enumerate(objs, 1):
        lagen.append(len(aus))
        aus += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(aus)
    aus += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for l in lagen:
        aus += b"%010d 00000 n \n" % l
    aus += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    pfad.write_bytes(bytes(aus))


def lauf(*args):
    r = subprocess.run([sys.executable, "/usr/local/bin/pdf-pruefen", *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    o = Path(sys.argv[1])
    o.mkdir(parents=True, exist_ok=True)
    text = [(25, 40, 10, "Diese Vereinbarung steht unter der Bedingung.")]
    block = [(25, 185, 85)]                       # Linie über der Unterschrift
    etikett = [(27, 87, 9, "Ort, Datum")]
    unterschrift = [(27, 92, 45, 12)]
    unten = [(25, 185, 110)]
    rolle = [(27, 112, 9, "Vormieter")]
    pdf(o / "v0.pdf", text + etikett + rolle, block + unten, unterschrift)
    pdf(o / "falsch.pdf", text + etikett + [(27, 87, 11, "Niedernhausen, 17.12.2026")] + rolle, block + unten, unterschrift)
    pdf(o / "richtig.pdf", text + etikett + [(27, 79, 11, "Niedernhausen, 17.12.2026")] + rolle, block + unten, unterschrift)
    pdf(o / "verschoben.pdf", text + etikett + rolle, block + unten, [(27, 70, 45, 12)])
    pdf(o / "linie.pdf", text + etikett + rolle, block + unten + [(25, 145, 41.8)], unterschrift)

    fehler = []
    def soll(bed, name, aus):
        print(("ok   " if bed else "FEHL ") + name)
        if not bed:
            fehler.append(name)
            print(aus)

    rc, aus = lauf(o / "v0.pdf", "-o", o / "a0")
    soll(rc == 0 and "OK:" in aus, "Vorlage ohne Befund", aus)
    rc, aus = lauf(o / "falsch.pdf", "-o", o / "a1")
    soll(rc == 1 and "Text auf Text" in aus and "Ort," in aus and list((o / "a1").glob("fund_*.png")),
         "Datum auf „Ort, Datum“: FEHLER mit Ausschnitt", aus)
    rc, aus = lauf(o / "richtig.pdf", "--vorher", o / "v0.pdf", "-o", o / "a2")
    soll(rc == 0 and "Text neu: „Niedernhausen, 17.12.2026“" in aus and list((o / "a2").glob("aenderung_*.png")),
         "Datum über der Linie: kein Fehler, Änderung mit Vorher/Nachher", aus)
    rc, aus = lauf(o / "verschoben.pdf", "--vorher", o / "v0.pdf", "-o", o / "a3")
    soll("Bild neu oder verschoben" in aus and "Text neu" not in aus, "verschobene Unterschrift statt neuem Datum erkannt", aus)
    rc, aus = lauf(o / "linie.pdf", "-o", o / "a4")
    soll(rc == 1 and "Linie durch Text" in aus, "Linie durch Text: FEHLER", aus)
    rc, aus = lauf(o / "v0.pdf", "--ausschnitt", "1:20,80,170,40", "-o", o / "a5")
    soll(rc == 0 and (o / "a5" / "ausschnitt_01_s1.png").is_file(), "Ausschnitt in mm", aus)
    rc, aus = lauf(o / "v0.pdf", "--vorher", o / "v0.pdf", "-o", o / "a6")
    soll("ÄNDERUNG: keine" in aus, "gleiche Fassung: keine Änderung", aus)
    if fehler:
        sys.exit(f"pdf-pruefen Selbsttest: {len(fehler)} Fehler")
    print("pdf-pruefen Selbsttest bestanden")


if __name__ == "__main__":
    main()
