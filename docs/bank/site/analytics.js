// Onglet Statistiques : import CSV (TikTok Studio, Instagram, YouTube), calculs en code, interprétation par le sous-chef.
(function () {
  const pc = x => (x == null ? 'n/d' : (x * 100).toFixed(1).replace('.', ',') + ' %');
  const KEY = 'studio.analytics';

  MOUNT.statistiques = async function (sec) {
    const B = await BANQUE;
    sec.textContent = '';
    sec.append(el('h2', '', 'Statistiques'),
      el('p', 'hint', 'Importe l’export de TikTok Studio, Instagram ou YouTube (CSV). Les calculs sont faits dans ton navigateur, rien n’est envoyé. Le copilote ne reçoit que le tableau calculé, jamais ton fichier. En dessous de ' + AL.MIN_POSTS + ' publications, aucune conclusion n’est tirée.'));
    const box = el('div', 'box');
    const file = el('input'); file.type = 'file'; file.accept = '.csv,text/csv,text/plain'; file.setAttribute('aria-label', 'Fichier CSV');
    const paste = el('textarea'); paste.placeholder = 'Ou colle ici le contenu du CSV…'; paste.setAttribute('aria-label', 'Contenu du CSV'); paste.rows = 4;
    const bt = el('div', 'btns');
    const go = el('button', 'btn pri'); go.type = 'button'; withIcon(go, 'chart-column', 'Analyser');
    const ex = el('button', 'btn ghost'); ex.type = 'button'; withIcon(ex, 'download', 'Télécharger un exemple');
    const clr = el('button', 'btn ghost'); clr.type = 'button'; withIcon(clr, 'trash-2', 'Effacer les données');
    bt.append(go, ex, clr); box.append(file, paste, bt);
    const out = el('div'); out.id = 'stats-out'; sec.append(box, out);

    ex.onclick = () => { const a = el('a'); a.href = URL.createObjectURL(new Blob([AL.SAMPLE_CSV], { type: 'text/csv' })); a.download = 'exemple-statistiques.csv'; a.click(); };
    clr.onclick = () => { localStorage.removeItem(KEY); out.textContent = ''; paste.value = ''; toast('Données effacées'); };
    file.onchange = async () => { if (file.files[0]) { paste.value = await file.files[0].text(); run(); } };
    go.onclick = run;

    function run() {
      out.textContent = '';
      const text = paste.value.trim();
      if (!text) { out.append(el('p', 'hint', 'Choisis un fichier ou colle un CSV.')); return; }
      const parsed = AL.toPosts(AL.parseCSV(text));
      if (!parsed.posts.length) { out.append(el('div', 'valider', 'Aucune ligne exploitable : il faut au moins les colonnes « vues » et « titre » ou « description ». Colonnes reconnues : ' + (Object.keys(parsed.map).join(', ') || 'aucune') + '.')); return; }
      localStorage.setItem(KEY, JSON.stringify(parsed.posts.slice(0, 500)));
      render(parsed, AL.summarize(parsed.posts, B));
    }

    function table(title, groups) {
      const t = el('div', 'box'); t.append(el('h3', '', title));
      if (!groups.length) { t.append(el('p', 'hint', 'Aucune vidéo reliée à une idée de la banque. Ajoute #numéro dans la description (ex. #12) pour relier une publication à son script.')); return t; }
      const tb = el('table', 'stats-table'); const hd = el('tr'); ['Groupe', 'Vidéos', 'Vues', 'Partages', 'Enregistrements', 'Rétention'].forEach(h => hd.append(el('th', '', h))); tb.append(hd);
      groups.forEach(g => {
        const r = el('tr'); r.append(el('td', '', g.name), el('td', '', String(g.n)), el('td', '', String(g.views)));
        if (g.enough) r.append(el('td', '', pc(g.share)), el('td', '', pc(g.save)), el('td', '', pc(g.retention)));
        else { const c = el('td', 'hint', 'Pas assez de données (moins de ' + AL.MIN_POSTS + ' vidéos)'); c.colSpan = 3; r.append(c); }
        tb.append(r);
      });
      t.append(tb); return t;
    }

    function render(parsed, s) {
      const head = el('div', 'box');
      head.append(el('p', '', 'Plateforme détectée : ' + parsed.platform + ' · ' + s.total + ' publication(s) · ' + s.matched + ' reliée(s) à une idée.'));
      if (parsed.missing.length) head.append(el('p', 'hint', 'Colonnes non trouvées : ' + parsed.missing.join(', ') + '. Les calculs qui en dépendent sont ignorés.'));
      out.append(head);
      if (!s.enough) { const n = el('div', 'valider'); n.setAttribute('role', 'status'); n.textContent = 'Pas assez de données : ' + s.total + ' publication(s), il en faut au moins ' + s.min + ' pour comparer. Continue de publier, puis ré-importe.'; out.append(n); return; }
      const g = el('div', 'dash'); [[s.overall.views, 'vues'], [pc(s.overall.share), 'partages / vues'], [pc(s.overall.save), 'enregistrements / vues'], [pc(s.overall.retention), 'rétention moyenne']].forEach(([v, l]) => {
        const k = el('div', 'kpi'); k.append(el('b', '', String(v)), el('small', '', l)); g.append(k); });
      out.append(g, table('Par série', s.bySeries), table('Par peur', s.byPeur));
      const tb = el('div', 'box'); tb.append(el('h3', '', 'Les 20 % qui partagent le plus, et le plus bas'));
      const list = (title, arr) => { const d = el('div'); d.append(el('b', '', title)); arr.forEach(p => d.append(el('div', 'hint', p.title.slice(0, 80) + ' : ' + pc(p.rates.share) + (p.match ? ' · idée n° ' + p.match.rank : '')))); return d; };
      tb.append(list('Haut', s.top), list('Bas', s.bottom)); out.append(tb);
      const ask = el('button', 'btn pri'); ask.type = 'button'; withIcon(ask, 'sparkles', 'Interpréter avec le sous-chef');
      ask.onclick = () => COPILOT.ask({ task: 'analyse_stats', message: AL.tableToText(s) });
      out.append(el('p', 'hint', 'Le sous-chef reçoit seulement ce tableau calculé et propose : quoi doubler, quoi arrêter, trois expériences, trois prochaines vidéos. Ce sont des brouillons.'), ask);
    }

    try { const saved = JSON.parse(localStorage.getItem(KEY) || 'null'); if (saved && saved.length) { out.append(el('p', 'hint', 'Données de ta dernière importation (appareil) :')); render({ platform: 'import précédent', missing: [] }, AL.summarize(saved, B)); } } catch (_) {}
  };
})();
