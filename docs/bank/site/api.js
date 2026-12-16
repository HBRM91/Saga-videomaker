// Client du Worker (/api). Repli silencieux quand le site est ouvert hors du Worker.
(function () {
  async function j(path, init) {
    try {
      const r = await fetch(path, Object.assign({ credentials: 'same-origin' }, init));
      if (!r.ok) return null;
      return await r.json();
    } catch (_) { return null; }
  }
  window.API = {
    me: () => j('/api/me'),
    getSuivi: () => j('/api/state/suivi'),
    async putSuivi(id, record) {
      const out = await j('/api/state/suivi/' + encodeURIComponent(id), {
        method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify(record)
      });
      return !!(out && out.ok);
    }
  };
})();
