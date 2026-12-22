"""Hausstil für Analyse-Berichte (dokument, Art analyse) mit Python. dokument führt die Datei vor
dem ersten Python-Block aus; vorher setzt es DOKUMENT_STIL ("persoenlich" oder "hannesbraeu").
Von Hand: DOKUMENT_STIL = "persoenlich"; exec(open("/usr/local/share/dokumente/analyse/stil.py").read())
Stellt bereit: dokument_farben, tabelle(), zahl(), prozent(), deutsche_achsen(ax), sitzungsinfo()."""
import platform as _platform
import sys as _sys

try:
    DOKUMENT_STIL
except NameError:
    DOKUMENT_STIL = "persoenlich"

_STILE = {
    "persoenlich": dict(
        schrift="IBM Plex Sans", text="#161616", leise="#525252", linie="#c6c6c6", akzent="#0f62fe",
        farben=["#0f62fe", "#9f1853", "#198038", "#8a3800", "#6929c4", "#005d5d", "#b28600", "#fa4d56"],
    ),
    "hannesbraeu": dict(
        schrift="Nunito Sans", text="#333333", leise="#555555", linie="#cccccc", akzent="#000000",
        farben=["#000000", "#7a7a7a", "#b5b5b5", "#3d3d3d", "#9c9c9c", "#d4d4d4"],
    ),
}
_ds = _STILE.get(DOKUMENT_STIL, _STILE["persoenlich"])
dokument_farben = _ds["farben"]


def zahl(x, stellen=1):
    """1234.5 -> '1.234,5'"""
    if x is None or x != x:
        return "–"
    s = f"{x:,.{stellen}f}"
    return s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def prozent(x, stellen=0):
    return f"{zahl(100 * x, stellen)} %"


try:
    import matplotlib as _mpl
    from cycler import cycler as _cycler

    _mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": [_ds["schrift"], "DejaVu Sans"],
        "font.size": 9.5,
        "text.color": _ds["text"],
        "axes.labelcolor": _ds["leise"],
        "axes.edgecolor": _ds["text"],
        "axes.linewidth": 0.6,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": _ds["linie"],
        "grid.linewidth": 0.5,
        "axes.titlelocation": "left",
        "axes.titleweight": "bold",
        "axes.titlesize": 10.5,
        "axes.prop_cycle": _cycler(color=dokument_farben),
        "xtick.color": _ds["leise"],
        "ytick.color": _ds["leise"],
        "ytick.left": False,
        "legend.frameon": False,
        "figure.facecolor": "white",
        "axes.formatter.use_locale": False,
        "axes.unicode_minus": True,
    })
    import matplotlib.ticker as _ticker

    def deutsche_achsen(ax, x=True, y=True, stellen=None):
        """Achsenbeschriftung mit Dezimalkomma und Tausenderpunkt (nicht für Datumsachsen)."""
        def f(w, _pos=None):
            n = stellen if stellen is not None else (0 if float(w).is_integer() else 1)
            return zahl(w, n)
        if x:
            ax.xaxis.set_major_formatter(_ticker.FuncFormatter(f))
        if y:
            ax.yaxis.set_major_formatter(_ticker.FuncFormatter(f))
        return ax

    _mpl.rcParams["axes.formatter.useoffset"] = False
except ImportError:
    pass


class _Markdown:
    def __init__(self, text):
        self.text = text

    def _repr_markdown_(self):
        return self.text

    def __repr__(self):
        return self.text


def tabelle(df, stellen=1, spalten=None):
    """pandas-DataFrame (oder Liste von dicts) als Markdown-Tabelle im Hausstil: Zahlen deutsch,
    Zahlenspalten rechtsbündig. Beschriftung über #| label: tbl-… und #| tbl-cap: …"""
    try:
        import pandas as pd
        df = pd.DataFrame(df)
    except ImportError:
        raise RuntimeError("tabelle() braucht pandas")
    if spalten:
        df.columns = spalten
    zahlen = [pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c]) for c in df.columns]
    zeilen = ["| " + " | ".join(str(c) for c in df.columns) + " |",
              "|" + "|".join("--:" if z else ":--" for z in zahlen) + "|"]
    for _, r in df.iterrows():
        werte = []
        for c, z in zip(df.columns, zahlen):
            v = r[c]
            if z:
                ganz = df[c].dropna().apply(lambda w: float(w).is_integer()).all()
                werte.append(zahl(v, 0 if ganz else stellen))
            else:
                werte.append("–" if v is None or v != v else str(v).replace("|", "\\|"))
        zeilen.append("| " + " | ".join(werte) + " |")
    return _Markdown("\n".join(zeilen))


def sitzungsinfo(alle=False):
    """Python-Version und die importierten Pakete (import …) mit Version als Tabelle für den Anhang;
    alle=True listet alle geladenen Pakete."""
    from importlib import metadata
    import types
    if alle:
        namen = {m.split(".")[0] for m in _sys.modules if not m.startswith("_")}
    else:
        eigene = [v for k, v in globals().items()
                  if not k.startswith("_") and k not in ("In", "Out", "get_ipython", "exit", "quit")]
        namen = {getattr(v, "__name__", "").split(".")[0] for v in eigene if isinstance(v, types.ModuleType)}
        namen |= {getattr(v, "__module__", "").split(".")[0] for v in eigene
                  if callable(v) and getattr(v, "__module__", None) not in (None, "__main__", "builtins")}
        namen -= {"IPython", "ipykernel"}
    zuordnung = metadata.packages_distributions()
    zeilen, gesehen = [("Python", _platform.python_version())], set()
    for n in sorted(x for x in namen if x and not x.startswith("_")):
        for dist in zuordnung.get(n, [n]):
            if dist in gesehen:
                continue
            try:
                zeilen.append((dist, metadata.version(dist)))
                gesehen.add(dist)
            except metadata.PackageNotFoundError:
                pass
    text = "| Paket | Version |\n|:--|:--|\n" + "\n".join(f"| {a} | {b} |" for a, b in zeilen)
    return _Markdown(text)
