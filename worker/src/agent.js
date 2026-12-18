// Artefacts agentiques : un agent à étapes pilotées par le navigateur (une requête = une étape), état persisté dans D1 sous agent:<id>.
// lecture (outils) -> rédaction (LLM) -> contrôle (règles) -> [révision (LLM) -> contrôle] x2 max -> assemblage.
import { availableProviders, ProviderError } from './llm.js';
import { estimateUsd, priceUsd } from './budget.js';
import { loadRules } from './lint.js';
import { sanitizeSuivi } from './chat.js';
import { recipeById, publicRecipes } from './agent_recipes.js';
import { readSubject, readPlan, studioOf, isHttps } from './agent_context.js';
import { systemPrompt, userPrompt, revisionPrompt, RETRY_JSON } from './agent_prompts.js';
import { parseJsonLoose, normalizeDraft, controlDraft } from './agent_check.js';

export const MAX_RUNS_PER_ROLE = 30;
export const LOCK_MS = 60_000;
export const MAX_REVISIONS = 2;
const MAX_INPUT = 2000;
const MAX_TOKENS = 2000;
const MSG_NO_PROVIDER = 'L’assistant n’est pas encore activé : il manque la clé du fournisseur côté serveur.';
const MSG_DOWN = 'Le fournisseur d’IA ne répond pas. Réessaie dans un instant.';
const MSG_JSON = 'Le modèle n’a pas renvoyé un résultat lisible. Relance l’artefact.';
const NO_SOURCE = 'À sourcer : aucune source enregistrée pour ce sujet';
const LABELS = { lecture: 'Lecture du sujet', redaction: 'Rédaction du brouillon', controle: 'Contrôle des règles', revision: 'Révision', assemblage: 'Assemblage de l’artefact' };

const out = (status, json) => ({ status, json });
const err = (status, error, message) => out(status, message ? { error, message } : { error });
class AgentError extends Error {}

const ID_RE = /^r[a-z0-9]{8,30}$/;
const keyOf = id => 'agent:' + id;
const newId = now => {
  const r = crypto.getRandomValues(new Uint8Array(4));
  return 'r' + now().toString(36) + [...r].map(b => (b % 36).toString(36)).join('');
};
const iso = ms => new Date(ms).toISOString();
const step = id => ({ id, label: LABELS[id], etat: 'attente' });

const publicRun = run => { const { work, ...rest } = run; return rest; };
const lastStep = run => { const e = [...run.etapes].reverse().find(x => x.etat !== 'attente') || run.etapes[0]; return { id: e.id, label: e.label, etat: e.etat, resume: e.resume }; };

export function listRecipes({ role, env }) {
  const actif = !!(env.OPENAI_API_KEY || env.MISTRAL_API_KEY || env.ANTHROPIC_API_KEY);
  return out(200, { actif, recipes: publicRecipes(role) });
}

// ---- démarrage ----
export async function startRun({ body, role, env, files, state, budget, fetchImpl, now }) {
  if (!body || typeof body !== 'object' || Array.isArray(body)) return err(400, 'requete_invalide');
  const recipe = recipeById(body.recipe);
  if (!recipe) return err(400, 'recette_inconnue', 'Cette recette n’existe pas.');
  if (!recipe.roles.includes(role)) return err(403, 'recette_interdite', 'Cette recette n’est pas disponible pour ton rôle.');
  const { rank, reserve, input, choix, suivi } = body;
  if (rank != null && !(Number.isInteger(rank) && rank >= 0 && rank < 100000)) return err(400, 'idee_invalide', 'Numéro d’idée invalide.');
  if (reserve != null && !(typeof reserve === 'string' && /^rs-\d{1,5}$/.test(reserve))) return err(400, 'reserve_invalide', 'Identifiant de réserve invalide.');
  if (input != null && (typeof input !== 'string' || input.length > MAX_INPUT)) return err(400, 'texte_invalide', `Le texte est limité à ${MAX_INPUT} caractères.`);
  if (suivi != null && (typeof suivi !== 'object' || Array.isArray(suivi))) return err(400, 'suivi_invalide');
  const text = (input || '').trim();

  let read; let jours = null;
  if (recipe.sujet) {
    if (rank == null && !reserve && !text) return err(400, 'sujet_manquant', 'Indique une idée ou décris ton sujet.');
    read = readSubject({ files, rank: rank ?? null, reserve: rank == null ? reserve : null, input: text });
    if (read.error) return err(400, 'sujet_introuvable', 'Cette idée est introuvable.');
  } else {
    jours = choix == null || choix === '' ? 2 : Number(choix);
    if (!Number.isInteger(jours) || jours < 1 || jours > 7) return err(400, 'choix_invalide', 'Choisis entre 1 et 7 jours de tournage.');
    read = readPlan({ files, suivi, jours });
  }

  const providers = availableProviders(recipe.route, env, fetchImpl);
  if (!providers.length) return err(503, 'assistant_indisponible', MSG_NO_PROVIDER);
  if (!(await budget.allowRate(role))) return err(429, 'trop_rapide', 'Trop de demandes d’affilée. Attends une minute.');
  const gate = await budget.check(Math.max(...providers.map(p => estimateUsd(p.name, 8000, MAX_TOKENS))) * 2);
  if (!gate.ok) return err(429, 'plafond', gate.message);

  const t = now();
  const titre = `${recipe.titre} : ${read.sujet.titre}`.slice(0, 140);
  const run = {
    id: newId(now), recipe: recipe.id, role, titre, statut: 'en_cours', created: iso(t), updated: iso(t), sujet: read.sujet,
    etapes: ['lecture', 'redaction', 'controle', 'assemblage'].map(step),
    work: { input: text, suivi: recipe.sujet ? null : sanitizeSuivi(suivi), jours, rank: rank ?? null, reserve: rank == null ? reserve || null : null,
      ctx: null, draft: {}, lint: null, provider: null, revisions: 0, usage: { input: 0, output: 0, usd: 0 }, lock: null },
  };
  await state.set(keyOf(run.id), run, role);
  await prune(state, role);
  return out(201, { run: publicRun(run) });
}

async function ownRuns(state, role) {
  return (await state.list('agent:')).map(r => r.value).filter(r => r && r.role === role)
    .sort((a, b) => (a.created < b.created ? 1 : a.created > b.created ? -1 : a.id < b.id ? 1 : -1));
}
async function prune(state, role) {
  const runs = await ownRuns(state, role);
  for (const old of runs.slice(MAX_RUNS_PER_ROLE)) await state.del(keyOf(old.id));
}

// ---- lecture / liste / suppression ----
async function loadOwn({ id, role, state }) {
  if (!ID_RE.test(String(id))) return null;
  const rec = await state.get(keyOf(id));
  return rec && rec.value && rec.value.role === role ? rec.value : null;
}
export async function getRun({ id, role, state }) {
  const run = await loadOwn({ id, role, state });
  return run ? out(200, { run: publicRun(run) }) : err(404, 'introuvable');
}
export async function listRuns({ role, state }) {
  const runs = (await ownRuns(state, role)).slice(0, MAX_RUNS_PER_ROLE);
  return out(200, { runs: runs.map(r => ({ id: r.id, recipe: r.recipe, titre: r.titre, statut: r.statut, created: r.created, flagged: !!r.artefact?.flagged })) });
}
export async function deleteRun({ id, role, state }) {
  const run = await loadOwn({ id, role, state });
  if (!run) return err(404, 'introuvable');
  await state.del(keyOf(id));
  return out(200, { ok: true });
}

// ---- un appel LLM : budget, chaîne de fournisseurs (bon marché d'abord, Claude en secours), coût compté et enregistré ----
async function ask(d, run, { messages, bump = 0 }) {
  const recipe = recipeById(run.recipe);
  const providers = availableProviders(recipe.route, d.env, d.fetchImpl);
  if (!providers.length) throw new AgentError(MSG_NO_PROVIDER);
  const w = run.work;
  const system = systemPrompt({ recipe, role: run.role, studio: studioOf(d.files), ctx: w.ctx });
  const chars = system.length + JSON.stringify(messages).length;
  const known = providers.findIndex(p => p.name === w.provider);
  const start = Math.min(Math.max(known, 0) + bump, providers.length - 1);
  const gate = await d.budget.check(Math.max(...providers.slice(start).map(p => estimateUsd(p.name, chars, MAX_TOKENS))));
  if (!gate.ok) throw new AgentError(gate.message);
  for (const p of providers.slice(start)) {
    let r;
    try { r = await p.complete({ system, messages, maxTokens: MAX_TOKENS }); }
    catch (e) { if (e instanceof ProviderError) continue; throw e; }
    const cost = priceUsd(p.name, r.usage);
    await d.budget.record(cost);
    w.usage = { input: w.usage.input + r.usage.input, output: w.usage.output + r.usage.output, usd: w.usage.usd + cost };
    w.provider = p.name;
    return r.text;
  }
  throw new AgentError(MSG_DOWN);
}

// Appelle le modèle, relit le JSON ; une seule relance avec un message correctif si la sortie est illisible.
async function askDraft(d, run, base, bump) {
  const recipe = recipeById(run.recipe);
  const text = await ask(d, run, { messages: base, bump });
  let draft = normalizeDraft(recipe.sections, parseJsonLoose(text) || {});
  if (Object.keys(draft).length) return draft;
  const again = await ask(d, run, { messages: [...base, { role: 'assistant', content: text.trim() || '(vide)' }, { role: 'user', content: RETRY_JSON }] });
  draft = normalizeDraft(recipe.sections, parseJsonLoose(again) || {});
  return Object.keys(draft).length ? draft : null;
}

const baseMessages = (run, recipe) => [{ role: 'user', content: userPrompt({ recipe, ctx: run.work.ctx }) }];

// ---- étapes ----
const STEPS = {
  async lecture(d, run, recipe) {
    const w = run.work;
    const read = recipe.sujet ? readSubject({ files: d.files, rank: w.rank, reserve: w.reserve, input: w.input }) : readPlan({ files: d.files, suivi: w.suivi, jours: w.jours });
    if (read.error) throw new AgentError('Cette idée est introuvable.');
    w.ctx = { ...read.ctx, sources: read.sources };
    const n = read.sources.length;
    return recipe.sujet ? `Sujet lu : ${read.sujet.titre} · ${n} source${n > 1 ? 's' : ''} enregistrée${n > 1 ? 's' : ''}` : `${(read.ctx.rangs || []).length} idées de la banque lues`;
  },
  async redaction(d, run, recipe) {
    const draft = await askDraft(d, run, baseMessages(run, recipe), 0);
    if (!draft) throw new AgentError(MSG_JSON);
    run.work.draft = draft;
    return `Brouillon rédigé (${Object.keys(draft).length} sections)`;
  },
  async revision(d, run, recipe) {
    const w = run.work;
    const problems = w.lint.problems.filter(p => p.level === 'bad');
    const messages = [...baseMessages(run, recipe), { role: 'assistant', content: JSON.stringify(w.draft) }, { role: 'user', content: revisionPrompt(problems) }];
    const draft = await askDraft(d, run, messages, w.revisions >= 1 ? 1 : 0); // 2e révision : escalade vers le fournisseur suivant
    w.revisions += 1;
    if (!draft) return 'Révision illisible : version précédente conservée';
    w.draft = { ...w.draft, ...draft };
    return `Révision ${w.revisions} appliquée`;
  },
  async controle(d, run, recipe, idx) {
    const w = run.work;
    w.lint = controlDraft(recipe, w.draft, loadRules(d.files), { rangs: w.ctx.rangs });
    const bad = w.lint.problems.filter(p => p.level === 'bad');
    const warns = w.lint.problems.length - bad.length;
    const done = run.etapes.filter(e => e.id === 'revision').length;
    const tail = warns ? ` · ${warns} avertissement${warns > 1 ? 's' : ''}` : '';
    if (bad.length && done < MAX_REVISIONS) {
      run.etapes.splice(idx + 1, 0, step('revision'), step('controle'));
      return `${bad.length} problème${bad.length > 1 ? 's' : ''} à corriger : révision demandée${tail}`;
    }
    return bad.length ? `${bad.length} problème${bad.length > 1 ? 's' : ''} restant${bad.length > 1 ? 's' : ''} : artefact signalé${tail}` : 'Aucun problème' + tail;
  },
  async assemblage(d, run, recipe) {
    const w = run.work;
    const sources = (w.ctx.sources || []).filter(s => isHttps(s.url));
    const sections = [];
    for (const spec of recipe.sections) {
      if (spec.outil) { sections.push({ id: spec.id, titre: spec.titre, type: 'liste', contenu: sources.length ? sources.map(s => `${s.title} : ${s.url}`) : [NO_SOURCE] }); continue; }
      if (w.draft[spec.id] !== undefined) sections.push({ id: spec.id, titre: spec.titre, type: spec.type, contenu: w.draft[spec.id] });
    }
    const lint = w.lint || { ok: false, problems: [] };
    run.artefact = {
      titre: run.titre, statut: 'brouillon_ia', label: 'à vérifier', sections, sources, lint, flagged: !lint.ok, provider: w.provider,
      usage: { input: w.usage.input, output: w.usage.output, usd: Math.round(w.usage.usd * 10000) / 10000 }, revisions: w.revisions,
    };
    run.statut = 'termine';
    return lint.ok ? 'Artefact prêt à relire' : 'Artefact prêt, avec des points signalés';
  },
};

export async function stepRun({ id, role, env, files, state, budget, fetchImpl, now }) {
  const run = await loadOwn({ id, role, state });
  if (!run) return err(404, 'introuvable');
  const reply = () => out(200, { run: publicRun(run), step: lastStep(run), done: run.statut !== 'en_cours' });
  if (run.statut !== 'en_cours') return reply();
  const idx = run.etapes.findIndex(e => e.etat === 'attente' || e.etat === 'en_cours');
  if (idx < 0) return reply();
  const etape = run.etapes[idx]; const w = run.work;
  if (etape.etat === 'en_cours' && w.lock && now() - w.lock < LOCK_MS) return err(409, 'etape_en_cours', 'Cette étape est déjà en cours. Patiente quelques secondes.');

  etape.etat = 'en_cours'; w.lock = now(); run.updated = iso(now());
  await state.set(keyOf(id), run, role);
  const d = { env, files, state, budget, fetchImpl };
  try {
    etape.resume = await STEPS[etape.id](d, run, recipeById(run.recipe), idx);
    etape.etat = 'fait';
  } catch (e) {
    etape.etat = 'erreur'; run.statut = 'erreur';
    if (e instanceof AgentError) etape.resume = run.message = e.message;
    else { console.error('agent', e); etape.resume = run.message = 'Une erreur inattendue est survenue. Relance l’artefact.'; }
  }
  w.lock = null; run.updated = iso(now());
  await state.set(keyOf(id), run, role);
  return reply();
}
