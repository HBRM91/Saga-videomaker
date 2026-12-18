// Lecture tolérante de la sortie du modèle, normalisation par type de section, contrôles déterministes.
import { lintText } from './lint.js';

const ACTION_RE = /<<\s*action[\s\S]*?>>/gi;
const URL_RE = /https?:\/\/\S+/gi;
const QUESTION_END = /[?؟]\s*["»”')\]]*$/;

export const words = s => (String(s).trim() ? String(s).trim().split(/\s+/).length : 0);
const lines = s => String(s).split(/\n/).map(x => x.trim()).filter(Boolean);
const sentences = s => String(s).split(/[.!?…]+(?:\s|$)/).map(x => x.trim()).filter(Boolean);
const isQuestion = s => QUESTION_END.test(String(s).trim());

// Jamais d'action d'interface ni d'URL dans un artefact : les sources sont jointes par l'outil.
export const clean = s => String(s).replace(ACTION_RE, '').replace(URL_RE, '').replace(/[ \t]+\n/g, '\n').replace(/[ \t]{2,}/g, ' ').trim();

export function parseJsonLoose(text) {
  let s = String(text || '').trim();
  const fence = s.match(/```(?:json)?\s*([\s\S]*?)```/i);
  if (fence) s = fence[1].trim();
  const a = s.indexOf('{'); const b = s.lastIndexOf('}');
  if (a < 0 || b < a) return null;
  let o;
  try { o = JSON.parse(s.slice(a, b + 1)); } catch { return null; }
  if (!o || typeof o !== 'object' || Array.isArray(o)) return null;
  if (Array.isArray(o.sections)) {
    const m = {};
    for (const x of o.sections) if (x && typeof x.id === 'string') m[x.id] = x.contenu;
    return m;
  }
  if (o.sections && typeof o.sections === 'object') return o.sections;
  return o;
}

const str = v => (typeof v === 'string' ? clean(v) : typeof v === 'number' ? String(v) : null);

// Renvoie le contenu normalisé de la section, ou undefined si absent / inutilisable.
export function normalizeSection(spec, raw) {
  if (raw == null) return undefined;
  if (spec.type === 'texte') {
    const t = Array.isArray(raw) ? raw.map(str).filter(x => x != null).join('\n') : str(raw);
    return t ? t : undefined;
  }
  if (spec.type === 'liste' || spec.type === 'checklist') {
    const arr = Array.isArray(raw) ? raw.map(str) : typeof raw === 'string' ? lines(raw).map(x => str(x.replace(/^[-•*]\s*/, ''))) : null;
    if (!arr || arr.some(x => x == null)) return undefined;
    const out = arr.filter(Boolean);
    return out.length ? out : undefined;
  }
  if (spec.type === 'tableau') {
    const rows = Array.isArray(raw) ? raw : raw && Array.isArray(raw.lignes) ? raw.lignes : null;
    if (!rows || !rows.every(r => Array.isArray(r))) return undefined;
    const lignes = rows.map(r => r.map(c => str(c) ?? ''));
    return lignes.length ? { colonnes: spec.colonnes, lignes } : undefined;
  }
  return undefined;
}

export function normalizeDraft(sections, raw) {
  const draft = {};
  for (const spec of sections) {
    if (spec.outil) continue;
    const v = normalizeSection(spec, raw[spec.id]);
    if (v !== undefined) draft[spec.id] = v;
  }
  return draft;
}

const text = c => (Array.isArray(c) ? c.join('\n') : c && c.lignes ? c.lignes.map(r => r.join(' ')).join('\n') : String(c ?? ''));
const bad = (section, code, message) => ({ level: 'bad', code, section, message });
const warn = (section, code, message) => ({ level: 'warn', code, section, message });

function checkSection(spec, c, ctx) {
  const out = []; const id = spec.id; const t = spec.titre || id;
  if (c === undefined) return [bad(id, 'section', `Section « ${t} » manquante ou mal formée`)];
  const items = Array.isArray(c) ? c : null;
  if (spec.type === 'tableau') {
    const n = spec.colonnes.length;
    if (c.lignes.some(r => r.length !== n)) out.push(bad(id, 'tableau', `Tableau « ${t} » : chaque ligne doit avoir ${n} colonnes`));
    if (spec.lignes && (c.lignes.length < spec.lignes[0] || c.lignes.length > spec.lignes[1])) out.push(warn(id, 'nombre', `« ${t} » : ${spec.lignes[0]} à ${spec.lignes[1]} lignes attendues, ${c.lignes.length} reçues`));
    if (spec.rangs_banque && ctx.rangs) for (const r of c.lignes) {
      const m = String(r[1] || '').match(/\d+/);
      if (!m || !ctx.rangs.includes(Number(m[0]))) out.push(warn(id, 'rang', `« ${t} » : l’idée « ${r[1]} » n’est pas dans la banque proposée`));
    }
  }
  if (items) {
    if (spec.items) {
      const [lo, hi] = spec.items;
      if (items.length < lo || items.length > hi) {
        const m = `« ${t} » : ${lo === hi ? lo : lo + ' à ' + hi} éléments attendus, ${items.length} reçus`;
        out.push(spec.items_bad ? bad(id, 'nombre', m) : warn(id, 'nombre', m));
      }
    }
    if (spec.mots_max_item) items.forEach((x, i) => { if (words(x) > spec.mots_max_item) out.push(bad(id, 'mots', `« ${t} » n° ${i + 1} : ${words(x)} mots (maximum ${spec.mots_max_item})`)); });
    if (spec.sans_question) items.forEach((x, i) => { if (isQuestion(x)) out.push(bad(id, 'question', `« ${t} » n° ${i + 1} est une question : utilise une affirmation ou un objet`)); });
  } else if (spec.type === 'texte') {
    if (spec.mots_max && words(c) > spec.mots_max) out.push(bad(id, 'mots', `« ${t} » : ${words(c)} mots (maximum ${spec.mots_max})`));
    if (spec.lignes_max && lines(c).length > spec.lignes_max) out.push(bad(id, 'lignes', `« ${t} » : ${lines(c).length} lignes (maximum ${spec.lignes_max})`));
    if (spec.car_max && c.length > spec.car_max) out.push(bad(id, 'caracteres', `« ${t} » : ${c.length} caractères (maximum ${spec.car_max})`));
    if (spec.car_souple && (c.length < spec.car_souple[0] || c.length > spec.car_souple[1])) out.push(warn(id, 'caracteres', `« ${t} » : ${c.length} caractères (visé ${spec.car_vise[0]} à ${spec.car_vise[1]})`));
    if (spec.phrases_max && sentences(c).length > spec.phrases_max) out.push(warn(id, 'phrases', `« ${t} » : ${sentences(c).length} phrases (maximum ${spec.phrases_max})`));
    if (spec.mention && !new RegExp(spec.mention, 'i').test(c)) out.push(warn(id, 'mention', `« ${t} » : la mention « ${spec.mention} » manque`));
    if (spec.sans_question) {
      const ls = lines(c);
      const checked = spec.sans_question === 'sauf_derniere' ? ls.slice(0, -1) : ls;
      if (checked.some(isQuestion)) out.push(bad(id, 'question', spec.sans_question === 'sauf_derniere' ? `« ${t} » : seule la dernière ligne peut être une question` : `« ${t} » : aucune ligne ne doit finir par un point d’interrogation`));
    }
  }
  return out;
}

// Contrôle déterministe : structure, contraintes de la recette, puis règles du studio (santé, unités, marques) par section.
export function controlDraft(recipe, draft, rules, ctx = {}) {
  const problems = [];
  for (const spec of recipe.sections) {
    if (spec.outil) continue;
    const c = draft[spec.id];
    problems.push(...checkSection(spec, c, ctx));
    if (c !== undefined) for (const p of lintText(text(c), rules).problems) problems.push({ ...p, section: spec.id });
  }
  return { ok: !problems.some(p => p.level === 'bad'), problems };
}
