// Statistiques : import CSV (TikTok Studio, Instagram, YouTube), appariement aux idées, calculs. Pur et testé (node:test).
(function (root) {
  const MIN_POSTS = 8;
  const norm = s => String(s == null ? '' : s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9#]+/g, ' ').trim();

  function parseCSV(text) {
    text = String(text || '').replace(/^﻿/, '');
    const first = text.split(/\r?\n/, 1)[0] || '';
    const delim = [',', ';', '\t'].map(d => [d, first.split(d).length]).sort((a, b) => b[1] - a[1])[0][0];
    const rows = []; let row = [], cur = '', q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) { if (c === '"') { if (text[i + 1] === '"') { cur += '"'; i++; } else q = false; } else cur += c; }
      else if (c === '"') q = true;
      else if (c === delim) { row.push(cur); cur = ''; }
      else if (c === '\n' || c === '\r') { if (c === '\r' && text[i + 1] === '\n') i++; row.push(cur); cur = ''; if (row.some(x => x.trim() !== '')) rows.push(row); row = []; }
      else cur += c;
    }
    row.push(cur); if (row.some(x => x.trim() !== '')) rows.push(row);
    return { headers: (rows[0] || []).map(h => h.trim()), rows: rows.slice(1) };
  }

  const ALIASES = {
    title: ['video title', 'titre de la video', 'titre', 'description', 'legende', 'caption', 'content', 'contenu', 'post title', 'video', 'post'],
    date: ['video publish time', 'post time', 'publish date', 'publication date', 'date de publication', 'date de mise en ligne', 'date'],
    views: ['total views', 'video views', 'views', 'vues', 'lectures', 'nombre de vues', 'play count', 'plays'],
    reach: ['reach', 'portee', 'comptes atteints', 'accounts reached'],
    likes: ['total likes', 'likes', 'mentions j aime', 'j aime', 'like count'],
    comments: ['total comments', 'comments', 'commentaires'],
    shares: ['total shares', 'shares', 'partages', 'nombre de partages', 'reposts'],
    saves: ['total favorites', 'total saves', 'saves', 'favorites', 'enregistrements', 'sauvegardes', 'bookmarks', 'added to favorites'],
    watch_avg: ['average watch time', 'avg watch time', 'average time watched', 'average view duration', 'duree moyenne de visionnage', 'temps de visionnage moyen', 'duree moyenne de lecture'],
    duration: ['video duration', 'duree de la video', 'duration', 'duree'],
    completion: ['watched full video', 'full video watched rate', 'completion rate', 'taux de visionnage complet', 'average percentage viewed', 'percentage viewed'],
  };

  function mapColumns(headers) {
    const nh = headers.map(norm); const map = {};
    for (const [field, list] of Object.entries(ALIASES)) {
      for (const a of list) { const i = nh.indexOf(a); if (i >= 0 && !Object.values(map).includes(i)) { map[field] = i; break; } }
    }
    return map;
  }

  function detectPlatform(headers) {
    const h = headers.map(norm).join('|');
    if (h.includes('total views') || h.includes('video publish time') || h.includes('total favorites')) return 'TikTok';
    if (h.includes('average view duration') || h.includes('impressions') || h.includes('watch time')) return 'YouTube';
    if (h.includes('reach') || h.includes('portee') || h.includes('saves') || h.includes('enregistrements')) return 'Instagram';
    return 'inconnue';
  }

  function num(v) {
    if (v == null) return null;
    let s = String(v).replace(/[   ]/g, '').trim(); if (!s || s === '-' || s === '—') return null;
    let mult = 1; const m = s.match(/^([\d.,]+)\s*([kKmM])$/); if (m) { s = m[1]; mult = /k/i.test(m[2]) ? 1e3 : 1e6; }
    s = s.replace('%', '');
    if (/^\d{1,3}(,\d{3})+(\.\d+)?$/.test(s)) s = s.replace(/,/g, '');
    else if (/^\d{1,3}(\.\d{3})+(,\d+)?$/.test(s)) s = s.replace(/\./g, '').replace(',', '.');
    else s = s.replace(',', '.');
    const n = parseFloat(s); return Number.isFinite(n) ? n * mult : null;
  }
  function seconds(v) {
    if (v == null) return null; const s = String(v).trim(); if (!s) return null;
    let m = s.match(/^(\d+):(\d{2})(?::(\d{2}))?$/); if (m) return m[3] ? (+m[1]) * 3600 + (+m[2]) * 60 + (+m[3]) : (+m[1]) * 60 + (+m[2]);
    m = s.match(/^(?:(\d+)\s*m(?:in)?\s*)?(\d+(?:[.,]\d+)?)\s*s(?:ec)?$/i); if (m) return (m[1] ? +m[1] * 60 : 0) + parseFloat(m[2].replace(',', '.'));
    return num(s);
  }

  function toPosts(parsed) {
    const map = mapColumns(parsed.headers); const posts = [];
    for (const r of parsed.rows) {
      const g = f => (map[f] == null ? null : r[map[f]]);
      const views = num(g('views')); if (!views || views <= 0) continue;
      let completion = num(g('completion')); if (completion != null && completion > 1) completion /= 100;
      posts.push({ title: String(g('title') || '').trim(), date: String(g('date') || '').trim(), views, reach: num(g('reach')),
        likes: num(g('likes')) || 0, comments: num(g('comments')) || 0, shares: num(g('shares')) || 0, saves: num(g('saves')) || 0,
        watch_avg: seconds(g('watch_avg')), duration: seconds(g('duration')), completion });
    }
    const labels = { title: 'titre', date: 'date', views: 'vues', likes: 'j’aime', comments: 'commentaires', shares: 'partages', saves: 'enregistrements', watch_avg: 'durée moyenne', duration: 'durée de la vidéo', completion: 'visionnage complet' };
    const missing = Object.keys(labels).filter(f => map[f] == null).map(f => labels[f]);
    return { posts, platform: detectPlatform(parsed.headers), map, missing };
  }

  const STOP = new Set(['le', 'la', 'les', 'un', 'une', 'des', 'de', 'du', 'et', 'a', 'au', 'en', 'dans', 'ce', 'cette', 'ton', 'ta', 'tes', 'pour', 'sur', 'ou', 'vrai', 'faux', 'est', 'que', 'qui', 'the', 'and']);
  const tokens = s => new Set(norm(s).split(' ').filter(w => w.length > 2 && !STOP.has(w) && !w.startsWith('#')));
  const jaccard = (a, b) => { if (!a.size || !b.size) return 0; let i = 0; a.forEach(x => { if (b.has(x)) i++; }); return i / (a.size + b.size - i); };

  function matchIdea(post, banque) {
    const tag = post.title.match(/#(?:id)?\s?(\d{1,3})\b/i);
    if (tag) { const rank = +tag[1]; if (banque.some(e => e.rank === rank)) return { rank, how: 'étiquette' }; }
    const t = tokens(post.title); let best = null, second = 0;
    for (const e of banque) {
      const ref = tokens(e.idea.working_title + ' ' + ((e.script && e.script.hook_title && e.script.hook_title.fr) || ''));
      const s = jaccard(t, ref);
      if (!best || s > best.s) { second = best ? best.s : 0; best = { rank: e.rank, s }; } else if (s > second) second = s;
    }
    return best && best.s >= 0.5 && best.s > second ? { rank: best.rank, how: 'titre' } : null;
  }

  function rates(p) {
    const v = p.views;
    let retention = null;
    if (p.completion != null) retention = p.completion; else if (p.watch_avg != null && p.duration) retention = Math.min(1, p.watch_avg / p.duration);
    return { share: p.shares / v, save: p.saves / v, eng: (p.likes + p.comments + p.shares + p.saves) / v, retention };
  }

  function group(items, keyOf) {
    const m = new Map();
    items.forEach(p => { const k = keyOf(p); if (!k) return; if (!m.has(k)) m.set(k, []); m.get(k).push(p); });
    return [...m.entries()].map(([name, arr]) => {
      const views = arr.reduce((s, p) => s + p.views, 0);
      const sum = f => arr.reduce((s, p) => s + p[f], 0);
      const ret = arr.map(p => p.rates.retention).filter(x => x != null);
      return { name, n: arr.length, views, share: sum('shares') / views, save: sum('saves') / views, eng: (sum('likes') + sum('comments') + sum('shares') + sum('saves')) / views,
        retention: ret.length ? ret.reduce((a, b) => a + b, 0) / ret.length : null, enough: arr.length >= MIN_POSTS };
    }).sort((a, b) => b.n - a.n);
  }

  function summarize(posts, banque) {
    const items = posts.map(p => { const mt = matchIdea(p, banque); const e = mt && banque.find(x => x.rank === mt.rank); return Object.assign({}, p, { match: mt, idea: e || null, rates: rates(p) }); });
    const enough = items.length >= MIN_POSTS;
    const sorted = [...items].sort((a, b) => b.rates.share - a.rates.share);
    const k = Math.max(1, Math.round(items.length * 0.2));
    return {
      total: items.length, matched: items.filter(i => i.match).length, enough, min: MIN_POSTS,
      overall: group(items, () => 'Toutes les vidéos')[0] || null,
      bySeries: group(items, i => i.idea && (i.idea.idea.series_fr || i.idea.idea.series)),
      byPeur: group(items, i => i.idea && i.idea.idea.peur),
      top: enough ? sorted.slice(0, k) : [], bottom: enough ? sorted.slice(-k).reverse() : [],
    };
  }

  const pc = x => (x == null ? 'n/d' : (x * 100).toFixed(1).replace('.', ',') + ' %');
  const lineOf = g => `- ${g.name} : ${g.n} vidéo(s), ${g.views} vues, partages ${pc(g.share)}, enregistrements ${pc(g.save)}, engagement ${pc(g.eng)}, rétention ${pc(g.retention)}${g.enough ? '' : ' [pas assez de données : moins de ' + MIN_POSTS + ']'}`;

  function tableToText(s) {
    if (!s.enough) return `Pas assez de données : ${s.total} publication(s), il en faut au moins ${s.min}.`;
    const out = [`Publications : ${s.total} (${s.matched} reliées à une idée de la banque).`, 'Global :', lineOf(s.overall), 'Par série :'];
    s.bySeries.forEach(g => out.push(lineOf(g))); out.push('Par peur :'); s.byPeur.forEach(g => out.push(lineOf(g)));
    out.push('20 % du haut (partages) :'); s.top.forEach(p => out.push(`- ${p.title.slice(0, 70)} : ${pc(p.rates.share)}`));
    out.push('20 % du bas :'); s.bottom.forEach(p => out.push(`- ${p.title.slice(0, 70)} : ${pc(p.rates.share)}`));
    return out.join('\n');
  }

  const SAMPLE_CSV = 'Video title,Video publish time,Total views,Total likes,Total comments,Total shares,Total favorites,Average watch time,Video duration\n' +
    [[1, 5200, 310, 41, 220, 130, 9, 22], [2, 1800, 90, 6, 20, 15, 6, 22], [3, 7400, 520, 88, 410, 260, 11, 24], [4, 900, 40, 3, 6, 5, 5, 20], [5, 3100, 180, 20, 90, 60, 8, 23],
     [6, 2500, 140, 12, 50, 41, 7, 21], [7, 6100, 400, 60, 300, 190, 10, 25], [8, 1300, 70, 5, 11, 9, 5, 19], [9, 4300, 250, 30, 140, 90, 8, 22]]
      .map(r => `Exemple #${r[0]} Vidéo de test,2026-12-${String(r[0] + 5).padStart(2, '0')},${r[1]},${r[2]},${r[3]},${r[4]},${r[5]},${r[6]},${r[7]}`).join('\n') + '\n';

  const AL = { MIN_POSTS, parseCSV, mapColumns, detectPlatform, num, seconds, toPosts, matchIdea, rates, summarize, tableToText, SAMPLE_CSV, norm };
  if (typeof module !== 'undefined' && module.exports) module.exports = AL; else root.AL = AL;
})(typeof window !== 'undefined' ? window : globalThis);
