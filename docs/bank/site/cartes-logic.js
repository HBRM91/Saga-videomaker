// Cartes de partage WhatsApp : texte par défaut, source utilisable, découpage en lignes. Pur et testé.
(function (root) {
  const REDIRECT = /vertexaisearch|grounding-api-redirect/i;
  const host = u => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch (_) { return ''; } };
  const goodSources = e => ((e && e.script && e.script.factcheck && e.script.factcheck.sources) || []).filter(u => /^https:\/\//.test(u) && !REDIRECT.test(u));
  const sourceOf = e => { const u = goodSources(e)[0]; return u ? { url: u, host: host(u) } : null; };
  const canShare = e => !!sourceOf(e) && !!(e.script && e.script.factcheck && e.script.factcheck.verdict !== 'block');
  const factOf = e => {
    const s = e && e.script; if (!s) return '';
    const h = s.hook_title && s.hook_title.fr; const r = (s.fr_reference || []).filter(Boolean);
    const first = h || r[0] || '';
    return (first + (r[1] ? '\n' + r[1] : '')).trim();
  };
  function wrapLines(measure, text, maxW) {
    const out = [];
    String(text || '').split('\n').forEach(par => {
      let line = '';
      par.split(/\s+/).filter(Boolean).forEach(w => { const t = line ? line + ' ' + w : w; if (line && measure(t) > maxW) { out.push(line); line = w; } else line = t; });
      out.push(line);
    });
    return out;
  }
  const fileName = e => 'carte-chef-jaouad-' + (e ? e.rank : 'x') + '.png';
  const CARD = { host, sourceOf, canShare, factOf, wrapLines, fileName, goodSources };
  if (typeof module !== 'undefined' && module.exports) module.exports = CARD; else root.CARD = CARD;
})(typeof window !== 'undefined' ? window : globalThis);
