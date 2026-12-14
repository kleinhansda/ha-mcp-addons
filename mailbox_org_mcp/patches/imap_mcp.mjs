// Build-Patch für @ni-c/imap-mcp (mailbox.org MCP). Passt ein Muster nicht genau einmal (neue
// imap-mcp-Version) oder ist die Datei schon gepatcht, bricht der Build ab.
//
// 1. Verlauf: save_draft findet die beantwortete Mail sonst nur über reply_to_uid, und UIDs gelten je
//    Ordner. Neu sind in_reply_to und references (Message-IDs aus get_message, wie bei reply_mail von
//    smtp-mcp); sie hängen den Entwurf an den Verlauf, egal in welchem Ordner die Mail liegt. Jede
//    Message-ID wird mit isMessageId geprüft, buildDraft prüft die Kopfzeilen zusätzlich auf Umbrüche.
//    Findet reply_to_uid nichts, nennt der Fehler beide Auswege.
// 2. Absender: MBX_FROM_ADDRESSES (kommagetrennt, erster Eintrag = Standard) und MBX_FROM_NAME. Ohne
//    Angabe nimmt save_draft die erlaubte Adresse, an die die beantwortete Mail ging (gesucht über die
//    Message-ID in Posteingang, Gesendet und Archiv), sonst den Standard. Das neue Werkzeug
//    reply_sender liefert dieselbe Wahl für das Senden (Werkzeug „Mail senden approval“ in Open WebUI).
//    Ohne MBX_FROM_ADDRESSES gelten der Anmeldename und die Absender der letzten 300 Mails in
//    „Gesendet“ (gelernt); die Liste geht nach MBX_SENDERS_FILE für smtp-mcp. Standard bleibt der
//    Anmeldename.
// 3. Robust: Message-IDs ohne spitze Klammern werden ergänzt; Fehler von save_draft und reply_sender
//    landen mit der Fehlermeldung (ohne Mailtext) im App-Protokoll.
// 4. Empfänger: to, cc und bcc nehmen je bis zu 200 Adressen statt 50, damit ein Entwurf für eine
//    Rundmail (z. B. an einen Jahrgang, alle in Bcc) in einen Entwurf passt. Senden über smtp-mcp bleibt
//    unverändert begrenzt.
// 5. Antworten: Bei einem Antwort-Entwurf (in_reply_to oder reply_to_uid) setzt save_draft den Betreff
//    selbst auf „Re: <Betreff der beantworteten Mail>“ (genau ein „Re: “, AW:/Re:-Ketten fallen weg) und
//    hängt die beantwortete Mail mit „Am … schrieb …:“ und „> “ vor jeder Zeile unter den Text. Das
//    Original holt der Server per IMAP (Posteingang, Gesendet, Archiv, dann die übrigen Ordner außer
//    Papierkorb, Spam und Entwürfe). Steht im Text schon ein Zitat oder ist quote_original false, bleibt
//    der Text, wie er ist. Code in antwort.mjs (gemeinsam mit smtp_mcp.mjs).
// 6. Regeln im Code statt im Prompt: save_draft lehnt mehr als 10 fremde Adressen in An und Cc ab
//    (Rundmail: eigene Adresse ins An, alle anderen ins Bcc; Grenze MBX_MAX_OPEN_RECIPIENTS) und einen
//    Betreff mit „Re:“/„AW:“ ohne in_reply_to oder reply_to_uid (Antwort ohne Verlauf).
//
// Aufruf: node imap_mcp.mjs <pfad zu @ni-c/imap-mcp/dist>
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { antwortCode } from './antwort.mjs';

const dist = process.argv[2];

function patchen(datei, ersetzungen, anhang = '') {
    let text = readFileSync(datei, 'utf8');
    if (text.includes('MBX_FROM_ADDRESSES') || text.includes("'reply_sender'")) {
        console.error(`imap_mcp: ${datei} ist schon gepatcht`);
        process.exit(1);
    }
    for (const [alt, neu] of ersetzungen) {
        const n = text.split(alt).length - 1;
        if (n !== 1) {
            console.error(`imap_mcp: ${datei}: Muster ${n}x statt 1x gefunden: ${alt.slice(0, 80)}`);
            process.exit(1);
        }
        text = text.replace(alt, () => neu);
    }
    writeFileSync(datei, text + anhang);
}

const schreibWerkzeuge = [
    [
        "import { buildDraft } from '../draft.js';",
        "import { buildDraft } from '../draft.js';\nimport { isMessageId } from '../message.js';\nimport { writeFileSync } from 'node:fs';",
    ],
    [
        "            mailbox: optionalMailboxParam.describe('Where to look for reply_to_uid. Defaults to the configured mailbox.'),\n",
        "            mailbox: optionalMailboxParam.describe('Where to look for reply_to_uid. Defaults to the configured mailbox.'),\n" +
        "            in_reply_to: z\n" +
        "                .string()\n" +
        "                .max(257)\n" +
        "                .optional()\n" +
        "                .describe('Message-ID of the message being answered, as returned by get_message (e.g. <abc@example.org>). ' +\n" +
        "                'Threads the draft no matter which folder that message is in; preferred over reply_to_uid.'),\n" +
        "            references: z\n" +
        "                .array(z.string().max(257))\n" +
        "                .max(50)\n" +
        "                .optional()\n" +
        "                .describe('References chain of the message being answered, as returned by get_message. Only with in_reply_to.'),\n",
    ],
    [
        "async ({ to, cc, bcc, subject, body, reply_to_uid, mailbox }) => run(async () => {\n" +
        "        const thread = reply_to_uid === undefined\n" +
        "            ? undefined\n" +
        "            : await client.threadHeaders(mailbox, reply_to_uid);\n",
        "async ({ to, cc, bcc, subject, body, reply_to_uid, mailbox, in_reply_to, references }) => run(async () => {\n" +
        "        if (in_reply_to === undefined && references !== undefined && references.length > 0) {\n" +
        "            throw new ToolInputError('imap-mcp: references needs in_reply_to (the Message-ID of the message being answered).');\n" +
        "        }\n" +
        "        for (const id of [in_reply_to, ...(references ?? [])]) {\n" +
        "            if (id !== undefined && !isMessageId(id)) {\n" +
        "                throw new ToolInputError('imap-mcp: in_reply_to and references take Message-IDs in angle brackets, e.g. <abc@example.org>, as returned by get_message.');\n" +
        "            }\n" +
        "        }\n" +
        "        const thread = in_reply_to !== undefined\n" +
        "            ? { messageId: in_reply_to, references: [...new Set([...(references ?? []), in_reply_to])].slice(-20) }\n" +
        "            : reply_to_uid === undefined\n" +
        "                ? undefined\n" +
        "                : await client.threadHeaders(mailbox, reply_to_uid).catch((e) => {\n" +
        "                    throw e instanceof ToolInputError\n" +
        "                        ? new ToolInputError(`${e.message} UIDs only count within one folder: pass that folder as mailbox, ` +\n" +
        "                            'or use in_reply_to with the Message-ID from get_message, which works for any folder.')\n" +
        "                        : e;\n" +
        "                });\n",
    ],

    // Absender: Parameter from und automatische Wahl
    [
        "                .describe('References chain of the message being answered, as returned by get_message. Only with in_reply_to.'),\n",
        "                .describe('References chain of the message being answered, as returned by get_message. Only with in_reply_to.'),\n" +
        "            from: z\n" +
        "                .string()\n" +
        "                .max(254)\n" +
        "                .optional()\n" +
        "                .describe('Sender address, one of the configured sender addresses. Leave out to pick automatically: ' +\n" +
        "                'the configured address the answered message was sent to, otherwise the default.'),\n",
    ],
    [
        "            action: z.literal('draft_saved'),\n",
        "            action: z.literal('draft_saved'),\n            from: z.string().describe('Sender address of the draft.'),\n",
    ],
    [
        "async ({ to, cc, bcc, subject, body, reply_to_uid, mailbox, in_reply_to, references }) => run(async () => {\n",
        "async ({ to, cc, bcc, subject, body, reply_to_uid, mailbox, in_reply_to, references, from }) => run(async () => {\n",
    ],
    [
        "        const draft = buildDraft({\n            from: client.user,\n",
        "        const sender = from !== undefined && from.trim() !== ''\n" +
        "            ? await checkedSender(client, from)\n" +
        "            : (await pickSender(client, { in_reply_to, reply_to_uid, mailbox })).from;\n" +
        "        const draft = buildDraft({\n            from: senderHeader(sender),\n",
    ],
    [
        "            action: 'draft_saved',\n",
        "            action: 'draft_saved',\n            from: sender,\n",
    ],
    [
        "    server.registerTool('save_draft', {\n",
        "    server.registerTool('reply_sender', {\n" +
        "        title: 'Pick the sender address for a reply',\n" +
        "        description: 'Returns the sender address a reply should use: the configured sender address the ' +\n" +
        "            'answered message was sent to (found by its Message-ID in the inbox, Sent and Archive), ' +\n" +
        "            'otherwise the default. Without in_reply_to it returns the default. Reads only.',\n" +
        "        inputSchema: z.object({\n" +
        "            in_reply_to: z\n" +
        "                .string()\n" +
        "                .max(257)\n" +
        "                .optional()\n" +
        "                .describe('Message-ID of the message being answered, as returned by get_message.'),\n" +
        "        }),\n" +
        "        annotations: { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false },\n" +
        "    }, async ({ in_reply_to }) => run(async () => {\n" +
        "        in_reply_to = mitKlammern(in_reply_to);\n" +
        "        if (in_reply_to !== undefined && !isMessageId(in_reply_to)) {\n" +
        "            throw new ToolInputError('imap-mcp: in_reply_to takes a Message-ID in angle brackets, e.g. <abc@example.org>, as returned by get_message.');\n" +
        "        }\n" +
        "        const pick = await pickSender(client, { in_reply_to });\n" +
        "        return jsonResult({ ...pick, allowed: await allowedSenders(client) });\n" +
        "    }));\n" +
        "    server.registerTool('save_draft', {\n",
    ],
    // Robust: Message-IDs ohne spitze Klammern ergänzen; Fehler von save_draft/reply_sender protokollieren
    [
        "        if (in_reply_to === undefined && references !== undefined && references.length > 0) {\n",
        "        in_reply_to = mitKlammern(in_reply_to);\n" +
        "        references = references?.map(mitKlammern);\n" +
        "        if (in_reply_to === undefined && references !== undefined && references.length > 0) {\n",
    ],
    [
        "export function registerWriteTools(server, client, config, confirmations, approval) {\n",
        "export function registerWriteTools(server, client, config, confirmations, approval) {\n" +
        "    server = mitFehlerprotokoll(server);\n",
    ],
    // Antworten: Betreff „Re: “ und Zitat der beantworteten Mail (Build-Patch 5)
    [
        "import { buildDraft } from '../draft.js';\n",
        "import { buildDraft } from '../draft.js';\n" +
        "import { simpleParser as mbxSimpleParser } from 'mailparser';\n" +
        "import { htmlToText as mbxHtmlToText } from '../analyze.js';\n",
    ],
    [
        "            subject: z\n                .string()\n                .max(500)\n                .refine((v) => !/[\\r\\n]/.test(v), 'must not contain line breaks')\n                .describe('Subject line.'),\n",
        "            subject: z\n                .string()\n                .max(500)\n                .refine((v) => !/[\\r\\n]/.test(v), 'must not contain line breaks')\n                .optional()\n" +
        "                .describe('Subject line. Required for a new message. For a reply leave it out: the server sets ' +\n" +
        "                '\"Re: \" plus the subject of the answered message (a given subject also gets exactly one \"Re: \").'),\n",
    ],
    [
        "                .describe('Plain-text body of the message.'),\n",
        "                .describe('Plain-text body of the message. For a reply write only your answer: the server quotes the ' +\n" +
        "                'answered message below it (\"Am ... schrieb ...:\" and \"> \" before every line). Do not quote it yourself.'),\n",
    ],
    [
        "                'the configured address the answered message was sent to, otherwise the default.'),\n",
        "                'the configured address the answered message was sent to, otherwise the default.'),\n" +
        "            quote_original: z\n" +
        "                .boolean()\n" +
        "                .optional()\n" +
        "                .describe('Replies only: quote the answered message below the body (default true). Set false only when David asks for a reply without the original.'),\n",
    ],
    [
        "async ({ to, cc, bcc, subject, body, reply_to_uid, mailbox, in_reply_to, references, from }) => run(async () => {\n",
        "async ({ to, cc, bcc, subject, body, reply_to_uid, mailbox, in_reply_to, references, from, quote_original }) => run(async () => {\n",
    ],
    [
        "        const draft = buildDraft({\n            from: senderHeader(sender),\n",
        // Regeln im Code (Build-Patch 6): Rundmails nur im Bcc, kein Antwort-Betreff ohne Verlauf
        "        const mbxAdresse = (a) => String(a).match(/<([^>]+)>/)?.[1] ?? String(a);\n" +
        "        const mbxEigene = new Set(await allowedSenders(client));\n" +
        "        const mbxFremde = [...new Set([...(to ?? []), ...(cc ?? [])].map((a) => mbxAdresse(a).trim().toLowerCase()))]\n" +
        "            .filter((a) => !mbxEigene.has(a));\n" +
        "        if (mbxFremde.length > MBX_MAX_OFFEN) {\n" +
        "            throw new ToolInputError(`imap-mcp: ${mbxFremde.length} other addresses in to and cc (at most ${MBX_MAX_OFFEN}). ` +\n" +
        "                'For a circular mail put your own address in to and all recipients in bcc, so nobody sees the other addresses.');\n" +
        "        }\n" +
        "        if (thread === undefined && MBX_ANTWORT_PRAEFIX.test(String(subject ?? '').trim())) {\n" +
        "            throw new ToolInputError('imap-mcp: the subject starts like a reply (Re:/AW:) but neither in_reply_to nor reply_to_uid is given. ' +\n" +
        "                'Take in_reply_to and references from get_message of the answered message so the conversation is kept; for a new message drop the prefix.');\n" +
        "        }\n" +
        "        let mbxHinweis = '';\n" +
        "        let quoted = false;\n" +
        "        if (thread !== undefined) {\n" +
        "            const original = await originalFinden(client, { in_reply_to, reply_to_uid, mailbox }).catch((e) => {\n" +
        "                console.error(`imap-mcp save_draft Zitat FEHLER: ${String(e?.message ?? e).replace(/\\s+/g, ' ').slice(0, 200)}`);\n" +
        "                return undefined;\n" +
        "            });\n" +
        "            subject = antwortBetreff(subject ?? original?.subject ?? '');\n" +
        "            if (quote_original === false) {\n" +
        "                mbxHinweis = ' No quote was added (quote_original is false).';\n" +
        "            }\n" +
        "            else if (hatZitat(body)) {\n" +
        "                mbxHinweis = ' The body already contained a quote, so the answered message was not added again.';\n" +
        "            }\n" +
        "            else if (original !== undefined && zitatText(original) !== '') {\n" +
        "                body = `${body.replace(/\\s+$/, '')}\\n\\n${zitatKopf(original)}\\n${zitieren(zitatText(original))}\\n`;\n" +
        "                quoted = true;\n" +
        "                mbxHinweis = ' The answered message was quoted below the reply (\"> \").';\n" +
        "            }\n" +
        "            else {\n" +
        "                mbxHinweis = ' The answered message was not found or has no text, so no quote was added.';\n" +
        "            }\n" +
        "        }\n" +
        "        else if (subject === undefined || subject.trim() === '') {\n" +
        "            throw new ToolInputError('imap-mcp: subject is required for a new message (only replies take it from the answered message).');\n" +
        "        }\n" +
        "        const draft = buildDraft({\n            from: senderHeader(sender),\n",
    ],
    [
        "            from: z.string().describe('Sender address of the draft.'),\n",
        "            from: z.string().describe('Sender address of the draft.'),\n" +
        "            subject: z.string().describe('Subject of the draft as saved.'),\n" +
        "            quoted: z.boolean().describe('Whether the answered message was quoted below the body.'),\n",
    ],
    [
        "            action: 'draft_saved',\n            from: sender,\n",
        "            action: 'draft_saved',\n            from: sender,\n            subject,\n            quoted,\n",
    ],
    [
        "            note: 'The draft is stored but not sent. This server has no way to send mail; open it in your mail client to send it.' +\n",
        "            note: 'The draft is stored but not sent. This server has no way to send mail; open it in your mail client to send it.' +\n" +
        "                mbxHinweis +\n",
    ],
];

const absenderCode = `
// --- Patch mailbox.org MCP: Message-IDs und Fehlerprotokoll ---
// Modelle schreiben Message-IDs oft ohne spitze Klammern ab: abc@host wird zu <abc@host>.
function mitKlammern(id) {
    if (typeof id !== 'string') {
        return id;
    }
    const trimmed = id.trim();
    return /^[^\\s<>]+@[^\\s<>]+$/.test(trimmed) ? \`<\${trimmed}>\` : trimmed;
}
// Fehlgeschlagene Aufrufe von save_draft und reply_sender ins App-Protokoll (nur die Fehlermeldung,
// nie Mailtext), damit sich ein Entwurf ohne Verlauf nachvollziehen lässt.
function mitFehlerprotokoll(server) {
    const protokolliert = new Set(['save_draft', 'reply_sender']);
    return new Proxy(server, {
        get(target, prop) {
            if (prop !== 'registerTool') {
                const value = Reflect.get(target, prop, target);
                return typeof value === 'function' ? value.bind(target) : value;
            }
            return (name, definition, handler) => target.registerTool(name, definition, !protokolliert.has(name) ? handler : async (...args) => {
                const result = await handler(...args);
                if (result?.isError) {
                    const text = (result.content ?? []).map((part) => part?.text ?? '').join(' ').replace(/\\s+/g, ' ').slice(0, 400);
                    console.error(\`imap-mcp \${name} FEHLER: \${text}\`);
                }
                return result;
            });
        },
    });
}

// --- Patch mailbox.org MCP: Absender ---
const MBX_SENDERS = (process.env.MBX_FROM_ADDRESSES ?? '')
    .split(',')
    .map((s) => s.trim().toLowerCase())
    .filter((s) => /^[^\\s@<>",;]+@[^\\s@<>",;]+$/.test(s));
// Ohne MBX_FROM_ADDRESSES gelten der Anmeldename und die Absender der letzten Mails in „Gesendet“
// (gelernt, 10 Minuten zwischengespeichert). Die Liste geht nach MBX_SENDERS_FILE, damit smtp-mcp
// dieselben Adressen zulässt.
const LERN_ANZAHL = 300;
let gelernt = { zeit: 0, adressen: [] };
async function learnedSenders(client) {
    if (Date.now() - gelernt.zeit < 10 * 60 * 1000) {
        return gelernt.adressen;
    }
    let adressen = gelernt.adressen;
    try {
        const { mailboxes } = await client.listMailboxes();
        const sent = mailboxes.find((box) => box.specialUse === '\\\\Sent');
        adressen = sent === undefined ? [] : await client.withMailbox(sent.path, true, async (connection) => {
            const uids = (await client.search(connection, { all: true })).slice(-LERN_ANZAHL);
            const messages = uids.length === 0 ? [] : await client.fetchSummaries(connection, uids);
            return [...new Set(messages.flatMap((message) => (message.envelope?.from ?? [])
                .map((entry) => String(entry?.address ?? '').trim().toLowerCase())))]
                .filter((s) => /^[^\\s@<>",;]+@[^\\s@<>",;]+$/.test(s));
        });
    }
    catch {
        // Lernen darf nie einen Entwurf verhindern: dann bleibt es bei der bisherigen Liste.
    }
    gelernt = { zeit: Date.now(), adressen };
    return adressen;
}
async function allowedSenders(client) {
    if (MBX_SENDERS.length > 0) {
        return MBX_SENDERS;
    }
    const login = String(client.user ?? '').trim().toLowerCase();
    const liste = [...new Set([login, ...(await learnedSenders(client))])].filter((s) => s !== '');
    if (process.env.MBX_SENDERS_FILE) {
        try {
            writeFileSync(process.env.MBX_SENDERS_FILE, JSON.stringify(liste));
        }
        catch {
            // smtp-mcp lässt dann nur seinen eigenen Absender zu.
        }
    }
    return liste;
}
async function checkedSender(client, from) {
    const address = from.trim().toLowerCase();
    const allowed = await allowedSenders(client);
    if (!allowed.includes(address)) {
        throw new ToolInputError(\`imap-mcp: \${address} is not one of the configured sender addresses (\${allowed.join(', ')}).\`);
    }
    return address;
}
function senderHeader(address) {
    const name = (process.env.MBX_FROM_NAME ?? '').replace(/[\\r\\n"\\\\]/g, '').trim();
    return name === '' ? address : \`"\${name}" <\${address}>\`;
}
function envelopeAddresses(envelope) {
    // Empfänger zuerst, dann der Absender (Antwort auf eine eigene, gesendete Mail).
    return ['to', 'cc', 'from'].flatMap((key) => (envelope?.[key] ?? []).map((entry) => String(entry?.address ?? '').toLowerCase()));
}
async function pickSender(client, { in_reply_to, reply_to_uid, mailbox }) {
    const allowed = await allowedSenders(client);
    let candidates = [];
    let foundIn = null;
    try {
        if (in_reply_to !== undefined) {
            const { mailboxes } = await client.listMailboxes();
            const boxes = [...new Set([
                client.defaultMailbox,
                ...mailboxes.filter((box) => box.specialUse === '\\\\Sent' || box.specialUse === '\\\\Archive').map((box) => box.path),
            ])];
            for (const box of boxes) {
                const message = await client.withMailbox(box, true, async (connection) => {
                    const uids = await client.search(connection, { header: { 'message-id': in_reply_to } });
                    return uids.length === 0 ? undefined : (await client.fetchSummaries(connection, uids.slice(0, 1)))[0];
                });
                if (message !== undefined) {
                    candidates = envelopeAddresses(message.envelope);
                    foundIn = box;
                    break;
                }
            }
        }
        else if (reply_to_uid !== undefined) {
            const message = await client.withMailbox(mailbox, true, async (connection) => (await client.fetchSummaries(connection, [reply_to_uid]))[0]);
            if (message !== undefined) {
                candidates = envelopeAddresses(message.envelope);
                foundIn = mailbox ?? client.defaultMailbox;
            }
        }
    }
    catch {
        // Die Suche nach dem passenden Absender darf einen Entwurf nie verhindern: dann gilt der Standard.
        candidates = [];
    }
    const hit = candidates.find((address) => allowed.includes(address));
    return { from: hit ?? allowed[0], matched: hit !== undefined, found_in: foundIn };
}

// --- Patch mailbox.org MCP: höchstens so viele fremde Adressen offen in An und Cc ---
const MBX_MAX_OFFEN = Number(process.env.MBX_MAX_OPEN_RECIPIENTS ?? 10);

// --- Patch mailbox.org MCP: beantwortete Mail für das Zitat holen ---
async function quelleHolen(connection, uid) {
    for await (const message of connection.fetch([uid], { source: { maxLength: 4 * 1024 * 1024 } }, { uid: true })) {
        return message.source;
    }
    return undefined;
}
async function originalFinden(client, { in_reply_to, reply_to_uid, mailbox }) {
    if (in_reply_to !== undefined) {
        const { mailboxes } = await client.listMailboxes();
        const aus = new Set(['\\\\Trash', '\\\\Junk', '\\\\Drafts']);
        const boxes = [...new Set([
            client.defaultMailbox,
            ...mailboxes.filter((box) => box.specialUse === '\\\\Sent' || box.specialUse === '\\\\Archive').map((box) => box.path),
            ...mailboxes.filter((box) => !aus.has(box.specialUse)).map((box) => box.path),
        ])].slice(0, 30);
        for (const box of boxes) {
            const quelle = await client.withMailbox(box, true, async (connection) => {
                const uids = await client.search(connection, { header: { 'message-id': in_reply_to } });
                return uids.length === 0 ? undefined : quelleHolen(connection, uids[0]);
            }).catch(() => undefined);
            if (quelle !== undefined) {
                return originalLesen(quelle);
            }
        }
        return undefined;
    }
    if (reply_to_uid !== undefined) {
        const quelle = await client.withMailbox(mailbox, true, (connection) => quelleHolen(connection, reply_to_uid));
        return quelle === undefined ? undefined : originalLesen(quelle);
    }
    return undefined;
}
` + antwortCode;

patchen(join(dist, 'tools', 'write.js'), schreibWerkzeuge, absenderCode);
patchen(join(dist, 'tools', 'catalogue.js'), [
    ["    'save_draft',\n", "    'reply_sender',\n    'save_draft',\n"],
]);
patchen(join(dist, 'schema.js'), [
    ["export const addressListParam = z\n    .array(addressParam)\n    .min(1)\n    .max(50)\n",
        "export const addressListParam = z\n    .array(addressParam)\n    .min(1)\n    .max(200)\n"],
]);
console.log('imap_mcp: save_draft mit in_reply_to/references, Absender, Re:-Betreff und Zitat, reply_sender, bis 200 Empfänger je Feld');
