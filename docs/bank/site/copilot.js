// Chef Copilote : assistant global. Tout texte du modèle est affiché en texte (textContent), jamais en HTML.
(function () {
  'use strict';
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
  const OPERATOR_TASKS = [
    ['hooks', 'lightbulb', 'Accroches', 'Sujet de la vidéo…'],
    ['legende', 'file-text', 'Légende', 'De quelle vidéo ?'],
    ['post_linkedin', 'briefcase', 'Post LinkedIn', 'Sujet et source…'],
    ['reponse_commentaire', 'message-square', 'Répondre à un commentaire', 'Colle le commentaire…'],
    ['veille', 'radar', 'Idées d’actualité', 'Colle l’alerte ou l’actualité…'],
    ['semaine', 'calendar-days', 'Plan de la semaine', 'Ta semaine : combien de jours pour filmer ?'],
    ['analyse_stats', 'list-checks', 'Analyser des chiffres', 'Colle les chiffres de tes publications…'],
    ['__fabrique', 'wand-sparkles', 'Créer une fiche complète', ''],
  ];
  const JAOUAD_TASKS = [
    ['aujourdhui', 'sun', 'Que tourner aujourd’hui ?', 'Dis-moi ton temps disponible…'],
    ['reponse_commentaire', 'message-square', 'Répondre à un commentaire', 'Colle le commentaire…'],
    ['legende', 'file-text', 'Légende', 'De quelle vidéo ?'],
    ['__fabrique', 'wand-sparkles', 'Créer une fiche complète', ''],
  ];
  const ACTION_LABEL = {
    set_status: a => 'Passer l’idée n° ' + a.rank + ' à « ' + (stLabel(a.s)) + ' »',
    add_reserve: a => 'Ajouter à la réserve : « ' + a.titre + ' »',
    open_in_editor: a => 'Ouvrir l’éditeur vidéo (idée n° ' + a.rank + ')',
    open_source: a => 'Ouvrir la source : ' + a.url,
  };
  const stLabel = s => ((window.SUIVI && SUIVI.STATES.find(x => x[0] === s)) || [s, s])[1];

  const state = { open: false, task: null, ctx: { label: '', rank: null }, busy: false, last: null, budget: null };
  const role = () => window.ROLE;
  const tasks = () => (role() === 'jaouad' ? JAOUAD_TASKS : OPERATOR_TASKS);

  // ---------- structure ----------
  const fab = el('button', ''); fab.id = 'cp-fab'; fab.type = 'button'; fab.setAttribute('aria-expanded', 'false'); fab.setAttribute('aria-controls', 'cp');
  fab.append(iconEl('sparkles'), document.createTextNode('Copilote')); fab.title = 'Chef Copilote (Ctrl/Cmd + J)';
  const panel = el('aside', ''); panel.id = 'cp'; panel.setAttribute('role', 'dialog'); panel.setAttribute('aria-label', 'Chef Copilote'); panel.setAttribute('aria-modal', 'false');
  const head = el('div', 'cp-head'); const h = el('h2'); h.append(iconEl('sparkles'), document.createTextNode('Chef Copilote'));
  const clearBtn = el('button', 'cp-icbtn'); clearBtn.type = 'button'; clearBtn.title = 'Effacer la conversation'; clearBtn.setAttribute('aria-label', 'Effacer la conversation'); clearBtn.append(iconEl('trash-2'));
  const closeBtn = el('button', 'cp-icbtn'); closeBtn.type = 'button'; closeBtn.title = 'Fermer'; closeBtn.setAttribute('aria-label', 'Fermer le copilote'); closeBtn.append(iconEl('x'));
  head.append(h, clearBtn, closeBtn);
  const sub = el('div', 'cp-sub');
  const ctxChip = el('span', 'cp-chip'); const taskChip = el('span', 'cp-chip task'); const capInfo = el('span', 'cp-cap');
  sub.append(ctxChip, taskChip, capInfo);
  const banner = el('div', 'cp-banner'); banner.hidden = true;
  const thread = el('div', 'cp-thread'); thread.setAttribute('aria-live', 'polite');
  const sugg = el('div', 'cp-sugg');
  const form = el('form', 'cp-form'); const ta = el('textarea'); ta.rows = 1; ta.setAttribute('aria-label', 'Ton message'); ta.placeholder = 'Écris ta demande…';
  const send = el('button', 'cp-send'); send.type = 'submit'; send.title = 'Envoyer'; send.setAttribute('aria-label', 'Envoyer'); send.append(iconEl('arrow-up'));
  form.append(ta, send);
  const foot = el('div', 'cp-foot', 'Brouillons uniquement : relis toujours avant de tourner ou de publier. L’assistant ne valide ni ne publie rien.');
  panel.append(head, sub, banner, thread, sugg, form, foot);
  document.body.append(fab, panel);

  // onglet central de la barre mobile
  const tabbar = document.querySelector('.tabbar');
  let tab = null;
  if (tabbar) {
    tab = el('button', ''); tab.id = 'cp-tab'; tab.type = 'button'; tab.append(iconEl('sparkles'), el('span', '', 'Copilote'));
    tabbar.insertBefore(tab, tabbar.children[2] || null);
  }

  // ---------- helpers ----------
  const paintHead = () => {
    ctxChip.textContent = ''; ctxChip.append(iconEl('info'), document.createTextNode(state.ctx.label ? 'Contexte : ' + state.ctx.label : 'Contexte : général'));
    taskChip.hidden = !state.task;
    if (state.task) {
      const t = tasks().find(x => x[0] === state.task);
      taskChip.textContent = ''; taskChip.append(document.createTextNode(t ? t[2] : state.task));
      const x = el('button'); x.type = 'button'; x.setAttribute('aria-label', 'Retirer la tâche'); x.append(iconEl('x')); x.onclick = () => { state.task = null; ta.placeholder = 'Écris ta demande…'; paintHead(); };
      taskChip.append(x);
    }
    const b = state.budget;
    capInfo.textContent = b && b.day ? 'Reste aujourd’hui : ' + Math.max(0, (b.day.cap - b.day.spent)).toFixed(2).replace('.', ',') + ' $' : '';
  };
  const paintSugg = () => {
    sugg.textContent = '';
    tasks().forEach(([id, ic, label, ph]) => {
      const b = el('button'); b.type = 'button'; b.dataset.task = id; b.append(iconEl(ic), document.createTextNode(label));
      b.onclick = () => { if (id === '__fabrique') { close(); location.hash = '#fabrique'; return; } state.task = id; ta.placeholder = ph; paintHead(); ta.focus(); };
      sugg.append(b);
    });
  };
  const scroll = () => { thread.scrollTop = thread.scrollHeight; };
  const empty = () => { if (!thread.children.length) thread.append(el('p', 'cp-empty', role() === 'jaouad' ? 'Bonjour Jaouad. Dis-moi ce que tu veux préparer : je te propose, tu décides.' : 'Pose une question sur la banque, demande des accroches, un post LinkedIn ou le plan de la semaine. Je réponds à partir des sources enregistrées.')); };
  const userMsg = text => { thread.querySelector('.cp-empty')?.remove(); const m = el('div', 'cp-msg user', text); thread.append(m); scroll(); return m; };
  const errMsg = text => { const m = el('div', 'cp-msg bot err'); m.setAttribute('role', 'alert'); m.append(iconEl('triangle-alert'), document.createTextNode(' ' + text)); thread.append(m); scroll(); };

  function reveal(node, text, done) {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) { node.textContent = text; done(); return; }
    const parts = text.split(/(\s+)/); let i = 0; const step = Math.max(1, Math.ceil(parts.length / 40));
    (function tick() { i = Math.min(parts.length, i + step); node.textContent = parts.slice(0, i).join(''); scroll(); if (i < parts.length) setTimeout(tick, 18); else done(); })();
  }

  function runAction(a, box) {
    if (a.type === 'set_status') { SUIVI.set(String(a.rank), { s: a.s }); toast('Statut mis à jour : ' + stLabel(a.s)); }
    else if (a.type === 'add_reserve') { addReserve(a.titre); toast('Idée ajoutée à la réserve'); }
    else if (a.type === 'open_in_editor') { if (role() === 'jaouad') toast('L’éditeur est réservé à l’ordinateur.', 'err'); else { location.hash = '#editeur'; close(); } }
    else if (a.type === 'open_source') window.open(a.url, '_blank', 'noopener,noreferrer');
    box.remove();
  }

  function botMsg(r, userText) {
    const m = el('div', 'cp-msg bot'); const body = el('div'); m.append(body);
    thread.append(m); const meta = el('div', 'cp-meta');
    meta.append(el('span', 'cp-tag draft', 'Brouillon IA'));
    if (r.label) meta.append(el('span', 'cp-tag verif', 'à vérifier'));
    m.append(meta);
    if (r.flagged) {
      const l = el('div', 'cp-lint'); l.setAttribute('role', 'alert');
      l.append(iconEl('triangle-alert'), document.createTextNode(' Ce brouillon enfreint encore les règles : ' + r.lint.problems.filter(p => p.level === 'bad').map(p => p.message).join(' ; ') + '. Ne l’utilise pas tel quel.'));
      m.append(l);
    }
    const srcs = (r.sources || []).filter(s => /^https:\/\//.test(s.url));
    if (srcs.length) {
      const box = el('div', 'cp-src'); srcs.slice(0, 5).forEach(s => { const a = el('a', '', s.url.replace(/^https:\/\//, '').slice(0, 48)); a.href = s.url; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.title = s.title; box.append(a); });
      m.append(box);
    } else if (r.label) m.append(el('div', 'hint', 'Aucune source enregistrée pour cette réponse.'));
    reveal(body, r.text, () => {
      const acts = el('div', 'cp-acts');
      const copy = el('button', 'btn sm ghost'); copy.type = 'button'; copy.append(iconEl('copy'), document.createTextNode(' Copier'));
      copy.onclick = async () => { try { await navigator.clipboard.writeText(r.text); toast('Copié'); } catch (_) { toast('Copie bloquée : sélectionne le texte', 'err'); } };
      const again = el('button', 'btn sm ghost'); again.type = 'button'; again.append(iconEl('refresh-cw'), document.createTextNode(' Régénérer'));
      again.onclick = () => submit(userText, true);
      const edit = el('button', 'btn sm ghost'); edit.type = 'button'; edit.append(iconEl('pencil'), document.createTextNode(' Modifier ma demande'));
      edit.onclick = () => { ta.value = userText; ta.focus(); };
      acts.append(copy, again, edit); m.append(acts);
      (r.actions || []).forEach(a => {
        const box = el('div', 'cp-action'); box.append(el('div', '', 'Proposition : ' + (ACTION_LABEL[a.type] ? ACTION_LABEL[a.type](a) : a.type)));
        const bt = el('div', 'btns'); const ok = el('button', 'btn sm pri'); ok.type = 'button'; ok.append(iconEl('check'), document.createTextNode(' Confirmer'));
        const no = el('button', 'btn sm ghost'); no.type = 'button'; no.textContent = 'Ignorer';
        ok.onclick = () => runAction(a, box); no.onclick = () => box.remove(); bt.append(ok, no); box.append(bt); m.append(box);
      });
      scroll();
    });
    scroll();
  }

  async function submit(text, regenerate) {
    text = (text || '').trim(); if (!text || state.busy) return;
    state.busy = true; send.disabled = true;
    userMsg(text); ta.value = '';
    const typing = el('div', 'cp-typing'); typing.append(iconEl('sparkles'), document.createTextNode(' Je réfléchis…')); thread.append(typing); scroll();
    const suivi = {}; try { const s = SUIVI.get(); for (const k of Object.keys(s)) if (s[k] && s[k].s) suivi[k] = { s: s[k].s }; } catch (_) {}
    const res = await API.chat({ task: state.task || 'libre', message: text, idea: state.ctx.rank, suivi });
    typing.remove();
    if (res.status === 200) { state.last = text; botMsg(res.json, text); }
    else if (res.status === 0) errMsg('Je ne peux pas joindre le studio. Ouvre-le depuis son adresse privée, connecté.');
    else if (res.status === 401) errMsg('Ta session a expiré. Recharge la page et entre ton code.');
    else errMsg(res.json.message || 'Une erreur est survenue (' + res.status + ').');
    state.busy = false; send.disabled = false; refreshBudget(); ta.focus();
  }

  async function refreshBudget() {
    const b = await API.chatBudget(); state.budget = b; paintHead();
    banner.hidden = !b || b.actif !== false ? true : false;
    banner.textContent = '';
    if (b && b.actif === false) banner.append(iconEl('info'), document.createTextNode(' L’assistant n’est pas encore activé : la clé du fournisseur d’IA doit être ajoutée côté serveur.'));
    return b;
  }

  async function open(prefill) {
    state.open = true; panel.classList.add('open'); fab.setAttribute('aria-expanded', 'true'); panel.removeAttribute('inert');
    paintSugg(); paintHead();
    if (!thread.dataset.loaded) {
      thread.dataset.loaded = '1';
      const h = await API.chatHistory();
      (h && h.messages || []).forEach(m => { if (m.role === 'user') thread.append(el('div', 'cp-msg user', m.content)); else thread.append(el('div', 'cp-msg bot', m.content)); });
      empty(); scroll();
    }
    refreshBudget();
    if (typeof prefill === 'string') ta.value = prefill;
    setTimeout(() => ta.focus(), 50);
  }
  function close() { state.open = false; panel.classList.remove('open'); fab.setAttribute('aria-expanded', 'false'); (matchMedia('(max-width: 819px)').matches ? tab : fab)?.focus(); }
  const toggle = () => (state.open ? close() : open());

  fab.onclick = () => open(); if (tab) tab.onclick = () => (state.open ? close() : open());
  closeBtn.onclick = close;
  clearBtn.onclick = async () => { await API.chatClear(); thread.textContent = ''; empty(); };
  form.onsubmit = e => { e.preventDefault(); submit(ta.value); };
  ta.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit(ta.value); } });
  ta.addEventListener('input', () => { ta.style.height = 'auto'; ta.style.height = Math.min(140, ta.scrollHeight) + 'px'; });
  addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'j') { e.preventDefault(); toggle(); }
    else if (e.key === 'Escape' && state.open) close();
  });
  document.addEventListener('copilot:context', e => COPILOT.setContext(e.detail || {}));

  const sectionTitle = () => (document.querySelector('main > section.on') || {}).dataset?.title || '';
  addEventListener('hashchange', () => { if (state.ctx.auto !== false) { state.ctx = { label: sectionTitle(), rank: null, auto: true }; paintHead(); } });
  state.ctx = { label: '', rank: null, auto: true };
  addEventListener('load', () => setTimeout(() => { if (state.ctx.auto) { state.ctx.label = sectionTitle(); paintHead(); } }, 50));

  window.COPILOT = {
    open, close,
    async ask({ task, message, idea }) { state.task = task || null; if (Number.isInteger(idea)) state.ctx.rank = idea; await open(); submit(message); },
    setContext(c) { state.ctx = { label: c.label || '', rank: Number.isInteger(c.rank) ? c.rank : null, auto: false }; paintHead(); },
    _state: state,
  };
  paintHead();
})();
