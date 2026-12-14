// Gemeinsamer Code für Antworten (Build-Patches imap_mcp.mjs und smtp_mcp.mjs): Betreff mit genau einem
// „Re: “ und Zitat der beantworteten Mail mit „> “ vor jeder Zeile. Beides macht der Server, nicht das
// Modell: Das Original wird über die Message-ID bzw. UID per IMAP geholt und mit mailparser gelesen.
// Wird als Text an die gepatchten Dateien angehängt; erwartet dort mbxSimpleParser und mbxHtmlToText.
export const antwortCode = `
// --- Patch mailbox.org MCP: Antworten (Betreff „Re: “, Zitat mit „> “) ---
const MBX_ZITAT_MAX = 40000;
// Antwort-Präfixe gängiger Mailprogramme (Re, AW, Antw, SV, VS, Odp), auch gezählt wie „Re[2]:“
const MBX_ANTWORT_PRAEFIX = /^(?:re|aw|antw|antwort|sv|vs|odp)\\s*(?:\\[\\d+\\]|\\(\\d+\\))?\\s*:\\s*/i;
function antwortBetreff(betreff, max = 500) {
    let rest = String(betreff ?? '').replace(/[\\r\\n]+/g, ' ').trim();
    while (MBX_ANTWORT_PRAEFIX.test(rest)) {
        rest = rest.replace(MBX_ANTWORT_PRAEFIX, '').trim();
    }
    return (rest === '' ? 'Re:' : \`Re: \${rest}\`).slice(0, max);
}
// Enthält der Text schon ein Zitat (vom Modell geschrieben), wird nichts angehängt.
function hatZitat(text) {
    const s = String(text ?? '');
    return (s.match(/^>/gm) ?? []).length >= 2 || /^(?:Am .+ schrieb .+|\\S.* schrieb|On .+ wrote):[ \\t]*$/m.test(s);
}
function zitatKopf(original) {
    const von = original.from ?? {};
    const name = String(von.name ?? '').replace(/[\\r\\n"]+/g, ' ').trim();
    const adresse = String(von.address ?? '').replace(/[\\r\\n<>]+/g, '').trim();
    const wer = name && adresse ? \`\${name} <\${adresse}>\` : (name || adresse || 'unbekannt');
    const d = original.date instanceof Date && !Number.isNaN(original.date.getTime()) ? original.date : undefined;
    if (d === undefined) {
        return \`\${wer} schrieb:\`;
    }
    const zone = process.env.MBX_TIMEZONE || process.env.TZ || 'Europe/Berlin';
    let tag;
    let zeit;
    try {
        tag = new Intl.DateTimeFormat('de-DE', { timeZone: zone, weekday: 'short', day: '2-digit', month: '2-digit', year: 'numeric' }).format(d);
        zeit = new Intl.DateTimeFormat('de-DE', { timeZone: zone, hour: '2-digit', minute: '2-digit' }).format(d);
    }
    catch {
        tag = d.toISOString().slice(0, 10);
        zeit = d.toISOString().slice(11, 16) + ' UTC';
    }
    return \`Am \${tag} um \${zeit} schrieb \${wer}:\`;
}
function zitatText(original) {
    let text = String(original.text ?? '').replace(/\\r\\n?/g, '\\n').replace(/\\s+$/, '');
    if (text.length > MBX_ZITAT_MAX) {
        text = text.slice(0, MBX_ZITAT_MAX).replace(/\\s+\\S*$/, '') + '\\n[…]';
    }
    return text;
}
function zitieren(text) {
    return text.split('\\n').map((zeile) => (zeile === '' ? '>' : \`> \${zeile}\`)).join('\\n');
}
// Liest die Mailquelle: Betreff, Absender, Datum und Text (bei reinen HTML-Mails als Text).
async function originalLesen(quelle) {
    const p = await mbxSimpleParser(quelle, { skipImageLinks: true, skipTextToHtml: true, skipTextLinks: true });
    let text = typeof p.text === 'string' ? p.text : '';
    if (text.trim() === '' && typeof p.html === 'string') {
        text = mbxHtmlToText(p.html);
    }
    return {
        subject: p.subject ?? '',
        from: p.from?.value?.[0],
        date: p.date,
        text: text.replace(/[\\u200B-\\u200F\\u202A-\\u202E\\u2060-\\u2064\\uFEFF]/g, ''),
    };
}
`;
