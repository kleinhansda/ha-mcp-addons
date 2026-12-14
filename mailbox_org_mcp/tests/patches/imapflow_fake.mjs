// Nachgebautes imapflow für test_smtp.mjs: merkt sich, was in „Gesendet“ abgelegt würde.
export class ImapFlow {
    constructor(options) {
        globalThis.__imap = { options, appended: globalThis.__imap?.appended ?? [] };
    }
    async connect() {
        if (globalThis.__imapFehler) throw new Error('Login fehlgeschlagen');
    }
    async list() {
        return [{ path: 'INBOX' }, { path: 'Gesendet', specialUse: '\\Sent' }];
    }
    // Zitat: Postfach aus globalThis.__post (Ordner -> [{ uid, id, raw }])
    async getMailboxLock(path) {
        this.box = path;
        return { release: () => { this.box = undefined; } };
    }
    async search(query) {
        const id = query?.header?.['message-id'];
        return (globalThis.__post?.[this.box] ?? []).filter((m) => m.id === id).map((m) => m.uid);
    }
    async fetchOne(uid) {
        const m = (globalThis.__post?.[this.box] ?? []).find((x) => String(x.uid) === String(uid));
        return m ? { uid: m.uid, source: Buffer.from(m.raw, 'utf8') } : false;
    }
    async append(path, raw, flags) {
        globalThis.__imap.appended.push({ path, raw: raw.toString('utf8'), flags });
    }
    async logout() {}
}
