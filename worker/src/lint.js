// Port des règles de contrôle (docs/studio/studio.json -> ia.regles_controle).
// Même logique que saga/studio.py::check_text (problèmes « bad ») et studio.js::lintText (absolus = « warn »).
const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const has = (low, t) => new RegExp('(?<![\\p{L}\\p{N}])' + esc(t.toLowerCase()) + '(?![\\p{L}\\p{N}])', 'u').test(low);

export function loadRules(files) {
  const f = files && files['studio.json'];
  if (!f || !f.body) throw new Error('studio.json absent du paquet');
  return JSON.parse(f.body).ia.regles_controle;
}

export function lintText(text, rules, kind) {
  const problems = [];
  const low = String(text).toLowerCase();
  if (kind === 'reel') {
    const words = text.trim() ? text.trim().split(/\s+/).length : 0;
    if (words > rules.mots_max) problems.push({ level: 'bad', code: 'mots', message: `${words} mots (maximum ${rules.mots_max} pour un script réflexe)` });
    const first = text.trim().split(/\n/)[0] || '';
    if (/[?؟]/.test(first)) problems.push({ level: 'bad', code: 'accroche_question', message: 'L’accroche est une question : préfère une affirmation ou un objet' });
  }
  for (const t of rules.termes_sante) if (has(low, t)) problems.push({ level: 'bad', code: 'sante', term: t, message: `Promesse de santé : « ${t} »` });
  for (const u of rules.unites_interdites) if (has(low, u)) problems.push({ level: 'bad', code: 'unite', term: u, message: `Unité non marocaine : ${u} (utilise °C, g/kg, ml/L, dirhams)` });
  for (const b of rules.marques_a_eviter) if (has(low, b)) problems.push({ level: 'bad', code: 'marque', term: b, message: `Marque nommée : ${b}` });
  for (const a of rules.absolus || []) if (has(low, a)) problems.push({ level: 'warn', code: 'absolu', message: `Mot absolu « ${a} » : sois prudent ou sourcé` });
  return { ok: !problems.some(p => p.level === 'bad'), problems };
}
