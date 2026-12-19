// Boîte à commentaires : tri local, questions qui reviennent, brouillons de réponse par le sous-chef (jamais publiés seuls).
(function () {
  const TYPES = { critique: ['Critiques : à traiter avec soin', 'Vérifie la source avant de répondre. Si l’erreur est la nôtre, reconnais-la simplement.'], question: ['Questions', ''], merci: ['Remerciements', ''], autre: ['Autres', ''], spam: ['Spam probable', 'Ignorés : ne réponds pas.'] };
  MOUNT.commentaires = async function (sec) {
    sec.textContent = '';
    sec.append(el('h2', '', 'Retours de salle'),
      el('p', 'hint', 'Colle les commentaires reçus (un par ligne, ou un export CSV avec une colonne « comment »). Le tri se fait sur ton appareil. Les réponses sont des brouillons : tu les relis et tu les publies toi-même.'));
    const box = el('div', 'box'); const ta = el('textarea'); ta.rows = 6; ta.placeholder = 'Un commentaire par ligne…'; ta.setAttribute('aria-label', 'Commentaires collés');
    const go = el('button', 'btn pri'); go.type = 'button'; withIcon(go, 'inbox', 'Trier');
    const bt = el('div', 'btns'); bt.append(go); box.append(ta, bt);
    const out = el('div'); out.id = 'com-out'; sec.append(box, out);
    go.onclick = () => {
      out.textContent = '';
      const items = CL.parseComments(ta.value);
      if (!items.length) { out.append(el('p', 'hint', 'Colle au moins un commentaire.')); return; }
      const a = CL.analyse(items);
      const sum = el('div', 'dash'); Object.entries(TYPES).forEach(([k, v]) => { const x = el('div', 'kpi'); x.append(el('b', '', String(a.counts[k])), el('small', '', v[0].split(' :')[0])); sum.append(x); });
      out.append(sum);
      if (a.clusters.length) {
        const c = el('div', 'box'); c.append(el('h3', '', 'Questions qui reviennent'), el('p', 'hint', 'Chacune peut devenir une vidéo : les gens te disent ce qu’ils veulent savoir.'));
        a.clusters.forEach(cl => {
          const row = el('div', 'src'); row.append(el('div', '', cl.count + ' fois : ' + cl.label));
          const add = el('button', 'btn sm'); add.type = 'button'; withIcon(add, 'lightbulb', 'Ajouter à la réserve');
          add.onclick = () => { addReserve(cl.label.replace(/\s*\?\s*$/, '')); add.disabled = true; toast('Idée ajoutée à la réserve'); };
          const bd = el('div', 'btns'); bd.append(add); row.append(bd); c.append(row);
        }); out.append(c);
      }
      ['critique', 'question', 'merci', 'autre', 'spam'].forEach(t => {
        const list = a.items.filter(i => i.type === t); if (!list.length) return;
        const b = el('div', 'box'); b.append(el('h3', '', TYPES[t][0] + ' (' + list.length + ')'));
        if (TYPES[t][1]) b.append(el('p', 'hint', TYPES[t][1]));
        list.forEach(i => {
          const r = el('div', 'src'); r.append(el('div', '', i.text));
          if (t !== 'spam') {
            const rep = el('button', 'btn sm'); rep.type = 'button'; withIcon(rep, 'sparkles', 'Brouillon de réponse');
            rep.onclick = () => COPILOT.ask({ task: 'reponse_commentaire', message: i.text });
            const bd = el('div', 'btns'); bd.append(rep); r.append(bd);
          }
          b.append(r);
        });
        out.append(b);
      });
    };
  };
})();
