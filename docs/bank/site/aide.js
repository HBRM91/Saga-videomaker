// Section « Aide et manuel » : manuel de Jaouad, lisible sur téléphone et imprimable. Contenu : studio.json -> aide.
(function () {
  'use strict';
  const pair = (x, a, b) => Array.isArray(x) ? [x[0], x[1]] : [x[a[0]] || x[a[1]] || x[a[2]] || '', x[b[0]] || x[b[1]] || x[b[2]] || ''];
  const gl = x => pair(x, ['terme', 'mot', 'titre'], ['definition', 'sens', 'texte']);
  const fq = x => pair(x, ['question', 'q', 'titre'], ['reponse', 'r', 'texte']);
  const POUR = () => (window.GUIDE && GUIDE.pour) || {};

  function ul(tag, items) { const l = el(tag); (items || []).forEach(t => l.append(el('li', '', t))); return l; }
  function goLink(id, label) {
    const a = withIcon(el('a', 'btn sm'), 'chevron-right', label || 'Ouvrir la page'); a.href = '#' + id; return a;
  }

  MOUNT.aide = async sec => {
    await window.ROLE_READY;
    const A = await ((window.GUIDE && GUIDE.aide) || Promise.resolve(null));
    const root = el('div', 'aide'); sec.append(root);
    root.append(el('h2', '', 'Aide et manuel'));
    if (!A) { root.append(el('div', 'empty', 'Le manuel n’est pas disponible pour le moment.')); return; }
    const allowed = id => window.ROLE !== 'jaouad' || (window.JAOUAD_SECTIONS || []).includes(id) || ['aujourdhui', 'banque', 'commentaires', 'fabrique', 'reels', 'sources', 'aide'].includes(id);
    const secTitle = id => ((window.SECTIONS || []).find(s => s.id === id) || { dataset: {} }).dataset.title || id;

    const tools = el('div', 'aide-tools');
    const q = el('input'); q.type = 'search'; q.placeholder = 'Chercher dans le manuel (enregistrer, statut, source…)'; q.setAttribute('aria-label', 'Chercher dans le manuel');
    const pr = withIcon(el('button', 'btn sm ghost'), 'printer', 'Imprimer le manuel'); pr.type = 'button'; pr.onclick = () => window.print();
    tools.append(q, pr); root.append(tools);
    const items = [];
    const add = (node, text) => { node._t = String(text || node.textContent).toLowerCase(); items.push(node); return node; };

    const b = A.bienvenue || {};
    if (b.titre || b.texte) { const c = el('div', 'aide-hero'); c.append(el('h3', '', b.titre || ''), el('p', '', b.texte || '')); root.append(add(c)); }

    if ((A.demarrage || []).length) {
      const h = el('h3', '', 'Démarrer en 3 minutes'); root.append(h);
      const g = el('ol', 'aide-steps');
      A.demarrage.forEach((s, i) => { const li = el('li', ''); li.append(el('span', 'num', String(i + 1)));
        const d = el('div'); d.append(el('b', '', s.titre || ''), el('p', '', s.texte || '')); if (s.section && allowed(s.section)) d.append(goLink(s.section, 'Ouvrir : ' + secTitle(s.section)));
        li.append(d); g.append(add(li)); });
      root.append(g);
    }

    if ((A.journee_type || []).length) {
      root.append(el('h3', '', 'Une journée type'));
      const g = el('div', 'aide-day');
      A.journee_type.forEach(m => { const r = el('div', 'aide-row'); r.append(el('b', 'when', m.moment || ''));
        const d = el('div'); d.append(el('span', '', m.texte || '')); if (m.section && allowed(m.section)) { d.append(document.createTextNode(' ')); d.append(goLink(m.section, secTitle(m.section))); }
        r.append(d); g.append(add(r)); });
      root.append(g);
    }

    root.append(el('h3', '', 'Les pages du studio, une par une'));
    const pages = el('div', 'aide-pages');
    (window.NAV_GROUPS || []).forEach(([label, ids]) => {
      const vis = ids.filter(id => allowed(id) && A.sections && A.sections[id]); if (!vis.length) return;
      pages.append(el('h4', 'aide-grp', label));
      vis.forEach(id => {
        const s = A.sections[id]; const d = el('details', 'aide-page'); d.id = 'aide-' + id;
        const sm = el('summary'); sm.append(iconEl(((window.SECTIONS || []).find(x => x.id === id) || { dataset: { icon: 'info' } }).dataset.icon || 'info'), el('b', '', s.titre || secTitle(id)), el('span', 'aide-sert', s.sert_a || ''));
        d.append(sm);
        const bd = el('div', 'aide-body'); const meta = el('div', 'hp-meta');
        if (POUR()[s.pour_qui]) meta.append(el('span', 'tag', POUR()[s.pour_qui])); if (s.temps) meta.append(el('span', 'tag', s.temps)); if (meta.children.length) bd.append(meta);
        if ((s.etapes || []).length) { bd.append(el('h5', '', 'Pas à pas'), ul('ol', s.etapes)); }
        if ((s.astuces || []).length) { bd.append(el('h5', '', 'Astuces'), ul('ul', s.astuces)); }
        if ((s.a_eviter || []).length) { bd.append(el('h5', '', 'À éviter'), ul('ul', s.a_eviter)); }
        bd.append(goLink(id)); d.append(bd); pages.append(add(d, d.textContent));
      });
    });
    root.append(pages);

    if ((A.glossaire || []).length) {
      root.append(el('h3', '', 'Les mots du studio')); const dl = el('dl', 'aide-gl');
      A.glossaire.map(gl).forEach(([t, d]) => { const w = el('div', 'aide-gl-row'); w.append(el('dt', '', t), el('dd', '', d)); dl.append(add(w)); });
      root.append(dl);
    }
    if ((A.faq || []).length) {
      root.append(el('h3', '', 'Questions fréquentes'));
      A.faq.map(fq).forEach(([qq, r]) => { const d = el('details', 'aide-faq'); d.append(el('summary', '', qq), el('p', '', r)); root.append(add(d)); });
    }
    if ((A.regles_ia || []).length) {
      const box = el('div', 'aide-rules'); box.append(el('h3', '', 'Ce que l’IA ne fait jamais'), ul('ul', A.regles_ia)); root.append(add(box));
    }
    const none = el('div', 'empty', 'Aucun résultat dans le manuel.'); none.hidden = true; root.append(none);
    q.addEventListener('input', () => {
      const v = q.value.trim().toLowerCase(); let n = 0;
      items.forEach(x => { const on = !v || x._t.includes(v); x.hidden = !on; if (on) n++; if (v && on && x.tagName === 'DETAILS') x.open = true; });
      none.hidden = n > 0;
    });
    addEventListener('beforeprint', () => root.querySelectorAll('details').forEach(d => { d.open = true; }));
    // lien profond depuis le panneau d'aide : #aide ouvre la liste ; l'ancre de page est facultative
  };
})();
