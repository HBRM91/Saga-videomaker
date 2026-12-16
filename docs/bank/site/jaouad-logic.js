// Logique pure du mode Jaouad (testée avec node:test).
(function (root) {
  const ACTIVE = ['a_tourner', 'idee', 'monte'];
  const stripTags = t => String(t || '').replace(/\[[a-z ]+\]\s*/gi, '').trim();

  function stateOf(entry, suivi) {
    const s = (suivi || {})[String(entry.rank)];
    if (s && s.s) return s.s;
    return entry.idea && entry.idea.statut ? 'monte' : 'idee';
  }
  function isReadable(entry) {
    const s = entry && entry.script;
    return !!(s && Array.isArray(s.scenes) && s.scenes.length && !(s.factcheck && s.factcheck.verdict === 'block'));
  }
  function queue(entries, suivi, n) {
    const rows = entries.filter(isReadable).map(e => ({ e, st: stateOf(e, suivi) })).filter(x => ACTIVE.includes(x.st));
    rows.sort((a, b) =>
      ((b.st === 'a_tourner') - (a.st === 'a_tourner')) ||
      ((a.e.idea.vague || 9) - (b.e.idea.vague || 9)) ||
      ((b.e.idea.score || 0) - (a.e.idea.score || 0)) ||
      (a.e.rank - b.e.rank));
    return rows.slice(0, n).map(x => x.e);
  }
  const nextToShoot = (entries, suivi) => queue(entries, suivi, 1)[0] || null;
  function filmChecklist(entry) {
    return [
      entry.idea.preuve_reelle || 'Filme le produit réel avec son étiquette lisible.',
      'Lumière : place-toi près d’une fenêtre, face à la lumière, jamais dos à la fenêtre.',
      'Cadre vertical, téléphone stable, étiquette bien nette pendant 5 à 8 secondes.',
      'Pas de marque visible à l’écran sauf celle du produit que tu montres comme preuve.',
    ];
  }
  function promptLines(entry) {
    const sc = (entry.script && entry.script.scenes) || [];
    const fr = (entry.script && entry.script.fr_reference) || [];
    const aligned = fr.length === sc.length;
    return sc.map((s, i) => ({ role: s.role, text: stripTags(s.text), fr: aligned ? stripTags(fr[i]) : '', onScreen: s.on_screen || '' }));
  }

  const JL = { stateOf, isReadable, queue, nextToShoot, filmChecklist, promptLines, stripTags };
  if (typeof module !== 'undefined' && module.exports) module.exports = JL;
  else root.JL = JL;
})(typeof window !== 'undefined' ? window : globalThis);
