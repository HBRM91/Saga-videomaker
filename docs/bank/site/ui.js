// Icônes (sprite Lucide), toasts, thème
(function () {
  const NS = 'http://www.w3.org/2000/svg';
  window.icon = (name, cls) => `<svg class="ic${cls ? ' ' + cls : ''}" aria-hidden="true" focusable="false"><use href="icons.svg#${name}"/></svg>`;
  window.iconEl = name => {
    const s = document.createElementNS(NS, 'svg'); s.setAttribute('class', 'ic'); s.setAttribute('aria-hidden', 'true'); s.setAttribute('focusable', 'false');
    const u = document.createElementNS(NS, 'use'); u.setAttribute('href', 'icons.svg#' + name); s.append(u); return s;
  };
  window.withIcon = (node, name, text) => { node.textContent = ''; node.append(iconEl(name)); if (text) node.append(document.createTextNode(' ' + text)); return node; };
  window.toast = (msg, kind) => {
    let box = document.getElementById('toasts');
    if (!box) { box = document.createElement('div'); box.id = 'toasts'; box.setAttribute('role', 'status'); box.setAttribute('aria-live', 'polite'); document.body.append(box); }
    const t = document.createElement('div'); t.className = 'toast' + (kind ? ' ' + kind : ''); t.textContent = msg; box.append(t);
    setTimeout(() => t.remove(), 3200);
  };
  window.addReserve = titre => {
    let l = []; try { l = JSON.parse(localStorage.getItem('studio.reserve_ajout') || '[]'); } catch (_) {}
    l.push({ id: 'ia-' + (l.length + 1), titre: String(titre).slice(0, 120), serie: 'reflexe', peur: 'Idée du sous-chef', preuve: 'À définir avec Jaouad : quel plan réel filmer ?', a_verifier: 'Source officielle à trouver avant d’écrire.', linkedin: 'À définir', vague: 1 });
    localStorage.setItem('studio.reserve_ajout', JSON.stringify(l));
  };
  window.THEME = {
    get() { return localStorage.getItem('studio.theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); },
    set(v) {
      localStorage.setItem('studio.theme', v); document.documentElement.dataset.theme = v === 'dark' ? 'dark' : 'light';
      const m = document.querySelector('meta[name=theme-color]'); if (m) m.content = v === 'dark' ? '#16120F' : '#7B1E3A';
    },
    toggle() { this.set(this.get() === 'dark' ? 'light' : 'dark'); }
  };
})();
