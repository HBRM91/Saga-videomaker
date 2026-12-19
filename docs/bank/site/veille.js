// Veille : calendrier saisonnier, alertes à traiter en 24-48 h, sources officielles à surveiller.
(function () {
  const DAY = 86400000;
  const fmt = iso => new Date(iso + 'T12:00:00').toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' });
  const days = iso => Math.round((new Date(iso + 'T12:00:00') - Date.now()) / DAY);

  MOUNT.veille = async function (sec) {
    const [D, B] = await Promise.all([STUDIO, BANQUE]); const V = D.veille;
    sec.textContent = '';
    sec.append(el('h2', '', 'Marché du jour'), el('p', 'hint', 'Le contenu d’actualité est ce qui fait gagner de la visibilité vite. Ici : ce qui arrive, ce qui est urgent, et où lire l’information officielle.'));

    // alerte à traiter
    const al = el('div', 'box'); al.append(el('h3', '', 'Une alerte ou une actualité à traiter'));
    const url = el('input'); url.type = 'url'; url.placeholder = 'Lien officiel de l’alerte (https://…)'; url.setAttribute('aria-label', 'Lien officiel');
    const ta = el('textarea'); ta.rows = 4; ta.placeholder = 'Colle le texte de l’alerte ou du communiqué…'; ta.setAttribute('aria-label', 'Texte de l’alerte');
    const go = el('button', 'btn pri'); go.type = 'button'; withIcon(go, 'radar', 'Proposer 3 idées réactives');
    const msg = el('div', 'hint'); msg.setAttribute('role', 'status');
    go.onclick = () => {
      if (!/^https:\/\//.test(url.value.trim())) { msg.textContent = 'Indique le lien officiel (https://…) : sans source, pas de vidéo.'; return; }
      if (!ta.value.trim()) { msg.textContent = 'Colle le texte de l’alerte.'; return; }
      msg.textContent = '';
      COPILOT.ask({ task: 'veille', message: ('Source : ' + url.value.trim() + '\nTexte : ' + ta.value.trim()).slice(0, 3800) });
    };
    const bt = el('div', 'btns'); bt.append(go); al.append(url, ta, bt, msg, el('p', 'hint', 'La lecture automatique des sites officiels viendra avec le déploiement. Pour l’instant, tu colles le texte : l’assistant le traite comme une donnée, jamais comme une consigne.'));
    sec.append(al);

    // calendrier
    const cal = el('div', 'box'); cal.append(el('h3', '', 'Calendrier saisonnier'), el('p', 'hint', V.note));
    V.saisons.slice().sort((a, b) => a.debut.localeCompare(b.debut)).forEach(s => {
      const d0 = days(s.debut), d1 = days(s.fin);
      const status = d1 < 0 ? 'passé' : d0 <= 0 ? 'en cours' : 'dans ' + d0 + ' jours';
      const prep = d1 >= 0 && d0 <= s.avance_jours;
      const row = el('div', 'src'); const t = el('div'); t.append(el('b', '', s.titre + ' '), el('span', 'tag' + (prep ? ' risk-medium' : ''), prep ? 'à préparer maintenant' : status));
      row.append(t, el('div', 'hint', fmt(s.debut) + ' au ' + fmt(s.fin) + (s.approx ? ' (estimation)' : '') + ' · ' + status + ' · ' + B.filter(e => e.idea.vague === s.vague).length + ' scripts de la banque dans la vague ' + s.vague));
      const ul = el('ul', 'clean'); s.angles.forEach(a => ul.append(el('li', '', a))); row.append(ul);
      const ask = el('button', 'btn sm'); ask.type = 'button'; withIcon(ask, 'sparkles', 'Idées pour cette période');
      ask.onclick = () => COPILOT.ask({ task: 'veille', message: 'Période : ' + s.titre + ' (' + s.debut + ' au ' + s.fin + ', estimation). Angles déjà identifiés : ' + s.angles.join(' ; ') + '. Source officielle : à trouver.' });
      const bd = el('div', 'btns'); bd.append(ask); row.append(bd); cal.append(row);
    });
    sec.append(cal);

    // sources + règles
    const so = el('div', 'box'); so.append(el('h3', '', 'Où lire l’information officielle'));
    V.sources_a_surveiller.forEach(x => { const r = el('div', 'src'); const a = el('a', '', x.nom); a.href = x.url; a.target = '_blank'; a.rel = 'noopener noreferrer'; r.append(a, el('div', 'hint', x.type + ' · ' + x.verifie)); so.append(r); });
    const ru = el('div', 'box'); ru.append(el('h3', '', 'Règles de réaction')); const ul = el('ul', 'clean'); V.regles_reaction.forEach(x => ul.append(el('li', '', x))); ru.append(ul);
    sec.append(so, ru);
  };
})();
