/* Karte für die Integration Etikett. Ohne Build-Schritt. */

const heute = () =>
  new Date().toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" });

const zeilen = (...teile) => teile.map((t) => (t || "").trim()).filter(Boolean).join("\n");

const VORLAGEN = {
  frei: {
    name: "Frei",
    icon: "mdi:format-text",
    felder: [{ id: "text", name: "Text", mehrzeilig: true }],
    text: (w) => w.text || "",
  },
  gefriergut: {
    name: "Gefriergut",
    icon: "mdi:snowflake",
    felder: [
      { id: "inhalt", name: "Inhalt", hinweis: "z. B. Gulasch" },
      { id: "menge", name: "Menge (optional)", hinweis: "z. B. 2 Portionen" },
    ],
    text: (w) => (w.inhalt || "").trim() && zeilen(w.inhalt, [w.menge?.trim(), heute()].filter(Boolean).join(" · ")),
  },
  kabel: {
    name: "Kabel",
    icon: "mdi:cable-data",
    felder: [
      { id: "von", name: "Gerät", hinweis: "z. B. Router" },
      { id: "nach", name: "Ziel (optional)", hinweis: "z. B. Port 4" },
    ],
    text: (w) => [w.von, w.nach].map((t) => (t || "").trim()).filter(Boolean).join(" → "),
  },
  kiste: {
    name: "Kiste",
    icon: "mdi:package-variant-closed",
    felder: [
      { id: "titel", name: "Kiste", hinweis: "z. B. Kiste 7" },
      { id: "inhalt", name: "Inhalt (optional)", hinweis: "z. B. Küche, Töpfe" },
    ],
    text: (w) => zeilen(w.titel, w.inhalt),
  },
};

const SCHRIFTEN = {
  standard: "Standard",
  schmal: "Schmal",
  rund: "Rund",
  serif: "Serif",
  schreibmaschine: "Schreibmaschine",
  handschrift: "Handschrift",
  plakat: "Plakat (nur Großbuchstaben)",
};
const MERKER = "etikett-card-schrift";
const gemerkt = () => {
  try {
    return localStorage.getItem(MERKER);
  } catch {
    return null;
  }
};
const merken = (schrift) => {
  try {
    localStorage.setItem(MERKER, schrift);
  } catch {
    /* ohne Speicher gilt die Wahl bis zum Neuladen */
  }
};

const STIL = `
  :host { display: block; }
  ha-card { padding: 16px; display: flex; flex-direction: column; gap: 16px; overflow: hidden; }
  .kopf { display: flex; align-items: center; gap: 12px; }
  .kopf h2 { margin: 0; flex: 1; font-size: 1.25rem; font-weight: 500; }
  .status { display: flex; align-items: center; gap: 6px; font-size: .875rem; color: var(--secondary-text-color); }
  .punkt { width: 9px; height: 9px; border-radius: 50%; background: var(--disabled-text-color, #9e9e9e); }
  .an .punkt { background: var(--success-color, #43a047); }
  .druckt .punkt { background: var(--primary-color); animation: puls 1s infinite alternate; }
  @keyframes puls { to { opacity: .25; } }
  @media (prefers-reduced-motion: reduce) { .druckt .punkt { animation: none; } }
  .reihe { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
  button { font: inherit; color: var(--primary-text-color); cursor: pointer; border: 1px solid var(--divider-color);
    background: transparent; border-radius: 12px; min-height: 44px; padding: 0 14px; display: inline-flex; align-items: center;
    justify-content: center; gap: 6px; }
  button:focus-visible, input:focus-visible, textarea:focus-visible, select:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 1px; }
  button:disabled { opacity: .45; cursor: default; }
  .vorlagen { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 8px; }
  .vorlagen button[aria-pressed="true"], .umschalter[aria-pressed="true"] { border-color: var(--primary-color); color: var(--primary-color);
    background: color-mix(in srgb, var(--primary-color) 12%, transparent); }
  .haupt { background: var(--primary-color); color: var(--text-primary-color, #fff); border: 0; font-weight: 500; flex: 1; min-width: 160px; }
  .rund { width: 44px; padding: 0; }
  .blank { border-color: transparent; }
  label { display: flex; flex-direction: column; gap: 4px; font-size: .8125rem; color: var(--secondary-text-color); }
  input, textarea, select { font: inherit; font-size: 1rem; color: var(--primary-text-color); border: 1px solid var(--divider-color); border-radius: 10px;
    background: var(--input-fill-color, var(--secondary-background-color)); padding: 10px 12px; width: 100%; box-sizing: border-box; }
  select { min-height: 44px; }
  textarea { resize: vertical; min-height: 68px; }
  .felder { display: flex; flex-direction: column; gap: 10px; }
  .band { background: var(--secondary-background-color); border-radius: 12px; padding: 14px; min-height: 72px;
    display: flex; align-items: center; }
  .band img { max-width: 100%; max-height: 72px; box-sizing: border-box; padding: 4px 0; background: #fff; border-radius: 4px;
    box-shadow: 0 1px 4px rgba(0,0,0,.35); margin: auto; }
  .band span { margin: auto; color: var(--secondary-text-color); font-size: .875rem; text-align: center; }
  .klein { font-size: .8125rem; color: var(--secondary-text-color); }
  .zaehler { display: flex; align-items: center; gap: 4px; }
  .zaehler b { min-width: 2ch; text-align: center; font-weight: 500; }
  .meldung { border-radius: 10px; padding: 10px 12px; font-size: .875rem; background: var(--secondary-background-color); }
  .meldung.fehler { color: var(--error-color); }
  h3 { margin: 0 0 4px; font-size: .875rem; font-weight: 500; color: var(--secondary-text-color); }
  ul { list-style: none; margin: 0; padding: 0; }
  li { display: flex; align-items: center; gap: 4px; border-top: 1px solid var(--divider-color); padding: 4px 0; }
  li .t { flex: 1; min-width: 0; }
  li .t div { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .f { color: var(--error-color); }
  [hidden] { display: none !important; }
`;

const el = (tag, attribute = {}, ...kinder) => {
  const knoten = document.createElement(tag);
  for (const [name, wert] of Object.entries(attribute)) {
    if (name.startsWith("on")) knoten.addEventListener(name.slice(2), wert);
    else if (wert === true) knoten.setAttribute(name, "");
    else if (wert !== false && wert != null) knoten.setAttribute(name, wert);
  }
  knoten.append(...kinder.filter((k) => k != null));
  return knoten;
};
const icon = (name) => el("ha-icon", { icon: name });

class EtikettCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._vorlage = "frei";
    this._werte = {};
    this._qrAn = false;
    this._kopien = 1;
    this._nr = 0;
  }

  static getStubConfig() {
    return {};
  }

  setConfig(config) {
    this._config = config || {};
    if (VORLAGEN[this._config.vorlage]) this._vorlage = this._config.vorlage;
  }

  getCardSize() {
    return 8;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  set hass(hass) {
    const neu = this._hass?.connection !== hass.connection;
    this._hass = hass;
    if (!this._gebaut) this._bauen();
    if (neu) this._verbinden();
  }

  connectedCallback() {
    if (this._hass) this._verbinden();
  }

  disconnectedCallback() {
    this._trennen();
    clearTimeout(this._takt);
  }

  _trennen() {
    this._abo?.then((ende) => ende()).catch(() => {});
    this._abo = undefined;
  }

  _verbinden() {
    this._trennen();
    if (!this.isConnected) return;
    const abo = this._hass.connection.subscribeMessage((zustand) => this._zeigeZustand(zustand), {
      type: "etikett/subscribe",
      drucker: this._config.drucker,
    });
    this._abo = abo;
    abo.catch((fehler) => {
      if (this._abo === abo) this._melden(fehler.message || "Keine Verbindung zum Drucker", true);
    });
  }

  _bauen() {
    this._gebaut = true;
    this.$ = {};
    const $ = this.$;
    $.status = el("div", { class: "status", role: "status" });
    $.vorlagen = el("div", { class: "vorlagen", role: "group", "aria-label": "Vorlage" });
    for (const [id, vorlage] of Object.entries(VORLAGEN)) {
      $.vorlagen.append(
        el("button", { type: "button", "data-id": id, onclick: () => this._waehle(id) }, icon(vorlage.icon), vorlage.name)
      );
    }
    $.felder = el("div", { class: "felder" });
    $.qr = el("input", { type: "text", placeholder: "Link oder Text", maxlength: 500, oninput: () => this._vorschau() });
    $.qrFeld = el("label", { hidden: true }, "Inhalt des QR-Codes", $.qr);
    $.schrift = el(
      "select",
      {
        onchange: () => {
          merken($.schrift.value);
          this._vorschau();
        },
      },
      ...Object.entries(SCHRIFTEN).map(([id, name]) => el("option", { value: id }, name))
    );
    this._schriftWaehlen(this._config.schrift || gemerkt());
    $.band = el("div", { class: "band" });
    $.mass = el("div", { class: "klein" });
    $.qrKnopf = el(
      "button",
      { type: "button", class: "umschalter", "aria-pressed": "false", onclick: () => this._qrSchalten(!this._qrAn) },
      icon("mdi:qrcode"),
      "QR-Code"
    );
    $.kopien = el("b", {}, "1");
    const schritt = (delta, name, bild) =>
      el(
        "button",
        {
          type: "button",
          class: "rund",
          "aria-label": name,
          onclick: () => {
            this._kopien = Math.min(20, Math.max(1, this._kopien + delta));
            $.kopien.textContent = this._kopien;
          },
        },
        icon(bild)
      );
    $.drucken = el("button", { type: "button", class: "haupt", onclick: () => this._drucken() }, icon("mdi:printer"), "Drucken");
    $.meldung = el("div", { class: "meldung", role: "status", hidden: true });
    $.warten = el("div", { hidden: true });
    $.verlauf = el("div", { hidden: true });
    this.shadowRoot.append(
      el("style", {}, STIL),
      el(
        "ha-card",
        {},
        el("div", { class: "kopf" }, el("h2", {}, this._config.title || "Etiketten"), $.status),
        $.vorlagen,
        $.felder,
        el("label", {}, "Schrift", $.schrift),
        $.qrFeld,
        el("div", {}, $.band, $.mass),
        el(
          "div",
          { class: "reihe" },
          $.qrKnopf,
          el("div", { class: "zaehler", role: "group", "aria-label": "Kopien" }, schritt(-1, "Weniger Kopien", "mdi:minus"), $.kopien, schritt(1, "Mehr Kopien", "mdi:plus")),
          $.drucken
        ),
        $.meldung,
        $.warten,
        $.verlauf
      )
    );
    this._waehle(this._vorlage);
  }

  _waehle(id) {
    this._vorlage = id;
    for (const knopf of this.$.vorlagen.children) knopf.setAttribute("aria-pressed", String(knopf.dataset.id === id));
    const werte = (this._werte[id] ??= {});
    this.$.felder.replaceChildren(
      ...VORLAGEN[id].felder.map((feld) => {
        const eingabe = el(feld.mehrzeilig ? "textarea" : "input", {
          placeholder: feld.hinweis,
          maxlength: 300,
          oninput: () => {
            werte[feld.id] = eingabe.value;
            this._vorschau();
          },
          onkeydown: (e) => {
            if (e.key === "Enter" && !feld.mehrzeilig) this._drucken();
          },
        });
        eingabe.value = werte[feld.id] || "";
        return el("label", {}, feld.name, eingabe);
      })
    );
    this._vorschau();
  }

  _schriftWaehlen(schrift) {
    this.$.schrift.value = SCHRIFTEN[schrift] ? schrift : "standard";
  }

  _qrSchalten(an) {
    this._qrAn = an;
    this.$.qrFeld.hidden = !an;
    this.$.qrKnopf.setAttribute("aria-pressed", String(an));
    this._vorschau();
  }

  _etikett() {
    const etikett = { text: VORLAGEN[this._vorlage].text(this._werte[this._vorlage]), schrift: this.$.schrift.value };
    const qr = this.$.qr.value.trim();
    if (this._qrAn && qr) etikett.qr = qr;
    return etikett;
  }

  _vorschau() {
    clearTimeout(this._takt);
    const nr = ++this._nr;
    const { band, mass, drucken } = this.$;
    const etikett = this._etikett();
    if (!etikett.text.trim() && !etikett.qr) {
      drucken.disabled = true;
      mass.textContent = "";
      band.replaceChildren(el("span", {}, "Hier erscheint die Vorschau."));
      return;
    }
    this._takt = setTimeout(async () => {
      try {
        const bild = await this._hass.callWS({ type: "etikett/preview", ...etikett });
        if (nr !== this._nr) return;
        band.replaceChildren(el("img", { src: `data:image/png;base64,${bild.png}`, alt: `Vorschau: ${etikett.text}` }));
        mass.textContent = `Länge ${Math.round(bild.laenge_mm)} mm`;
        drucken.disabled = Boolean(this._sendet);
      } catch (fehler) {
        if (nr !== this._nr) return;
        band.replaceChildren(el("span", { class: "f" }, fehler.message || "Vorschau nicht möglich"));
        mass.textContent = "";
        drucken.disabled = true;
      }
    }, 200);
  }

  _melden(text, fehler = false) {
    this.$.meldung.textContent = text;
    this.$.meldung.className = fehler ? "meldung fehler" : "meldung";
    this.$.meldung.hidden = !text;
  }

  _drucken() {
    if (this.$.drucken.disabled) return;
    this._senden({ ...this._etikett(), kopien: this._kopien });
  }

  async _senden(etikett) {
    if (this._sendet) return;
    this._sendet = true;
    this.$.drucken.disabled = true;
    this._melden("Wird gesendet …");
    const daten = { ...etikett };
    if (this._config.drucker) daten.drucker = this._config.drucker;
    try {
      const antwort = await this._hass.callWS({
        type: "call_service",
        domain: "etikett",
        service: "drucken",
        service_data: daten,
        return_response: true,
      });
      this._melden(
        {
          gedruckt: "Gedruckt.",
          druckt: "Der Druck läuft noch.",
          wartet: "Der Drucker ist aus. Das Etikett wartet und wird gedruckt, sobald er an ist.",
          entfernt: "Der Auftrag wurde entfernt.",
        }[antwort.response?.status] || "Gesendet."
      );
    } catch (fehler) {
      this._melden(fehler.message || "Drucken fehlgeschlagen", true);
    }
    this._sendet = false;
    this._vorschau();
  }

  _laden(etikett) {
    this._werte.frei = { text: etikett.text };
    this.$.qr.value = etikett.qr || "";
    this._qrAn = Boolean(etikett.qr);
    this.$.qrFeld.hidden = !this._qrAn;
    this.$.qrKnopf.setAttribute("aria-pressed", String(this._qrAn));
    this._schriftWaehlen(etikett.schrift);
    this._waehle("frei");
    this.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  _zeigeZustand(zustand) {
    const { status, warten, verlauf } = this.$;
    const art = zustand.druckt ? "druckt" : zustand.online ? "an" : "aus";
    status.className = `status ${art}`;
    const text = { druckt: "Druckt", an: "Bereit", aus: "Aus" }[art];
    // Spannung ist nur ein grober Hinweis, daher erst bei schwachem Akku nennen.
    const akku = zustand.akku_v && zustand.akku_v < 3.7 ? " · Akku schwach" : "";
    status.replaceChildren(el("span", { class: "punkt" }), text + akku);

    const zeile = (eintrag, ...knoepfe) => {
      const zeit = new Date(eintrag.zeit).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
      const kopien = eintrag.kopien > 1 ? ` · ${eintrag.kopien}×` : "";
      return el(
        "li",
        {},
        el(
          "div",
          { class: "t" },
          el("div", {}, eintrag.text.replace(/\n/g, " · ") || `QR: ${eintrag.qr}`),
          el("div", { class: eintrag.fehler ? "klein f" : "klein" }, eintrag.fehler || `${zeit}${eintrag.qr && eintrag.text ? " · QR" : ""}${kopien}`)
        ),
        ...knoepfe
      );
    };
    const knopf = (name, bild, aktion, aus = false) =>
      el("button", { type: "button", class: "rund blank", title: name, "aria-label": name, onclick: aktion, disabled: aus }, icon(bild));
    const entfernen = (eintrag) =>
      this._hass
        .callWS({ type: "etikett/remove", auftrag: eintrag.id, drucker: this._config.drucker })
        .catch((fehler) => this._melden(fehler.message, true));

    warten.hidden = !zustand.warteschlange.length;
    warten.replaceChildren(
      el("h3", {}, `Warteschlange (${zustand.warteschlange.length})`),
      el(
        "ul",
        {},
        ...zustand.warteschlange.map((e) => zeile(e, knopf("Entfernen", "mdi:close", () => entfernen(e), e.id === zustand.druckt)))
      )
    );
    verlauf.hidden = !zustand.verlauf.length;
    const alle = this._alle ? zustand.verlauf : zustand.verlauf.slice(0, 5);
    verlauf.replaceChildren(
      el("h3", {}, "Verlauf"),
      el(
        "ul",
        {},
        ...alle.map((e) =>
          zeile(
            e,
            knopf("Bearbeiten", "mdi:pencil", () => this._laden(e)),
            knopf("Nachdrucken", "mdi:printer", () => {
              const { text, qr, schrift, laenge, kopien, dichte } = e;
              this._senden(JSON.parse(JSON.stringify({ text, qr, schrift, laenge, kopien, dichte })));
            }),
            knopf("Löschen", "mdi:delete-outline", () => entfernen(e))
          )
        )
      ),
      zustand.verlauf.length > 5
        ? el(
            "button",
            {
              type: "button",
              class: "blank",
              onclick: () => {
                this._alle = !this._alle;
                this._zeigeZustand(zustand);
              },
            },
            this._alle ? "Weniger anzeigen" : `Alle ${zustand.verlauf.length} anzeigen`
          )
        : ""
    );
  }
}

if (!customElements.get("etikett-card")) customElements.define("etikett-card", EtikettCard);
window.customCards = window.customCards || [];
if (!window.customCards.some((k) => k.type === "etikett-card")) {
  window.customCards.push({
    type: "etikett-card",
    name: "Etikett",
    description: "Etiketten gestalten und drucken, mit Vorschau, Warteschlange und Verlauf",
  });
}
