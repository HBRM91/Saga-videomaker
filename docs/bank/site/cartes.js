// Carte de partage WhatsApp : image carrée avec le fait clé, la source et le nom de Jaouad. Dessinée dans le navigateur.
(function () {
  const SIZE = 1080;
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

  async function draw(canvas, text, e, handle) {
    const c = canvas.getContext('2d'); canvas.width = canvas.height = SIZE;
    try { await document.fonts.load('700 64px "Source Serif 4"'); await document.fonts.load('600 32px Inter'); } catch (_) {}
    const bg = css('--bg'), ink = css('--ink'), acc = css('--acc'), accInk = css('--acc-ink'), gold = css('--gold-ink'), mute = css('--mute');
    c.fillStyle = bg; c.fillRect(0, 0, SIZE, SIZE);
    c.fillStyle = acc; c.fillRect(0, 0, SIZE, 150);
    c.fillStyle = accInk; c.textBaseline = 'middle'; c.font = '600 40px Inter, system-ui, sans-serif'; c.fillText('Chef Jaouad', 64, 75);
    c.textAlign = 'right'; c.font = '500 34px Inter, system-ui, sans-serif'; c.fillText(handle || '', SIZE - 64, 75); c.textAlign = 'left';
    let size = 78, lines;
    for (; size >= 40; size -= 4) { c.font = '700 ' + size + 'px "Source Serif 4", Georgia, serif'; lines = CARD.wrapLines(t => c.measureText(t).width, text, SIZE - 160); if (lines.length * size * 1.2 <= 600) break; }
    c.fillStyle = ink; c.textBaseline = 'top';
    const top = 210 + (600 - lines.length * size * 1.2) / 2; lines.forEach((l, i) => c.fillText(l, 80, top + i * size * 1.2));
    const src = CARD.sourceOf(e); c.textBaseline = 'alphabetic';
    c.fillStyle = mute; c.font = '500 32px Inter, system-ui, sans-serif'; c.fillText(src ? 'Source : ' + src.host : '', 80, 880);
    c.fillStyle = gold; c.font = '600 38px Inter, system-ui, sans-serif'; c.fillText('Envoie à quelqu’un qui achète ça.', 80, 960);
    c.fillStyle = acc; c.fillRect(80, 995, 120, 6);
  }

  window.CARTE = {
    async open(e) {
      const D = await STUDIO; const handle = (D.marque && D.marque.persona && D.marque.persona.handle) || '';
      const ov = el('div', 'carte-ov'); ov.setAttribute('role', 'dialog'); ov.setAttribute('aria-label', 'Carte de partage WhatsApp');
      const panel = el('div', 'carte-box'); const cv = el('canvas', 'carte-cv'); cv.setAttribute('aria-label', 'Aperçu de la carte');
      const ta = el('textarea'); ta.value = CARD.factOf(e); ta.rows = 4; ta.setAttribute('aria-label', 'Texte de la carte');
      const status = el('div', 'hint'); status.setAttribute('role', 'status');
      const bt = el('div', 'btns');
      const share = el('button', 'btn pri'); share.type = 'button'; withIcon(share, 'share-2', 'Partager');
      const dl = el('button', 'btn'); dl.type = 'button'; withIcon(dl, 'download', 'Télécharger');
      const close = el('button', 'btn ghost'); close.type = 'button'; withIcon(close, 'x', 'Fermer');
      bt.append(share, dl, close);
      panel.append(el('h3', '', 'Carte WhatsApp · idée n° ' + e.rank), cv, ta, status, bt); ov.append(panel); document.body.append(ov);
      const rules = D.ia.regles_controle;
      async function refresh() {
        await draw(cv, ta.value, e, handle);
        const bad = lintText(ta.value, rules).filter(r => r[0] === 'bad').map(r => r[1]);
        const ok = CARD.canShare(e) && !bad.length && ta.value.trim();
        share.disabled = dl.disabled = !ok;
        status.textContent = !CARD.canShare(e) ? 'Aucune source officielle enregistrée pour cette idée : la carte ne peut pas être partagée. Ajoute d’abord une source (onglet Sources).'
          : bad.length ? 'À corriger : ' + bad.join(' ; ') : 'Prête. Relis avant d’envoyer : le texte engage Jaouad.';
      }
      ta.addEventListener('input', refresh);
      const blob = () => new Promise(r => cv.toBlob(r, 'image/png'));
      dl.onclick = async () => { const a = el('a'); a.href = URL.createObjectURL(await blob()); a.download = CARD.fileName(e); a.click(); toast('Carte téléchargée'); };
      share.onclick = async () => {
        const f = new File([await blob()], CARD.fileName(e), { type: 'image/png' });
        if (navigator.canShare && navigator.canShare({ files: [f] })) { try { await navigator.share({ files: [f], text: 'Chef Jaouad' }); } catch (_) {} } else dl.onclick();
      };
      const shut = () => { ov.remove(); document.removeEventListener('keydown', onKey); };
      const onKey = ev => { if (ev.key === 'Escape') shut(); };
      document.addEventListener('keydown', onKey); close.onclick = shut; ov.addEventListener('click', ev => { if (ev.target === ov) shut(); });
      await refresh(); ta.focus();
    },
  };
})();
