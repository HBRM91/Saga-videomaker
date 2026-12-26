// Outils déterministes de l'étape « lecture » : idée, sources et suivi sont lus dans les fichiers du studio, jamais inventés.
import { sanitizeSuivi } from './chat.js';

const cache = new WeakMap();
function parsed(files, name, dflt) {
  const f = files && files[name];
  if (!f || !f.body) return dflt;
  if (!cache.has(f)) { try { cache.set(f, JSON.parse(f.body)); } catch { cache.set(f, dflt); } }
  return cache.get(f);
}
export const studioOf = files => parsed(files, 'studio.json', {});
export const banqueOf = files => { const b = parsed(files, 'banque.json', []); return Array.isArray(b) ? b : []; };

export const isHttps = u => typeof u === 'string' && u.length <= 500 && /^https:\/\/[^\s]+$/.test(u);
const host = u => { try { return new URL(u).hostname; } catch { return ''; } };
const cut = (s, n) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, n);

function dedupe(list) {
  const seen = new Set(); const out = [];
  for (const s of list) if (isHttps(s.url) && !seen.has(s.url)) { seen.add(s.url); out.push({ title: cut(s.title, 160), url: s.url }); }
  return out.slice(0, 8);
}
const officialRefs = studio => dedupe((studio.references_officielles || []).map(r => ({ title: r.nom, url: r.url })));

function sourcesBlock(sources, banque) {
  if (!sources.length) return 'Aucune source enregistrée pour ce sujet : écris « à sourcer » pour tout fait, sans rien affirmer.';
  const head = banque
    ? 'Sources enregistrées pour cette idée (noms de sites seulement ; n’écris aucune URL) :'
    : 'Références officielles générales (elles ne prouvent pas un fait précis du sujet ; n’écris aucune URL) :';
  return head + '\n' + sources.map(s => '- ' + (banque ? host(s.url) : `${s.title} (${host(s.url)})`)).join('\n');
}

// Lit le sujet d'une recette à sujet. Renvoie { error } si l'idée demandée n'existe pas.
export function readSubject({ files, rank, reserve, input }) {
  const studio = studioOf(files);
  let sujet; let lines; let sources;
  if (rank != null) {
    const e = banqueOf(files).find(x => x.rank === rank);
    if (!e || !e.idea) return { error: 'sujet_introuvable' };
    const i = e.idea;
    sujet = { type: 'banque', rank, titre: cut(i.working_title, 160) };
    const ref = (e.script?.fr_reference || []).join(' ');
    lines = [`Sujet : ${i.working_title} (banque n° ${rank})`, i.series_fr && `Série : ${i.series_fr}`, i.angle && `Angle : ${cut(i.angle, 400)}`, i.peur && `Peur visée : ${i.peur}`,
      i.claim_risk && `Risque d’affirmation : ${i.claim_risk}`, i.verify && `À vérifier : ${cut(i.verify, 500)}`, i.preuve_reelle && `Preuve réelle suggérée : ${cut(i.preuve_reelle, 300)}`,
      ref && `Script actuel (référence, à améliorer) : ${cut(ref, 700)}`];
    const raw = (e.script?.factcheck?.sources || []).map(u => (typeof u === 'string' ? u : u?.url));
    sources = dedupe(raw.map(url => ({ title: i.working_title, url })));
  } else if (reserve) {
    const e = (studio.idees_reserve || []).find(x => x.id === reserve);
    if (!e) return { error: 'sujet_introuvable' };
    sujet = { type: 'reserve', id: reserve, titre: cut(e.titre, 160) };
    lines = [`Sujet : ${e.titre} (réserve ${e.id})`, e.accroche && `Accroche proposée : ${e.accroche}`, e.serie && `Série : ${e.serie}`, e.peur && `Peur visée : ${e.peur}`,
      e.categorie && `Catégorie : ${e.categorie}`, (e.mots_cles || []).length && `Mots-clés : ${e.mots_cles.join(', ')}`, e.preuve && `Preuve réelle suggérée : ${cut(e.preuve, 300)}`,
      e.a_verifier && `À vérifier : ${cut(e.a_verifier, 400)}`];
    sources = officialRefs(studio);
  } else {
    sujet = { type: 'libre', titre: cut(input.split('\n')[0], 80) };
    lines = ['Sujet libre : voir le texte cité ci-dessous.'];
    sources = officialRefs(studio);
  }
  return { sujet, sources, ctx: { sujet: lines.filter(Boolean).join('\n'), contexte: sourcesBlock(sources, sujet.type === 'banque'), input: input || '' } };
}

// Plan de la semaine : titres de la banque + suivi nettoyé. valide / publie ne sont jamais proposés (et l'IA ne les écrit jamais).
export function readPlan({ files, suivi, jours }) {
  const st = sanitizeSuivi(suivi);
  const cands = banqueOf(files).filter(e => e.idea && !['valide', 'publie'].includes(st[e.rank]?.s)).slice(0, 150);
  const titres = cands.map(e => `${e.rank}. ${e.idea.working_title} [${st[e.rank]?.s || 'idee'}]`).join('\n');
  return {
    sujet: { type: 'libre', titre: jours === 1 ? '1 jour de tournage' : jours + ' jours de tournage' }, sources: [],
    ctx: { sujet: `Jours de tournage disponibles : ${jours}.`, contexte: 'Idées disponibles de la banque, avec leur état de suivi (idee = pas commencée ; a_tourner, filme, monte = en cours) :\n' + (titres || '(banque vide)'), input: '', rangs: cands.map(e => e.rank) },
  };
}
