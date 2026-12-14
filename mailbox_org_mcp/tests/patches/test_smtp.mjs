// smtp-mcp nach dem Patch: from je Aufruf, nur Adressen aus MBX_FROM_ADDRESSES.
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const dist = process.argv[2];
const imp = (f) => import(pathToFileURL(join(dist, f)).href);
const { registerSendTools } = await imp('tools/send.js');
const { loadConfig } = await imp('config.js');
const { RateLimiter } = await imp('ratelimit.js');
const { SentRegistry } = await imp('sent.js');

const ohne = process.argv[3] === 'ohne';
const config = loadConfig({
    SMTP_HOST: 'smtp.example.org', SMTP_USER: 'mail@ddsk.cloud', SMTP_PASSWORD: 'x',
    SMTP_FROM: 'David Kleinhans <mail@ddsk.cloud>', SMTP_ALLOWED_RECIPIENTS: '*', SMTP_ALLOW_SEND: 'true',
});
const gesendet = [];
let dialog;
const ctx = {
    config,
    client: { send: async ({ envelope, raw }) => { gesendet.push({ envelope, raw: raw.toString('utf8') }); return { accepted: envelope.to, rejected: [] }; } },
    limiter: new RateLimiter(100),
    sent: new SentRegistry(),
    approval: { requestApproval: async (server, mcp, conf, req) => { dialog = req; return { decision: 'approved' }; } },
    version: 'test',
};
const handler = {};
registerSendTools({ registerTool: (name, def, fn) => { handler[name] = { def, fn }; } }, ctx, undefined);

let fehler = 0;
const check = (ok, name) => { console.log(`${ok ? 'ok  ' : 'FEHL'} ${name}`); if (!ok) fehler += 1; };
let n = 0;
async function senden(werkzeug, args) {
    gesendet.length = 0;
    dialog = undefined;
    n += 1;   // anderer Text je Aufruf, sonst greift der Schutz gegen doppeltes Senden
    const parsed = handler[werkzeug].def.inputSchema.safeParse({ to: ['vermieter@example.org'], body: `Text ${n}`, ...args });
    if (!parsed.success) return { schemaFehler: parsed.error.issues.map((i) => i.path.join('.')).join(',') };
    const r = await handler[werkzeug].fn(parsed.data, {});
    const g = gesendet[0];
    const von = (dialog?.details ?? []).find((d) => d.label === 'From')?.value;
    return { r, text: (r.content ?? []).map((c) => c.text).join(''), g, von };
}

if (ohne) {
    const { writeFileSync } = await import('node:fs');
    writeFileSync(process.env.MBX_SENDERS_FILE, JSON.stringify(['mail@ddsk.cloud', 'dkleinhans@mailbox.org']));
    let g = await senden('send_mail', { subject: 'Hallo', from: 'DKleinhans@mailbox.org' });
    check(g.g?.envelope.from === 'dkleinhans@mailbox.org', 'ohne Liste: von imap-mcp gelernte Adresse erlaubt');
    check(globalThis.__imap === undefined && !/Sent folder/.test(g.text), 'ohne MBX_SENT_COPY: keine Kopie in Gesendet');
    let e = await senden('send_mail', { subject: 'Hallo', from: 'Mail@ddsk.cloud' });
    check(e.g?.envelope.from === 'mail@ddsk.cloud' && /^From: David Kleinhans <mail@ddsk\.cloud>$/m.test(e.g.raw),
        'ohne Liste: from = Adresse aus SMTP_FROM erlaubt, Name bleibt');
    e = await senden('send_mail', { subject: 'Hallo', from: 'chef@firma.de' });
    check(e.r?.isError === true && e.g === undefined, 'ohne Liste: nicht gelernte Adresse abgelehnt');
    console.log(fehler ? `${fehler} Fehler` : 'alle Prüfungen bestanden');
    process.exit(fehler ? 1 : 0);
}
let e = await senden('send_mail', { subject: 'Hallo' });
check(e.g?.envelope.from === 'mail@ddsk.cloud' && /^From: David Kleinhans <mail@ddsk\.cloud>$/m.test(e.g.raw), 'ohne from: SMTP_FROM wie bisher');
e = await senden('send_mail', { subject: 'Hallo', from: 'DKleinhans@mailbox.org' });
check(e.g?.envelope.from === 'dkleinhans@mailbox.org' && /^From: David Kleinhans <dkleinhans@mailbox\.org>$/m.test(e.g.raw),
    'send_mail mit from: Kopfzeile und Umschlag');
check(e.von === '"David Kleinhans" <dkleinhans@mailbox.org>', 'Bestätigungsdialog nennt denselben Absender');
check(/@mailbox\.org>$/m.test((e.g?.raw.match(/^Message-ID: .*$/m) ?? [''])[0]), 'Message-ID mit Domain des Absenders');
e = await senden('reply_mail', { original_subject: 'Wohnung', in_reply_to: '<hux@outlook.com>', from: 'dkleinhans@mailbox.org' });
check(e.g?.envelope.from === 'dkleinhans@mailbox.org' && /^In-Reply-To: <hux@outlook\.com>$/m.test(e.g.raw), 'reply_mail mit from');
// References der beantworteten Mail (ohne ihre eigene ID), wie Modelle sie aus get_message weitergeben
e = await senden('reply_mail', { original_subject: 'Tickets', in_reply_to: '<anna@aol.com>',
    references: ['<shop@mailjet.com>'], from: 'dkleinhans@mailbox.org' });
check(/^References: <shop@mailjet\.com> <anna@aol\.com>$/m.test(e.g?.raw ?? ''), 'reply_mail: in_reply_to hinten an References');
e = await senden('reply_mail', { original_subject: 'Tickets', in_reply_to: 'anna@aol.com',
    references: ['<shop@mailjet.com>', '<anna@aol.com>'], from: 'dkleinhans@mailbox.org' });
check(/^References: <shop@mailjet\.com> <anna@aol\.com>$/m.test(e.g?.raw ?? ''), 'reply_mail: keine doppelte ID in References');
e = await senden('reply_mail', { original_subject: 'Tickets', in_reply_to: '<anna@aol.com>', from: 'dkleinhans@mailbox.org' });
check(/^References: <anna@aol\.com>$/m.test(e.g?.raw ?? ''), 'reply_mail ohne references: References = in_reply_to');
e = await senden('forward_mail', { original_subject: 'Wohnung', quote: 'alt', from: 'mail@ddsk.cloud' });
check(e.g?.envelope.from === 'mail@ddsk.cloud', 'forward_mail mit from');
e = await senden('send_mail', { subject: 'Hallo', from: 'chef@firma.de' });
check(e.r?.isError === true && e.g === undefined && e.von === undefined && /not one of the configured/.test(e.text),
    'from nicht erlaubt: nichts gesendet, kein Dialog');
e = await senden('send_mail', { subject: 'Hallo', from: 'dkleinhans@mailbox.org\r\nBcc: x@y.z' });
check(e.r?.isError === true && e.g === undefined, 'from mit Umbruch: nichts gesendet');
e = await senden('send_mail', { subject: 'Hallo' });
check(e.g?.envelope.from === 'mail@ddsk.cloud', 'danach wieder SMTP_FROM (keine Änderung an der gemeinsamen Konfiguration)');

// Kopie in „Gesendet“
globalThis.__imap = undefined;
e = await senden('reply_mail', { original_subject: 'Wohnung', in_reply_to: '<hux@outlook.com>', from: 'dkleinhans@mailbox.org' });
const kopie = globalThis.__imap?.appended?.[0];
check(kopie?.path === 'Gesendet' && kopie.raw === e.g?.raw && kopie.flags.join() === '\\Seen',
    'Kopie mit genau den gesendeten Bytes, gelesen, im Ordner \\Sent');
check(globalThis.__imap?.options?.host === 'imap.example.org' && globalThis.__imap?.options?.auth?.user === 'mail@ddsk.cloud',
    'IMAP-Zugang aus MBX_SENT_IMAP_*');
check(e.r?.structuredContent?.sent === true && /copy was saved to the Sent folder \(Gesendet\)/.test(e.r.structuredContent.note),
    'Antwort nennt die Kopie');
globalThis.__imapFehler = true;
globalThis.__imap = undefined;
e = await senden('send_mail', { subject: 'Hallo' });
check(e.r?.structuredContent?.sent === true && e.g !== undefined && /saving a copy to the Sent folder failed: Login fehlgeschlagen/.test(e.r.structuredContent.note),
    'Kopie scheitert: Mail trotzdem gesendet, Antwort sagt es');
globalThis.__imapFehler = false;

// Antworten: Betreff „Re: “ und Zitat der beantworteten Mail (über IMAP geholt)
const { simpleParser } = await import(pathToFileURL(process.env.MAILPARSER).href).then((m) => m.default ?? m);
const textOf = async (raw) => (await simpleParser(raw)).text;
globalThis.__post = {
    INBOX: [{ uid: 4711, id: '<hux@outlook.com>', raw: 'From: Martina Huxhagen <ma.huxhagen@bossert.de>\r\nSubject: AW: Wohnung\r\n' +
        'Date: Mon, 14 Dec 2026 09:15:00 +0000\r\nMessage-ID: <hux@outlook.com>\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n' +
        'Hallo,\r\n\r\npasst.\r\n' }],
};
e = await senden('reply_mail', { original_subject: 'AW: Wohnung', in_reply_to: '<hux@outlook.com>', from: 'dkleinhans@mailbox.org' });
check(/^Subject: Re: Wohnung$/m.test(e.g?.raw ?? ''), 'reply_mail: AW: wird zu genau einem „Re: “');
let t = await textOf(e.g?.raw ?? '');
check(/^Text \d+\n\nAm Mo\., 14\.12\.2026 um 10:15 schrieb Martina Huxhagen <ma\.huxhagen@bossert\.de>:\n> Hallo,\n>\n> passt\.\n?/.test(t),
    'reply_mail ohne quote: Original geholt, Kopfzeile ohne „> “, Zeilen mit „> “: ' + JSON.stringify(t));
e = await senden('reply_mail', { original_subject: 'Wohnung', subject: 'Re: Re: Wohnung', in_reply_to: 'hux@outlook.com', from: 'dkleinhans@mailbox.org' });
check(/^Subject: Re: Wohnung$/m.test(e.g?.raw ?? '') && /> passt\./.test(await textOf(e.g?.raw ?? '')),
    'angegebener Betreff gekürzt, Message-ID ohne Klammern gefunden');
e = await senden('reply_mail', { original_subject: 'Wohnung', in_reply_to: '<hux@outlook.com>', quote: 'eigenes', from: 'dkleinhans@mailbox.org' });
t = await textOf(e.g?.raw ?? '');
check(/\n> eigenes/.test(t) && !/passt/.test(t), 'quote angegeben: dieses, nichts geholt');
e = await senden('reply_mail', { original_subject: 'Wohnung', in_reply_to: '<hux@outlook.com>', body: 'Ja.\n\n> alt\n> alt', from: 'dkleinhans@mailbox.org' });
t = await textOf(e.g?.raw ?? '');
check(!/passt/.test(t), 'Text mit eigenem Zitat: nichts doppelt');
e = await senden('reply_mail', { original_subject: 'Wohnung', in_reply_to: '<fremd@x.org>', from: 'dkleinhans@mailbox.org' });
check(e.g !== undefined && !/schrieb/.test(await textOf(e.g.raw)), 'Original nicht gefunden: Antwort ohne Zitat');
e = await senden('send_mail', { subject: 'AW: Neu' });
check(/^Subject: AW: Neu$/m.test(e.g?.raw ?? ''), 'send_mail: Betreff unverändert');

console.log(fehler ? `${fehler} Fehler` : 'alle Prüfungen bestanden');
process.exit(fehler ? 1 : 0);
