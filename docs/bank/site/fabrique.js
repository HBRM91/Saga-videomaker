// Fabrique : fiches complètes préparées par l'assistant, étape par étape (agent côté Worker). Tout texte du modèle est affiché en texte, jamais en HTML.
(function () {
  'use strict';
  const PEND = 'studio.fabrique.pending';
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const usd = n => { n = Number(n) || 0; return n.toFixed(n < 0.01 ? 4 : 2).replace('.', ',') + ' $'; };
  const when = t => { try { return new Date(t).toLocaleString('fr-FR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }); } catch (_) { return ''; } };
  const ERR = {
    recette_inconnue: 'Cette fiche n’existe pas.', recette_interdite: 'Cette fiche n’est pas disponible pour ton profil.',
    sujet_manquant: 'Choisis une idée ou écris un sujet avant de lancer.', trop_rapide: 'Doucement : attends quelques secondes avant de relancer.',
    plafond: 'Le plafond de dépense de l’assistant est atteint pour le moment. Réessaie demain.', assistant_indisponible: 'L’assistant n’est pas encore activé sur le serveur.',
    etape_en_cours: 'Une étape est déjà en cours.'
  };
  const errText = res => (res.json && (ERR[res.json.error] || res.json.message)) || (res.status === 0 ? 'Je ne peux pas joindre le studio. Ouvre-le depuis son adresse privée, connecté.' : res.status === 401 ? 'Ta session a expiré. Recharge la page et entre ton code.' : 'Une erreur est survenue (' + res.status + ').');
  const unwrapRun = j => (j && (j.run || (j.id ? j : null))) || null;
  const SIZE = { texte: 'fab-txt', liste: 'fab-list', checklist: 'fab-check', tableau: 'fab-table' };

  function toText(sec) {
    const c = sec.contenu;
    if (sec.type === 'tableau' && c && c.colonnes) return [c.colonnes.join(' | '), ...(c.lignes || []).map(l => l.join(' | '))].join('\n');
    if (Array.isArray(c)) return c.map(x => (sec.type === 'checklist' ? '[ ] ' : '- ') + x).join('\n');
    return String(c == null ? '' : c);
  }
  function artefactText(a) {
    const out = [a.titre || ''];
    (a.sections || []).forEach(s => { out.push('', '## ' + s.titre, toText(s)); });
    const src = (a.sources || []).filter(s => /^https:\/\//.test(s.url)); if (src.length) { out.push('', '## Sources'); src.forEach(s => out.push('- ' + (s.title || '') + ' ' + s.url)); }
    out.push('', 'Brouillon IA à vérifier : relis avant de tourner ou de publier.');
    return out.join('\n');
  }

  MOUNT.fabrique = async sec => {
    const root = el('div', 'fab'); sec.append(root);
    const [data, studio] = await Promise.all([BANQUE, STUDIO, window.ROLE_READY]);
    const reserve = () => { let loc = []; try { loc = JSON.parse(localStorage.getItem('studio.reserve_ajout') || '[]'); } catch (_) {} return [...(studio.idees_reserve || []), ...loc]; };
    let recipes = null, apiStatus = 0, actif = true, runs = [], stopped = false, busy = false, view = 'home';

    const intro = el('div'); intro.append(el('h2', '', 'Fabrique'), el('p', 'lead', 'Choisis une fiche : l’assistant la prépare étape par étape. Tu relis, tu corriges, tu décides. Il ne valide ni ne publie jamais rien.'));
    const slot = el('div'); root.append(intro, slot);

    function banner(kind, text, icon) { const b = el('div', 'fab-banner ' + kind); b.setAttribute('role', kind === 'err' ? 'alert' : 'status'); b.append(iconEl(icon || 'info'), el('span', '', text)); return b; }

    async function load() {
      const r = await API.agentRecipes(); apiStatus = r.status;
      recipes = r.status === 200 ? (r.json.recipes || []) : null; actif = r.status === 200 && r.json.actif !== false;
      if (recipes && window.ROLE) recipes = recipes.filter(x => !x.roles || x.roles.includes(window.ROLE));
      if (r.status === 200) { const l = await API.agentList(); runs = l.status === 200 ? (l.json.runs || []) : []; }
    }

    // ---------- accueil ----------
    function home() {
      view = 'home'; intro.hidden = false; slot.textContent = '';
      if (recipes === null) {
        slot.append(banner('warn', 'La Fabrique fonctionne depuis l’adresse privée du studio, une fois connecté (et une fois la dernière mise à jour installée). Ici, tu peux déjà lire l’aide et la banque.', 'info'));
        const c = withIcon(el('button', 'btn'), 'sparkles', 'Ouvrir le copilote'); c.type = 'button'; c.onclick = () => window.COPILOT && COPILOT.open(); slot.append(c); return;
      }
      if (!actif) slot.append(banner('warn', 'L’assistant n’est pas encore activé : la clé du fournisseur d’IA doit être ajoutée côté serveur. Tu peux voir les fiches, mais pas les lancer.', 'info'));
      const grid = el('div', 'fab-grid');
      recipes.forEach(rc => {
        const c = el('article', 'fab-recipe'); c.dataset.recipe = rc.id;
        c.append(el('h3', '', rc.titre), el('p', '', rc.description || ''));
        const meta = el('div', 'hp-meta'); if (rc.etapes) meta.append(el('span', 'tag', (Array.isArray(rc.etapes) ? rc.etapes.length : rc.etapes) + ' étapes'));
        (rc.roles || []).forEach(r => meta.append(el('span', 'tag', r === 'jaouad' ? 'Jaouad' : 'Opérateur'))); c.append(meta);
        const b = withIcon(el('button', 'btn pri'), 'wand-sparkles', 'Créer'); b.type = 'button'; b.disabled = !actif; b.onclick = () => form(rc); c.append(b); grid.append(c);
      });
      slot.append(grid);
      slot.append(el('h3', '', 'Mes dernières fiches'));
      if (!runs.length) slot.append(el('div', 'empty', 'Rien pour l’instant. Crée ta première fiche ci-dessus.'));
      runs.forEach(r => {
        const row = el('div', 'fab-run'); const t = el('div', 'fab-run-t');
        t.append(el('b', '', r.titre || r.recipe), el('small', '', ((recipes.find(x => x.id === r.recipe) || {}).titre || r.recipe) + ' · ' + when(r.updated || r.created) + ' · ' + (r.statut === 'termine' ? 'terminée' : r.statut === 'erreur' ? 'en erreur' : 'à reprendre')));
        const open = el('button', 'btn sm'); open.type = 'button'; open.textContent = r.statut === 'en_cours' ? 'Reprendre' : 'Ouvrir'; open.onclick = () => openRun(r.id);
        const del = el('button', 'cp-icbtn'); del.type = 'button'; del.setAttribute('aria-label', 'Supprimer cette fiche'); del.title = 'Supprimer'; del.append(iconEl('trash-2'));
        del.onclick = async () => { if (!confirm('Supprimer cette fiche ?')) return; const d = await API.agentDelete(r.id); if (d.status === 200 || d.status === 204) { runs = runs.filter(x => x.id !== r.id); home(); } else toast(errText(d), 'err'); };
        row.append(t, open, del); slot.append(row);
      });
    }

    // ---------- formulaire ----------
    function picker(preset) {
      const wrap = el('div', 'fab-pick'); const search = el('input'); search.type = 'search'; search.placeholder = 'Chercher une idée (miel, huile, Ramadan…)'; search.setAttribute('aria-label', 'Chercher une idée');
      const sel = el('select'); sel.size = 6; sel.setAttribute('aria-label', 'Idée choisie');
      const all = [...data.map(e => ({ v: 'rank:' + e.rank, l: 'n°' + e.rank + ' · ' + e.idea.working_title, g: 'Banque', k: (e.idea.working_title || '').toLowerCase() })),
        ...reserve().map(r => ({ v: String(r.id).startsWith('ia-') ? 'libre:' + r.titre : 'reserve:' + r.id, l: r.titre, g: 'Réserve', k: (r.titre + ' ' + (r.categorie || '')).toLowerCase() }))];
      const paint = () => {
        const v = search.value.trim().toLowerCase(); const keep = sel.value; sel.textContent = '';
        ['Banque', 'Réserve'].forEach(g => { const og = el('optgroup'); og.label = g; all.filter(x => x.g === g && (!v || x.k.includes(v))).slice(0, 60).forEach(x => og.append(new Option(x.l, x.v))); if (og.children.length) sel.append(og); });
        if (keep) sel.value = keep;
      };
      search.addEventListener('input', paint); paint();
      if (preset) {
        const k = preset.rank != null ? 'rank:' + preset.rank : preset.reserve ? 'reserve:' + preset.reserve : preset.libre ? 'libre:' + preset.libre : null;
        if (k) { if (![...sel.options].some(o => o.value === k)) { const x = all.find(y => y.v === k) || { v: k, l: preset.libre || k }; sel.prepend(new Option(x.l, x.v)); } sel.value = k; }
      }
      wrap.append(search, sel);
      return { node: wrap, get() { const v = sel.value; if (!v) return {}; const [k, ...r] = v.split(':'); const val = r.join(':'); return k === 'rank' ? { rank: Number(val) } : k === 'reserve' ? { reserve: val } : { input: val }; } };
    }
    function form(rc, preset) {
      view = 'form'; intro.hidden = false; slot.textContent = '';
      const back = withIcon(el('button', 'btn sm ghost'), 'chevron-left', 'Toutes les fiches'); back.type = 'button'; back.onclick = async () => { await load(); home(); };
      slot.append(back, el('h3', '', rc.titre), el('p', 'lead', rc.description || ''));
      const f = el('form', 'fab-form'); const getters = [];
      (rc.champs || []).forEach(ch => {
        const id = 'fab-' + rc.id + '-' + ch.id; const row = el('div', 'fab-field'); const lab = el('label', '', ch.label + (ch.requis ? '' : ' (facultatif)')); lab.htmlFor = id; row.append(lab);
        if (ch.type === 'idee') { const p = picker(preset); row.append(p.node); getters.push(() => p.get()); }
        else if (ch.type === 'choix') {
          const s = el('select'); s.id = id; (ch.options || []).forEach(o => { const v = typeof o === 'object' ? o.value : o, l = typeof o === 'object' ? (o.label || o.value) : o; s.append(new Option(String(l), String(v))); }); row.append(s);
          getters.push(() => ({ choix: /^\d+$/.test(s.value) ? Number(s.value) : s.value }));
        } else { const t = el('textarea'); t.id = id; t.rows = 3; t.maxLength = 2000; row.append(t); getters.push(() => (t.value.trim() ? { input: t.value.trim() } : {})); }
        if (ch.aide) row.append(el('small', 'hint', ch.aide)); f.append(row);
      });
      const go = withIcon(el('button', 'btn pri big'), 'wand-sparkles', 'Lancer la fabrication'); go.type = 'submit'; f.append(go);
      f.append(el('p', 'hint', 'Compte 30 à 60 secondes et quelques centimes. Le résultat est un brouillon à relire.'));
      f.onsubmit = async e => {
        e.preventDefault(); if (busy) return;
        const body = { recipe: rc.id }; getters.forEach(g => { const v = g(); if (v.input && body.input) v.input = body.input + '\n' + v.input; Object.assign(body, v); });
        const suivi = {}; try { const s = SUIVI.get(); for (const k of Object.keys(s)) if (s[k] && s[k].s) suivi[k] = { s: s[k].s }; } catch (_) {} body.suivi = suivi;
        busy = true; go.disabled = true; const r = await API.agentCreate(body); busy = false; go.disabled = false;
        if (r.status !== 201 && r.status !== 200) { toast(errText(r), 'err'); return; }
        const run = unwrapRun(r.json); if (!run) { toast('Réponse inattendue du serveur.', 'err'); return; }
        drive(run, rc);
      };
      slot.append(f);
    }

    // ---------- exécution pas à pas ----------
    function stepIcon(etat) { return etat === 'fait' ? 'circle-check' : etat === 'erreur' ? 'circle-x' : etat === 'en_cours' ? 'refresh-cw' : 'pause'; }
    function paintSteps(box, run) {
      box.textContent = '';
      (run.etapes || []).forEach(s => {
        const li = el('li', 'fab-step ' + s.etat); const ic = iconEl(stepIcon(s.etat)); if (s.etat === 'en_cours') ic.classList.add('spin');
        const t = el('div'); t.append(el('b', '', s.label || s.id)); if (s.resume) t.append(el('small', '', s.resume));
        li.append(ic, t); box.append(li);
      });
    }
    async function drive(run, rc) {
      view = 'run'; intro.hidden = true; stopped = false; slot.textContent = '';
      const head = el('div', 'fab-runhead'); const t = el('h3', '', run.titre || (rc && rc.titre) || 'Fiche en préparation'); head.append(t);
      const stop = withIcon(el('button', 'btn sm ghost'), 'pause', 'Mettre en pause'); stop.type = 'button'; stop.onclick = () => { stopped = true; stop.disabled = true; }; head.append(stop);
      const steps = el('ol', 'fab-steps'); steps.setAttribute('aria-live', 'polite'); const msg = el('div'); slot.append(head, steps, msg);
      paintSteps(steps, run);
      while (run.statut === 'en_cours' && !stopped) {
        const nxt = (run.etapes || []).find(s => s.etat === 'attente' || s.etat === 'en_cours'); if (nxt) { nxt.etat = 'en_cours'; paintSteps(steps, run); }
        const r = await API.agentStep(run.id);
        if (r.status === 409) { await sleep(1500); const g = await API.agentGet(run.id); const u = g.status === 200 && unwrapRun(g.json); if (u) { run = u; paintSteps(steps, run); } continue; }
        if (r.status !== 200) {
          msg.textContent = ''; msg.append(banner('err', errText(r), 'triangle-alert'));
          const again = withIcon(el('button', 'btn sm'), 'refresh-cw', 'Réessayer'); again.type = 'button'; again.onclick = () => drive(run, rc);
          const bk = el('button', 'btn sm ghost'); bk.type = 'button'; bk.textContent = 'Retour aux fiches'; bk.onclick = async () => { await load(); home(); }; const b = el('div', 'btns'); b.append(again, bk); msg.append(b); return;
        }
        run = unwrapRun(r.json) || run; paintSteps(steps, run); if (r.json.done) break;
      }
      if (stopped) { msg.append(banner('warn', 'Fabrication en pause. Tu peux la reprendre depuis « Mes dernières fiches ».', 'info')); const bk = el('button', 'btn sm'); bk.type = 'button'; bk.textContent = 'Retour aux fiches'; bk.onclick = async () => { await load(); home(); }; msg.append(bk); return; }
      if (run.statut === 'erreur' || !run.artefact) { msg.append(banner('err', run.message || 'La fabrication a échoué. Aucune dépense inutile : tu peux relancer.', 'triangle-alert')); const bk = el('button', 'btn sm'); bk.type = 'button'; bk.textContent = 'Retour aux fiches'; bk.onclick = async () => { await load(); home(); }; msg.append(bk); return; }
      show(run);
    }
    async function openRun(id) {
      const g = await API.agentGet(id); const run = g.status === 200 && unwrapRun(g.json); if (!run) { toast(errText(g), 'err'); return; }
      if (run.statut === 'en_cours') drive(run); else if (run.artefact) show(run); else drive(run);
    }

    // ---------- fiche terminée ----------
    function sectionNode(run, s) {
      const card = el('article', 'fab-sec'); card.dataset.sec = s.id; const h = el('div', 'fab-sec-h'); h.append(el('h4', '', s.titre));
      const cp = copyBtn('Copier', () => toText(s)); h.append(cp); card.append(h);
      const c = s.contenu; const body = el('div', SIZE[s.type] || 'fab-txt');
      if (s.type === 'tableau' && c && c.colonnes) {
        const wrap = el('div', 'fab-tw'); const tb = el('table'); const th = el('thead'); const tr = el('tr'); c.colonnes.forEach(x => tr.append(el('th', '', x))); th.append(tr); tb.append(th);
        const bd = el('tbody'); (c.lignes || []).forEach(l => { const r = el('tr'); l.forEach(x => r.append(el('td', '', String(x)))); bd.append(r); }); tb.append(bd); wrap.append(tb); body.append(wrap);
      } else if (Array.isArray(c)) {
        const l = el('ul'); const key = 'studio.fabrique.check.' + run.id + '.' + s.id; let done = []; try { done = JSON.parse(localStorage.getItem(key) || '[]'); } catch (_) {}
        c.forEach((x, i) => { const li = el('li'); if (s.type === 'checklist') { const lab = el('label'); const cb = el('input'); cb.type = 'checkbox'; cb.checked = done.includes(i); cb.onchange = () => { const d = new Set(done); cb.checked ? d.add(i) : d.delete(i); done = [...d]; try { localStorage.setItem(key, JSON.stringify(done)); } catch (_) {} }; lab.append(cb, el('span', '', String(x))); li.append(lab); } else li.textContent = String(x); l.append(li); });
        body.append(l);
      } else body.append(el('p', '', String(c == null ? '' : c)));
      card.append(body); return card;
    }
    function show(run) {
      view = 'art'; intro.hidden = true; slot.textContent = ''; const a = run.artefact; const art = el('div', 'fab-art'); art.id = 'fab-art';
      const bar = el('div', 'fab-bar');
      const back = withIcon(el('button', 'btn sm ghost'), 'chevron-left', 'Toutes les fiches'); back.type = 'button'; back.onclick = async () => { await load(); home(); };
      const all = copyBtn('Tout copier', () => artefactText(a)); const pr = withIcon(el('button', 'btn sm ghost'), 'printer', 'Imprimer'); pr.type = 'button'; pr.onclick = () => window.print();
      const re = withIcon(el('button', 'btn sm ghost'), 'refresh-cw', 'Refaire'); re.type = 'button';
      re.onclick = async () => { const rc = (recipes || []).find(x => x.id === run.recipe); if (!rc) return; const body = { recipe: run.recipe }; const sj = run.sujet || {}; if (rc.sujet !== false) { if (sj.type === 'banque' && sj.rank != null) body.rank = sj.rank; else if (sj.type === 'reserve' && sj.id) body.reserve = sj.id; else body.input = sj.titre || ''; } if (run.choix != null) body.choix = run.choix; const r = await API.agentCreate(body); if (r.status === 201 || r.status === 200) { const n = unwrapRun(r.json); if (n) drive(n, rc); } else toast(errText(r), 'err'); };
      bar.append(back, all, pr, re); slot.append(bar);
      art.append(el('h3', 'fab-title', a.titre || run.titre || 'Fiche'));
      const tags = el('div', 'cp-meta'); tags.append(el('span', 'cp-tag draft', 'Brouillon IA'), el('span', 'cp-tag verif', a.label || 'à vérifier')); if (a.usage) tags.append(el('span', 'cp-tag', 'Coût : ' + usd(a.usage.usd))); art.append(tags);
      if (a.flagged || (a.lint && a.lint.ok === false)) { const l = el('div', 'cp-lint'); l.setAttribute('role', 'alert'); l.append(iconEl('triangle-alert'), document.createTextNode(' Ce brouillon enfreint encore des règles : ' + ((a.lint && a.lint.problems) || []).filter(p => p.level === 'bad' || !p.level).map(p => p.message || p).join(' ; ') + '. Ne l’utilise pas tel quel.')); art.append(l); }
      (a.sections || []).filter(s => s.id !== 'sources').forEach(s => art.append(sectionNode(run, s)));
      const src = (a.sources || []).filter(s => /^https:\/\//.test(s.url));
      const sb = el('article', 'fab-sec'); sb.append(el('div', 'fab-sec-h', '')); sb.firstChild.append(el('h4', '', 'Sources'));
      if (src.length) { const l = el('ul', 'fab-srcs'); src.forEach(s => { const li = el('li'); const x = el('a', '', s.title || s.url.replace(/^https:\/\//, '')); x.href = s.url; x.target = '_blank'; x.rel = 'noopener noreferrer'; li.append(x); l.append(li); }); sb.append(l); }
      else sb.append(el('p', 'hint', 'Aucune source enregistrée : ne rien affirmer sans source officielle.'));
      art.append(sb); art.append(el('p', 'hint', 'Brouillon écrit par l’assistant : relis tout, vérifie les sources, valide toi-même. Rien n’est publié.'));
      slot.append(art);
    }

    function pending() {
      let p = null; try { p = JSON.parse(sessionStorage.getItem(PEND) || 'null'); sessionStorage.removeItem(PEND); } catch (_) {}
      if (!p || !recipes) return; const rc = recipes.find(x => x.id === 'dossier_tournage') || recipes[0]; if (rc && actif) form(rc, p);
    }
    await load(); home(); pending();
    document.addEventListener('fabrique:pending', async () => { if (!recipes) await load(); pending(); });
    document.addEventListener('route', async e => { if (e.detail.id === 'fabrique' && view === 'home') { await load(); home(); pending(); } });
  };
})();
