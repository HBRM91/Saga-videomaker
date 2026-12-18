// Client du Worker (/api). Repli silencieux quand le site est ouvert hors du Worker.
(function () {
  async function j(path, init) {
    try {
      const r = await fetch(path, Object.assign({ credentials: 'same-origin' }, init));
      if (!r.ok) return null;
      return await r.json();
    } catch (_) { return null; }
  }
  async function raw(path, init) {
    try {
      const r = await fetch(path, Object.assign({ credentials: 'same-origin' }, init));
      let json = null; try { json = await r.json(); } catch (_) {}
      return { status: r.status, json: json || {} };
    } catch (_) { return { status: 0, json: {} }; }
  }
  window.API = {
    chat: body => raw('/api/chat', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }),
    chatHistory: () => j('/api/chat/history'),
    chatClear: () => raw('/api/chat/history', { method: 'DELETE' }),
    chatBudget: () => j('/api/chat/budget'),
    agentRecipes: () => raw('/api/agent/recipes'),
    agentList: () => raw('/api/agent/runs'),
    agentCreate: body => raw('/api/agent/runs', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) }),
    agentStep: id => raw('/api/agent/runs/' + encodeURIComponent(id) + '/step', { method: 'POST' }),
    agentGet: id => raw('/api/agent/runs/' + encodeURIComponent(id)),
    agentDelete: id => raw('/api/agent/runs/' + encodeURIComponent(id), { method: 'DELETE' }),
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
