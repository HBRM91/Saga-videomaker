// Routage des tâches et adaptateurs fournisseurs. Aucune clé ici : elles viennent de `env` (secrets du Worker).
export class ProviderError extends Error {
  constructor(message, status) { super(message); this.name = 'ProviderError'; this.status = status; }
}

// Table de routage (spec §7) : chaque tâche a une chaîne de fournisseurs ; on prend le premier dont la clé existe
// et, si le fournisseur est en panne, le suivant. Tâches bon marché : OpenAI puis Mistral. Tâches factuelles : Claude seul.
const CHEAP = ['openai', 'mistral'];
export const ROUTES = {
  hooks: CHEAP, legende: CHEAP, reponse_commentaire: CHEAP, aujourdhui: CHEAP,
  post_linkedin: ['claude'], analyse_stats: ['claude'], semaine: ['claude'], veille: ['claude'], libre: ['claude'],
};
export const routeFor = (task, { factual = false } = {}) => (factual && ROUTES[task] ? ['claude'] : ROUTES[task] || null);

// Modèles par défaut, remplaçables par OPENAI_MODEL / MISTRAL_MODEL / CLAUDE_MODEL (à fixer à l'étape 5).
export const DEFAULT_MODELS = { openai: 'gpt-4.1-mini', mistral: 'mistral-small-latest', claude: 'claude-sonnet-5-5' };
// Prix estimés en dollars par million de jetons (volontairement prudents, à ajuster à l'étape 5).
export const PRICES = { openai: { input: 1, output: 4 }, mistral: { input: 0.5, output: 1.5 }, claude: { input: 3, output: 15 } };

async function post(fetchImpl, url, headers, body) {
  let r;
  try { r = await fetchImpl(url, { method: 'POST', headers: { 'content-type': 'application/json', ...headers }, body: JSON.stringify(body) }); }
  catch (e) { throw new ProviderError('fournisseur injoignable', 0); }
  if (!r.ok) throw new ProviderError('erreur du fournisseur', r.status);
  return r.json();
}

const usageOf = j => ({ input: j.usage?.prompt_tokens || 0, output: j.usage?.completion_tokens || 0 });

// Fournisseurs compatibles « chat completions » : OpenAI et Mistral.
const CHAT = {
  openai: { url: 'https://api.openai.com/v1/chat/completions', key: 'OPENAI_API_KEY', model: 'OPENAI_MODEL', maxField: 'max_completion_tokens' },
  mistral: { url: 'https://api.mistral.ai/v1/chat/completions', key: 'MISTRAL_API_KEY', model: 'MISTRAL_MODEL', maxField: 'max_tokens' },
};

export function makeProvider(name, env, fetchImpl = globalThis.fetch) {
  const c = CHAT[name];
  if (c) {
    if (!env[c.key]) return null;
    const model = env[c.model] || DEFAULT_MODELS[name];
    return {
      name, model,
      async complete({ system, messages, maxTokens = 700 }) {
        const body = { model, messages: [{ role: 'system', content: system }, ...messages], [c.maxField]: maxTokens };
        const j = await post(fetchImpl, c.url, { authorization: 'Bearer ' + env[c.key] }, body);
        return { text: j.choices?.[0]?.message?.content || '', usage: usageOf(j) };
      },
    };
  }
  if (name === 'claude') {
    if (!env.ANTHROPIC_API_KEY) return null;
    const model = env.CLAUDE_MODEL || DEFAULT_MODELS.claude;
    return {
      name, model,
      async complete({ system, messages, maxTokens = 700 }) {
        const j = await post(fetchImpl, 'https://api.anthropic.com/v1/messages',
          { 'x-api-key': env.ANTHROPIC_API_KEY, 'anthropic-version': '2023-06-01' }, { model, max_tokens: maxTokens, system, messages });
        const text = (j.content || []).filter(b => b.type === 'text').map(b => b.text).join('');
        return { text, usage: { input: j.usage?.input_tokens || 0, output: j.usage?.output_tokens || 0 } };
      },
    };
  }
  return null;
}

// Premier fournisseur disponible de la chaîne.
export const availableProviders = (chain, env, fetchImpl) => (chain || []).map(n => makeProvider(n, env, fetchImpl)).filter(Boolean);
