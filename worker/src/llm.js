// Routage des tâches et adaptateurs fournisseurs. Aucune clé ici : elles viennent de `env` (secrets du Worker).
export class ProviderError extends Error {
  constructor(message, status) { super(message); this.name = 'ProviderError'; this.status = status; }
}

// Table de routage (spec §7, révisée le 16 déc. 2026 : modèles bon marché d'abord, Claude Sonnet en secours).
// Chaque tâche a une chaîne : on prend le premier fournisseur dont la clé existe ; en cas de panne OU si la réponse
// enfreint encore le contrôle après une régénération, on passe au suivant. Claude Sonnet ferme la chaîne des tâches
// courantes, et reste seul (sans repli bon marché) pour les tâches complexes ou factuelles.
const CHEAP_THEN_CLAUDE = ['openai', 'mistral', 'terra', 'claude']; // openai = GPT-6 Luna, terra = GPT-6.1 Terra (même clé OpenAI)
export const ROUTES = {
  hooks: CHEAP_THEN_CLAUDE, legende: CHEAP_THEN_CLAUDE, reponse_commentaire: CHEAP_THEN_CLAUDE, aujourdhui: CHEAP_THEN_CLAUDE,
  post_linkedin: CHEAP_THEN_CLAUDE, semaine: CHEAP_THEN_CLAUDE, libre: CHEAP_THEN_CLAUDE,
  analyse_stats: ['claude'], veille: ['claude'],
};
// Tâches dont la sortie peut contenir des affirmations : même écrite par un modèle bon marché, elle est étiquetée « à vérifier ».
export const CHECK_LABEL_TASKS = ['post_linkedin', 'semaine', 'libre', 'analyse_stats', 'veille'];
export const routeFor = (task, { factual = false } = {}) => (factual && ROUTES[task] ? ['claude'] : ROUTES[task] || null);

// Modèles par défaut, remplaçables par OPENAI_MODEL / MISTRAL_MODEL / CLAUDE_MODEL (à fixer à l'étape 5).
// Identifiants relevés sur developers.openai.com le 16 déc. 2026 (famille GPT-6 : Luna, Terra, Sol, Astra).
export const DEFAULT_MODELS = { openai: 'gpt-6-luna', terra: 'gpt-6.1-terra', mistral: 'mistral-small-latest', claude: 'claude-sonnet-5-5' };
// Prix en dollars par million de jetons : Luna 0,10 / 0,50 ; Terra 1 / 5 (pages OpenAI) ; Mistral et Claude : estimations prudentes.
export const PRICES = { openai: { input: 0.1, output: 0.5 }, terra: { input: 1, output: 5 }, mistral: { input: 0.5, output: 1.5 }, claude: { input: 3, output: 15 } };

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
  terra: { url: 'https://api.openai.com/v1/chat/completions', key: 'OPENAI_API_KEY', model: 'TERRA_MODEL', maxField: 'max_completion_tokens' },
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
        // Famille GPT-6 : raisonnement coupé (texte court, moins cher) pour que les jetons de réflexion ne mangent pas le plafond de sortie.
        if (/^gpt-6/.test(model)) body.reasoning_effort = 'none';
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
