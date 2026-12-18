// Orchestration du copilote : limite de débit -> budget -> fournisseur -> lint -> une régénération -> brouillon.
import { routeFor, availableProviders, ProviderError, CHECK_LABEL_TASKS } from './llm.js';
import { buildMessages, TASK_IDS, JAOUAD_TASKS } from './prompts.js';
import { lintText, loadRules } from './lint.js';
import { estimateUsd, priceUsd } from './budget.js';

const MAX_INPUT = 4000;
const MAX_TOKENS = 700;
const HISTORY_MAX = 20;
export const AI_STATES = ['idee', 'a_tourner', 'filme', 'monte']; // jamais valide ni publie
const ACTION_RE = /<<action\s+(\{.*?\})\s*>>/g;
const FACTUAL_RE = /\b(règlement|reglement|loi|norme|onssa|\d+\s?%|étude|etude|dlc|dluo|additif|e\d{3}|conservation|conserver|conserve|durée|duree|température|temperature|péremption|peremption|allergène|allergene|toxique|dangereux|autorisé|interdit|obligatoire)\b/i;

const out = (status, json) => ({ status, json });

// Extrait les actions de la liste blanche et les retire du texte. Tout le reste est ignoré.
export function parseActions(text) {
  const actions = [];
  const clean = text.replace(ACTION_RE, (_, raw) => {
    try {
      const a = JSON.parse(raw);
      if (a.type === 'set_status' && Number.isInteger(a.rank) && AI_STATES.includes(a.s)) actions.push({ type: 'set_status', rank: a.rank, s: a.s });
      else if (a.type === 'add_reserve' && typeof a.titre === 'string' && a.titre.trim()) actions.push({ type: 'add_reserve', titre: a.titre.trim().slice(0, 120) });
      else if (a.type === 'open_in_editor' && Number.isInteger(a.rank)) actions.push({ type: 'open_in_editor', rank: a.rank });
      else if (a.type === 'open_source' && typeof a.url === 'string' && /^https:\/\//.test(a.url)) actions.push({ type: 'open_source', url: a.url });
    } catch (_) { /* action illisible : ignorée */ }
    return '';
  }).trim();
  return { text: clean, actions: actions.slice(0, 3) };
}

export async function runChat({ body, role, env, files, state, budget, fetchImpl }) {
  if (!body || typeof body !== 'object') return out(400, { error: 'requete_invalide' });
  const { task, message, idea, suivi } = body;
  if (!TASK_IDS.includes(task)) return out(400, { error: 'tache_inconnue' });
  if (role === 'jaouad' && !JAOUAD_TASKS.includes(task)) return out(403, { error: 'tache_interdite' });
  if (typeof message !== 'string' || !message.trim() || message.length > MAX_INPUT) return out(400, { error: 'message_invalide' });
  if (idea != null && !Number.isInteger(idea)) return out(400, { error: 'idee_invalide' });

  const factual = FACTUAL_RE.test(message);
  const providers = availableProviders(routeFor(task, { factual }), env, fetchImpl);
  if (!providers.length) return out(503, { error: 'assistant_indisponible', message: 'L’assistant n’est pas encore activé : il manque la clé du fournisseur côté serveur.' });

  if (!(await budget.allowRate(role))) return out(429, { error: 'trop_rapide', message: 'Trop de demandes d’affilée. Attends une minute.' });

  const hist = (await state.get('conv:' + role))?.value?.messages || [];
  let packet;
  try { packet = buildMessages({ task, input: message, files, idea, suivi: sanitizeSuivi(suivi), role, history: hist }); }
  catch (_) { return out(400, { error: 'tache_inconnue' }); }

  const chars = packet.system.length + JSON.stringify(packet.messages).length;
  const estimate = Math.max(...providers.map(p => estimateUsd(p.name, chars, MAX_TOKENS))) * 2;
  const gate = await budget.check(estimate);
  if (!gate.ok) return out(429, { error: 'plafond', message: gate.message });

  const rules = loadRules(files);
  let usage = { input: 0, output: 0 }; let result; let attempts = 0; let provider = null; let cost = 0;
  for (const [i, p] of providers.entries()) {
    let messages = packet.messages; usage = { input: 0, output: 0 }; attempts = 0;
    try {
      for (; attempts < 2; attempts++) {
        const r = await p.complete({ system: packet.system, messages, maxTokens: MAX_TOKENS });
        usage = { input: usage.input + r.usage.input, output: usage.output + r.usage.output };
        const parsed = parseActions(r.text);
        const lint = lintText(parsed.text, rules);
        if (task === 'hooks' && /\?\s*$/m.test(parsed.text)) { lint.ok = false; lint.problems = [...lint.problems, { level: 'bad', code: 'hook_question', message: 'Une accroche est une affirmation ou un objet, jamais une question.' }]; }
        result = { ...parsed, lint };
        if (lint.ok) break;
        messages = [...packet.messages, { role: 'assistant', content: parsed.text },
          { role: 'user', content: 'Ta réponse enfreint les règles : ' + lint.problems.filter(x => x.level === 'bad').map(x => x.message).join(' ; ') + '. Réécris-la en les respectant, sans commentaire.' }];
      }
      cost += priceUsd(p.name, usage); // chaque fournisseur essayé est compté, même si on passe au suivant
      provider = p;
      if (result.lint.ok || i === providers.length - 1) break; // sinon : escalade vers le fournisseur suivant (Claude en secours)
    } catch (e) {
      if (!(e instanceof ProviderError)) throw e; // fournisseur en panne : on passe au suivant de la chaîne
    }
  }
  if (!provider) return out(502, { error: 'fournisseur', message: 'Le fournisseur d’IA ne répond pas. Réessaie dans un instant.' });
  await budget.record(cost);

  const flagged = !result.lint.ok;
  const label = provider.name === 'claude' || CHECK_LABEL_TASKS.includes(task) ? 'à vérifier' : null;
  const reply = {
    text: result.text, statut: 'brouillon_ia', lint: result.lint, flagged, label,
    sources: packet.sources, actions: flagged ? [] : result.actions, provider: provider.name,
    usage: { ...usage, usd: Math.round(cost * 10000) / 10000 }, regenerated: attempts > 0,
  };
  const next = [...hist, { role: 'user', content: message }, { role: 'assistant', content: result.text }].slice(-HISTORY_MAX);
  await state.set('conv:' + role, { messages: next }, role);
  return out(200, reply);
}

export function sanitizeSuivi(s) {
  const o = {};
  if (s && typeof s === 'object') for (const [k, v] of Object.entries(s).slice(0, 200)) if (/^\d{1,3}$/.test(k) && v && AI_STATES.concat(['valide', 'publie']).includes(v.s)) o[k] = { s: v.s };
  return o;
}

export async function history({ role, state }) {
  return out(200, { messages: (await state.get('conv:' + role))?.value?.messages || [] });
}
export async function clearHistory({ role, state }) {
  await state.set('conv:' + role, { messages: [] }, role);
  return out(200, { ok: true });
}
