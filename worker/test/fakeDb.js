export function fakeDb() {
  const rows = new Map();
  return {
    prepare(sql) {
      return {
        args: [],
        bind(...a) { this.args = a; return this; },
        async first() {
          if (/^SELECT .* FROM kv WHERE k = \?/.test(sql)) return rows.get(this.args[0]) ?? null;
          throw new Error('sql non géré: ' + sql);
        },
        async run() {
          if (/^INSERT INTO kv/.test(sql)) {
            const [k, v, t, by] = this.args;
            rows.set(k, { k, v, updated_at: t, updated_by: by });
            return { success: true };
          }
          if (/^DELETE FROM kv WHERE k = \?/.test(sql)) { rows.delete(this.args[0]); return { success: true }; }
          throw new Error('sql non géré: ' + sql);
        },
        async all() {
          if (/FROM kv WHERE k LIKE \?/.test(sql)) {
            const p = String(this.args[0]).replace(/%$/, '');
            return { results: [...rows.values()].filter(r => r.k.startsWith(p)).sort((a, b) => (a.k < b.k ? -1 : 1)) };
          }
          throw new Error('sql non géré: ' + sql);
        },
      };
    },
  };
}
