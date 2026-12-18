const KEY_RE = /^[a-z]{2,12}:[A-Za-z0-9_-]{1,40}$/;
const SUIVI_RE = /^suivi:[A-Za-z0-9_-]{1,40}$/;
export const SUIVI_STATES = ['idee', 'a_tourner', 'filme', 'monte', 'valide', 'publie'];
const MAX_CHARS = 200_000;

export const isSuiviKey = k => SUIVI_RE.test(String(k));

export function validateSuivi(v) {
  if (!v || typeof v !== 'object' || Array.isArray(v)) return null;
  const out = {};
  if (v.s !== undefined) { if (!SUIVI_STATES.includes(v.s)) return null; out.s = v.s; }
  if (v.note !== undefined) { if (typeof v.note !== 'string') return null; out.note = v.note.slice(0, 2000); }
  if (v.date !== undefined) { if (typeof v.date !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(v.date)) return null; out.date = v.date; }
  return out;
}

const row = r => ({ k: r.k, value: JSON.parse(r.v), updatedAt: r.updated_at, updatedBy: r.updated_by });

export function createState(db, now = () => Date.now()) {
  return {
    async get(k) {
      const r = await db.prepare('SELECT k, v, updated_at, updated_by FROM kv WHERE k = ?').bind(k).first();
      return r ? row(r) : null;
    },
    async set(k, value, by) {
      if (!KEY_RE.test(String(k))) throw new Error('clé invalide');
      const v = JSON.stringify(value);
      if (v.length > MAX_CHARS) throw new Error('valeur trop grande');
      await db.prepare(
        'INSERT INTO kv (k, v, updated_at, updated_by) VALUES (?, ?, ?, ?) ' +
        'ON CONFLICT(k) DO UPDATE SET v = excluded.v, updated_at = excluded.updated_at, updated_by = excluded.updated_by'
      ).bind(k, v, now(), by).run();
    },
    async del(k) {
      if (!KEY_RE.test(String(k))) throw new Error('clé invalide');
      await db.prepare('DELETE FROM kv WHERE k = ?').bind(k).run();
    },
    async list(prefix) {
      const r = await db.prepare('SELECT k, v, updated_at, updated_by FROM kv WHERE k LIKE ? ORDER BY k').bind(prefix + '%').all();
      return r.results.map(row);
    },
  };
}
