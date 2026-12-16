// Boîte à commentaires : découpage, tri local (aucun envoi), regroupement des questions qui reviennent. Pur et testé.
(function (root) {
  const MAX_ITEMS = 60, MAX_LEN = 500;
  const norm = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9؀-ۿ]+/g, ' ').trim();

  function parseComments(text) {
    text = String(text || '').replace(/^﻿/, '').trim(); if (!text) return [];
    const lines = text.split(/\r?\n/);
    let parts;
    const first = lines[0] || '';
    const delim = [',', ';', '\t'].map(d => [d, first.split(d).length]).sort((a, b) => b[1] - a[1])[0];
    const col = delim[1] > 1 ? first.split(delim[0]).findIndex(h => /^"?(comment|commentaire|text|texte|message)s?"?$/i.test(h.trim())) : -1;
    if (col >= 0 && root.AL) { parts = root.AL.parseCSV(text).rows.map(r => r[col] || ''); }
    else if (/\n\s*\n/.test(text)) parts = text.split(/\n\s*\n/);
    else parts = lines;
    const seen = new Set(), out = [];
    for (let p of parts) {
      p = p.replace(/\s+/g, ' ').trim().slice(0, MAX_LEN); const k = norm(p);
      if (p.length < 3 || seen.has(k)) continue; seen.add(k); out.push(p);
      if (out.length >= MAX_ITEMS) break;
    }
    return out;
  }

  const RX = {
    spam: /https?:\/\/|www\.|(\+?\d[\s.-]?){9,}|\b(abonne|abonnez|follow me|follow back|gagne|promo|code promo|dm me|inbox|crypto|casino)\b/i,
    critique: /\b(faux|mensonge|menteur|n'importe quoi|arnaque|pas vrai|erreur|incorrect|c'est pas vrai|tu te trompes|fake)\b|غلط|كذب|كدب|ماشي صحيح/i,
    question: /\?|؟|^(comment|pourquoi|combien|quel|quelle|quels|quand|ou|où|est ce|c est quoi|peut on|faut il|wach|kifach|chhal|chal|3lach|fin|waqila|ach|chno|shno)\b|^(علاش|كيفاش|شحال|واش|فين|شنو|آش|كيف|لماذا|هل)/i,
    merci: /\b(merci|bravo|shukran|choukran|mashallah|machallah|barakallah|top|super|genial|excellent|felicitations|continue)\b|شكرا|بارك الله|ماشاء الله|الله يحفظك/i,
  };
  const classify = t => { const n = norm(t); const raw = t.toLowerCase();
    if (RX.spam.test(raw)) return 'spam'; if (RX.critique.test(raw)) return 'critique'; if (RX.question.test(raw) || RX.question.test(n)) return 'question'; if (RX.merci.test(raw) || RX.merci.test(n)) return 'merci'; return 'autre'; };

  const STOP = new Set(['le', 'la', 'les', 'un', 'une', 'des', 'de', 'du', 'et', 'est', 'ce', 'ca', 'que', 'qui', 'pour', 'sur', 'dans', 'en', 'au', 'a', 'je', 'tu', 'il', 'on', 'vous', 'nous', 'quel', 'quelle', 'comment', 'pourquoi', 'peut', 'faut', 'pas', 'mon', 'ma', 'mes', 'ton', 'ta', 'tes', 'wach', 'kifach']);
  const toks = s => new Set(norm(s).split(' ').filter(w => w.length > 2 && !STOP.has(w)));
  const jac = (a, b) => { if (!a.size || !b.size) return 0; let i = 0; a.forEach(x => { if (b.has(x)) i++; }); return i / (a.size + b.size - i); };

  function analyse(texts) {
    const items = texts.map(t => ({ text: t, type: classify(t) }));
    const qs = items.filter(i => i.type === 'question'); const used = new Set(); const clusters = [];
    qs.forEach((q, i) => {
      if (used.has(i)) return; const tq = toks(q.text); const members = [q]; used.add(i);
      qs.forEach((r, j) => { if (j > i && !used.has(j) && jac(tq, toks(r.text)) >= 0.4) { members.push(r); used.add(j); } });
      if (members.length >= 2) clusters.push({ label: members[0].text, count: members.length, items: members });
    });
    const counts = { question: 0, merci: 0, critique: 0, spam: 0, autre: 0 }; items.forEach(i => counts[i.type]++);
    return { items, clusters: clusters.sort((a, b) => b.count - a.count), counts };
  }

  const CL = { parseComments, classify, analyse, norm };
  if (typeof module !== 'undefined' && module.exports) module.exports = CL; else root.CL = CL;
})(typeof window !== 'undefined' ? window : globalThis);
