// Aide contextuelle : bandeau « à quoi sert cette page » + panneau d'aide par page + astuce de première visite.
// Le contenu vient de studio.json (clé « aide »). Sans contenu, rien n'est affiché (le site reste utilisable).
(function () {
  'use strict';
  const SEEN = 'studio.aide.vu.';
  const seen = id => { try { return localStorage.getItem(SEEN + id) === '1'; } catch (_) { return true; } };
  const markSeen = id => { try { localStorage.setItem(SEEN + id, '1'); } catch (_) {} };
  const AIDE = (window.STUDIO || Promise.resolve({})).then(d => (d && d.aide) || null).catch(() => null);
  const POUR = { jaouad: 'Pour Jaouad', operateur: 'Pour l’opérateur', les_deux: 'Pour Jaouad et l’opérateur' };
  window.GUIDE = { aide: AIDE, pour: POUR, open: id => openHelp(id) };

  const main = document.getElementById('main');
  const bar = el('div', 'page-help'); bar.id = 'page-help'; bar.hidden = true;
  main.prepend(bar);

  const panel = el('aside', 'hp'); panel.id = 'hp'; panel.setAttribute('role', 'dialog'); panel.setAttribute('aria-modal', 'false'); panel.setAttribute('aria-labelledby', 'hp-title'); panel.setAttribute('inert', '');
  const head = el('div', 'hp-head'); const title = el('h2'); title.id = 'hp-title';
  const closeBtn = el('button', 'cp-icbtn'); closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'Fermer l’aide'); closeBtn.append(iconEl('x'));
  head.append(title, closeBtn);
  const body = el('div', 'hp-body');
  panel.append(head, body); document.body.append(panel);
  let current = null, opener = null;

  function list(tag, items) { const l = el(tag); (items || []).forEach(t => l.append(el('li', '', t))); return l; }
  function block(h, node) { const b = el('div', 'hp-block'); b.append(el('h3', '', h), node); return b; }

  async function openHelp(id) {
    const a = await AIDE; const s = a && a.sections && a.sections[id]; if (!s) return;
    current = id; markSeen(id); paintBar(id);
    opener = document.activeElement;
    title.textContent = ''; title.append(iconEl('circle-help'), document.createTextNode(' ' + (s.titre || 'Aide')));
    body.textContent = '';
    body.append(el('p', 'hp-lead', s.sert_a || ''));
    const meta = el('div', 'hp-meta');
    if (s.pour_qui && POUR[s.pour_qui]) meta.append(el('span', 'tag', POUR[s.pour_qui]));
    if (s.temps) meta.append(el('span', 'tag', s.temps));
    if (meta.children.length) body.append(meta);
    if ((s.etapes || []).length) body.append(block('Pas à pas', list('ol', s.etapes)));
    if ((s.astuces || []).length) body.append(block('Astuces', list('ul', s.astuces)));
    if ((s.a_eviter || []).length) { const b = block('À éviter', list('ul', s.a_eviter)); b.classList.add('avoid'); body.append(b); }
    const acts = el('div', 'btns');
    if (id !== 'aide') { const m = withIcon(el('a', 'btn sm'), 'book-open', 'Ouvrir le manuel complet'); m.href = '#aide'; m.onclick = closeHelp; acts.append(m); }
    if (window.COPILOT && window.ROLE) { const c = withIcon(el('button', 'btn sm ghost'), 'sparkles', 'Demander au sous-chef'); c.type = 'button'; c.onclick = () => { closeHelp(); COPILOT.open(); }; acts.append(c); }
    body.append(acts);
    panel.classList.add('open'); panel.removeAttribute('inert'); closeBtn.focus();
  }
  function closeHelp() { panel.classList.remove('open'); panel.setAttribute('inert', ''); if (opener && opener.focus) opener.focus(); }
  closeBtn.onclick = closeHelp;
  addEventListener('keydown', e => { if (e.key === 'Escape' && panel.classList.contains('open')) closeHelp(); });

  async function paintBar(id) {
    const a = await AIDE; const s = a && a.sections && a.sections[id];
    if (!s || id === 'aide' || id !== (document.querySelector('main > section.on') || {}).id) { bar.hidden = true; return; }
    bar.hidden = false; bar.textContent = ''; const first = !seen(id) && id !== 'aujourdhui';
    bar.classList.toggle('new', first);
    const txt = el('div', 'ph-txt');
    txt.append(el('span', 'ph-sert', s.sert_a || ''));
    if (first) txt.append(el('b', 'ph-tip', ' Première visite ici ? L’aide se lit en 30 secondes.'));
    const btn = withIcon(el('button', 'btn sm' + (first ? ' pri' : ' ghost')), 'circle-help', first ? 'Lire l’aide' : 'Aide'); btn.type = 'button'; btn.onclick = () => openHelp(id);
    bar.append(txt, btn);
    if (first) { const later = el('button', 'ph-x'); later.type = 'button'; later.setAttribute('aria-label', 'Plus tard'); later.title = 'Plus tard'; later.append(iconEl('x')); later.onclick = () => { markSeen(id); paintBar(id); }; bar.append(later); }
  }
  document.addEventListener('route', e => { if (panel.classList.contains('open') && current !== e.detail.id) closeHelp(); paintBar(e.detail.id); });
  const cur = document.querySelector('main > section.on'); if (cur) paintBar(cur.id);
})();
