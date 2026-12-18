// Mode Jaouad : « Aujourd'hui » (français, mobile d'abord). Toute décision de validation vient d'un bouton de Jaouad.
(function () {
const STEPS = [['film', 'Tourner'], ['read', 'Lire'], ['record', 'M’enregistrer'], ['validate', 'Valider']];
const today = () => new Date().toISOString().slice(0, 10);
const fmt = s => String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(Math.floor(s % 60)).padStart(2, '0');
const clsBig = (c) => 'btn big ' + (c || '');
function bigBtn(label, iconName, fn, cls) { const b = withIcon(el('button', clsBig(cls)), iconName, label); b.type = 'button'; b.onclick = fn; return b; }

MOUNT.aujourdhui = async sec => {
  const data = await BANQUE;
  const root = el('div', 'jr'); sec.append(root);
  let step = 'home', rank = null, showFr = false, ptSize = 30, ptSpeed = 40, scrolling = false, raf = 0;
  const rec = { state: 'idle', blob: null, url: '', ext: 'webm', msg: '', t0: 0, timer: 0, mr: null, stream: null };

  const entry = () => (rank != null ? data.find(e => e.rank === rank) : null) || JL.nextToShoot(data, SUIVI.get());
  const filmKey = e => 'studio.jaouad.film.' + e.rank;
  const filmDone = e => { try { return JSON.parse(localStorage.getItem(filmKey(e)) || '[]'); } catch (_) { return []; } };
  function go(s, r) { stopScroll(); step = s; if (r !== undefined) rank = r; render(); window.scrollTo(0, 0); }
  function stopScroll() { scrolling = false; cancelAnimationFrame(raf); }

  function stepper(e) {
    const nav = el('nav', 'jsteps'); nav.setAttribute('aria-label', 'Étapes');
    STEPS.forEach(([id, label], i) => {
      const b = el('button', 'jstep' + (step === id ? ' on' : '')); b.type = 'button';
      b.append(el('span', 'num', String(i + 1)), document.createTextNode(label));
      if (step === id) b.setAttribute('aria-current', 'step');
      b.onclick = () => go(id, e.rank); nav.append(b);
    });
    return nav;
  }
  function titleBlock(e) {
    const t = el('div', 'jtitle'); t.append(el('small', '', 'Vidéo n°' + e.rank), el('h2', '', e.idea.working_title));
    return t;
  }

  function premiersPas(into) {
    let gone = false; try { gone = localStorage.getItem('studio.premiers_pas') === '1'; } catch (_) {}
    if (gone) return;
    (window.GUIDE ? GUIDE.aide : Promise.resolve(null)).then(A => {
      const steps = (A && A.demarrage) || [
        { titre: 'Ouvre Aujourd’hui', texte: 'Tu vois la prochaine vidéo à tourner.' },
        { titre: 'Filme, lis, enregistre', texte: 'Suis les quatre étapes : Tourner, Lire, M’enregistrer, Valider.' },
        { titre: 'Valide toi-même', texte: 'Rien n’est publié sans ton accord.' }];
      const c = el('div', 'jr-card premiers-pas'); c.append(el('small', 'kicker', 'Premiers pas'), el('h3', '', 'Comment ça marche, en 3 étapes'));
      const ol = el('ol'); steps.forEach(s => { const li = el('li'); li.append(el('b', '', s.titre + ' : '), document.createTextNode(s.texte)); ol.append(li); }); c.append(ol);
      const bt = el('div', 'btns'); const man = withIcon(el('a', 'btn sm'), 'book-open', 'Lire le manuel'); man.href = '#aide';
      const ok = el('button', 'btn sm ghost', 'Compris, masquer'); ok.type = 'button'; ok.onclick = () => { try { localStorage.setItem('studio.premiers_pas', '1'); } catch (_) {} c.remove(); };
      bt.append(man, ok); c.append(bt); into.append(c);
    });
  }

  function home() {
    const e = entry();
    if (!e) { root.append(el('h2', '', 'Aujourd’hui'), el('div', 'empty', 'Rien à tourner pour l’instant. Tout est filmé, validé ou en attente de relecture. Ouvre la Banque pour choisir une idée.')); return; }
    const hook = e.script.hook_title && e.script.hook_title.fr;
    const card = el('div', 'jr-card tonight');
    card.append(el('small', 'kicker', 'À tourner maintenant'), el('h2', '', e.idea.working_title));
    if (hook) card.append(el('p', 'jhook', hook));
    card.append(el('p', 'hint', e.idea.why_it_works || ''));
    const pr = el('div', 'preuve'); pr.append(el('b', '', 'Ton plan réel : '), document.createTextNode(e.idea.preuve_reelle || 'Filme le produit réel avec son étiquette lisible.')); card.append(pr);
    card.append(bigBtn('Je commence', 'clapperboard', () => go('film', e.rank), 'pri'));
    root.append(el('h2', '', 'Aujourd’hui'), card);
    const pp = el('div'); root.append(pp); premiersPas(pp);
    const next = JL.queue(data, SUIVI.get(), 4).filter(x => x.rank !== e.rank).slice(0, 3);
    if (next.length) {
      root.append(el('h3', '', 'Ensuite'));
      next.forEach(n => { const r = el('button', 'jnext'); r.type = 'button';
        r.append(el('span', '', 'n°' + n.rank + ' · ' + n.idea.working_title), iconEl('chevron-right')); r.onclick = () => { rank = n.rank; render(); }; root.append(r); });
    }
  }

  function film(e) {
    root.append(stepper(e), titleBlock(e));
    const items = JL.filmChecklist(e), done = filmDone(e);
    const box = el('div', 'jr-card'); box.append(el('h3', '', 'Je filme'));
    const ok = el('button', clsBig('pri')); ok.type = 'button';
    const refresh = () => { ok.disabled = !done[0]; };
    withIcon(ok, 'check', 'C’est filmé');
    items.forEach((t, i) => {
      const l = el('label', 'jcheck'); const c = document.createElement('input'); c.type = 'checkbox'; c.checked = !!done[i];
      c.onchange = () => { done[i] = c.checked; localStorage.setItem(filmKey(e), JSON.stringify(done)); refresh(); };
      l.append(c, el('span', '', t)); box.append(l);
    });
    ok.onclick = () => { SUIVI.set(String(e.rank), { s: 'filme', date: today() }); toast('Noté : filmé'); go('read', e.rank); };
    refresh(); box.append(ok, el('p', 'hint', 'Coche au moins le plan réel pour continuer.'));
    root.append(box);
  }

  function read(e) {
    root.append(stepper(e), titleBlock(e));
    root.append(el('div', 'jr-note', 'Ce texte est un brouillon : reformule avec tes mots, en darija mélangé de français, avant d’enregistrer.'));
    const pr = el('div', 'prompt'); pr.tabIndex = 0; pr.setAttribute('aria-label', 'Téléprompteur');
    pr.style.setProperty('--pt', ptSize + 'px');
    JL.promptLines(e).forEach(l => {
      const d = el('div', 'pline'); d.append(el('div', 'ar', l.text));
      if (l.onScreen) d.append(el('div', 'hint', 'À l’écran : ' + l.onScreen));
      if (showFr && l.fr) d.append(el('div', 'fr', l.fr));
      pr.append(d);
    });
    pr.append(el('div', 'pend'));
    const ctrl = el('div', 'jctrl');
    const play = bigBtn('Défiler', 'play', () => {
      if (scrolling) { stopScroll(); withIcon(play, 'play', 'Défiler'); return; }
      scrolling = true; let last = performance.now(), pos = pr.scrollTop;
      const tick = now => { if (!scrolling) return; pos += ptSpeed * (now - last) / 1000; pr.scrollTop = pos; last = now; raf = requestAnimationFrame(tick); };
      raf = requestAnimationFrame(tick); withIcon(play, 'pause', 'Pause');
    }, 'pri');
    const sp = document.createElement('input'); sp.type = 'range'; sp.min = 10; sp.max = 120; sp.value = ptSpeed; sp.setAttribute('aria-label', 'Vitesse de défilement'); sp.oninput = () => { ptSpeed = +sp.value; };
    const sz = (d) => { ptSize = Math.max(20, Math.min(56, ptSize + d)); pr.style.setProperty('--pt', ptSize + 'px'); };
    const mk = (t, fn) => { const b = el('button', 'btn sm', t); b.type = 'button'; b.onclick = fn; return b; };
    const fr = mk(showFr ? 'Masquer le repère FR' : 'Repère FR', () => { stopScroll(); showFr = !showFr; render(); });
    ctrl.append(play, el('label', 'jspeed', 'Vitesse'), sp, mk('Texte −', () => sz(-4)), mk('Texte +', () => sz(4)), fr);
    root.append(pr, ctrl, bigBtn('J’ai lu, je m’enregistre', 'mic', () => go('record', e.rank)));
  }

  function recordUi(e) {
    root.append(stepper(e), titleBlock(e));
    const box = el('div', 'jr-card'); box.append(el('h3', '', 'Je m’enregistre'));
    box.append(el('p', 'hint', 'Ta voix reste sur ton téléphone : tu télécharges le fichier, puis tu l’envoies à l’équipe.'));
    if (!navigator.mediaDevices || !window.MediaRecorder) box.append(el('div', 'jr-note err', 'Ce navigateur ne sait pas enregistrer. Utilise Chrome ou Safari à jour.'));
    else {
      const time = el('div', 'jtime', rec.state === 'recording' ? fmt((Date.now() - rec.t0) / 1000) : '00:00'); time.id = 'jtime'; box.append(time);
      if (rec.msg) box.append(el('div', 'jr-note err', rec.msg));
      if (rec.state === 'idle') box.append(bigBtn(rec.blob ? 'Recommencer' : 'Enregistrer', 'mic', startRec, 'pri'));
      if (rec.state === 'recording') box.append(bigBtn('Arrêter', 'pause', stopRec, 'pri'));
      if (rec.blob && rec.state === 'idle') {
        const a = document.createElement('audio'); a.controls = true; a.src = rec.url; a.className = 'jaudio'; box.append(a);
        const dl = withIcon(el('a', clsBig()), 'download', 'Télécharger ma voix'); dl.href = rec.url; dl.download = 'voix_' + e.rank + '.' + rec.ext; box.append(dl);
        box.append(bigBtn('C’est bon, je passe à la validation', 'check', () => go('validate', e.rank), 'pri'));
      }
    }
    root.append(box);
  }
  async function startRec() {
    rec.msg = '';
    try { rec.stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch (_) { rec.msg = 'Le micro est refusé ou introuvable. Autorise le micro dans ton navigateur, puis réessaie.'; render(); return; }
    const mime = ['audio/mp4', 'audio/webm;codecs=opus', 'audio/webm'].find(t => MediaRecorder.isTypeSupported(t)) || '';
    const chunks = []; rec.mr = new MediaRecorder(rec.stream, mime ? { mimeType: mime } : {});
    rec.mr.ondataavailable = ev => { if (ev.data && ev.data.size) chunks.push(ev.data); };
    rec.mr.onstop = () => {
      const type = (rec.mr.mimeType || mime || 'audio/webm').split(';')[0];
      rec.blob = new Blob(chunks, { type }); rec.ext = type.includes('mp4') ? 'm4a' : 'webm';
      if (rec.url) URL.revokeObjectURL(rec.url); rec.url = URL.createObjectURL(rec.blob);
      rec.stream.getTracks().forEach(t => t.stop()); rec.state = 'idle'; clearInterval(rec.timer); render();
    };
    rec.mr.start(); rec.state = 'recording'; rec.t0 = Date.now();
    rec.timer = setInterval(() => { const t = document.getElementById('jtime'); if (t) t.textContent = fmt((Date.now() - rec.t0) / 1000); }, 250); render();
  }
  function stopRec() { if (rec.mr && rec.mr.state !== 'inactive') rec.mr.stop(); }

  function validate(e) {
    root.append(stepper(e), titleBlock(e));
    const box = el('div', 'jr-card'); box.append(el('h3', '', 'Je valide'));
    box.append(el('p', 'hint', 'Seul toi décides : « Je valide » marque la vidéo comme validée par Jaouad.'));
    const ta = document.createElement('textarea'); ta.placeholder = 'Si quelque chose est à corriger, écris-le ici (obligatoire pour « À corriger »).'; ta.setAttribute('aria-label', 'Note de correction');
    const okB = bigBtn('Je valide', 'circle-check', () => { SUIVI.set(String(e.rank), { s: 'valide', date: today() }); toast('Validé, bravo'); rank = null; go('home'); }, 'pri');
    const koB = bigBtn('À corriger', 'triangle-alert', () => { SUIVI.set(String(e.rank), { s: 'monte', note: 'À corriger : ' + ta.value.trim(), date: today() }); toast('Noté : à corriger'); rank = null; go('home'); });
    koB.disabled = true; ta.oninput = () => { koB.disabled = !ta.value.trim(); };
    box.append(ta, okB, koB); root.append(box);
  }

  function render() {
    root.textContent = '';
    const e = entry();
    if (step === 'home' || !e) { step = e ? step : 'home'; return home(); }
    ({ film, read, record: recordUi, validate })[step](e);
  }
  render();
  document.addEventListener('suivi:sync', () => { if (step === 'home') render(); });
};
})();
