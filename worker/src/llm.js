// Routage des tâches et adaptateurs fournisseurs. Aucune clé ici : elles viennent de `env` (secrets du Worker).
export class ProviderError extends Error {
  constructor(message, status) { super(message); this.name = 'ProviderError'; this.status = status; }
}

// Table de routage (spec §7). Toute tâche à affirmations factuelles passe par Claude.
export const ROUTES = {
  hooks: 'openai', legende: 'openai', reponse_commentaire: 'openai', aujourdhui: 'openai',
  post_linkedin: 'claude', analyse_stats: 'claude', semaine: 'claude', veille: 'claude', libre: 'claude',
};
export const routeFor = (task, { factual = false } = {}) => (factual ? 'claude' : ROUTES[task] || null);

// Modèles par défaut, remplaçables par les variables OPENAI_MODEL / CLAUDE_MODEL (étape 5).
export const DEFAULT_MODELS = { openai: 'gpt-4.1-mini', claude: 'claude-sonnet-5-5' };
// Prix estimés en dollars par million de jetons (volontairement prudents, à ajuster à l'étape 5).
export const PRICES = { openai: { input: 1, output: 4 }, claude: { input: 3, output: 15 } };

async function post(fetchImpl, url, headers, body) {
  let r;
  try { r = await fetchImpl(url, { method: 'POST', headers: { 'content-type': 'application/json', ...headers }, body: JSON.stringify(body) }); }
  catch (e) { throw new ProviderError('fournisseur injoignable', 0); }
  if (!r.ok) throw new ProviderError('erreur du fournisseur', r.status);
  return r.json();
}

const chatBody = (model, system, messages, maxTokens) => ({
  model, max_tokens: maxTokens, messages: [{ role: 'system', content: system }, ...messages],
});

export function makeProvider(name, env, fetchImpl = globalThis.fetch) {
  const via = env.LLM_MODE === 'openrouter';
  if (via) {
    if (!env.OPENROUTER_API_KEY) return null;
    const model = name === 'claude' ? (env.CLAUDE_MODEL || 'anthropic/claude-sonnet-5-5') : (env.OPENAI_MODEL || 'openai/gpt-4.1-mini');
    return {
      name, model,
      async complete({ system, messages, maxTokens = 700 }) {
        const j = await post(fetchImpl, 'https://openrouter.ai/api/v1/chat/completions',
          { authorization: 'Bearer ' + env.OPENROUTER_API_KEY }, chatBody(model, system, messages, maxTokens));
        return { text: j.choices?.[0]?.message?.content || '', usage: { input: j.usage?.prompt_tokens || 0, output: j.usage?.completion_tokens || 0 } };
      },
    };
  }
  if (name === 'openai') {
    if (!env.OPENAI_API_KEY) return null;
    const model = env.OPENAI_MODEL || DEFAULT_MODELS.openai;
    return {
      name, model,
      async complete({ system, messages, maxTokens = 700 }) {
        const body = chatBody(model, system, messages, maxTokens); delete body.max_tokens; body.max_completion_tokens = maxTokens;
        const j = await post(fetchImpl, 'https://api.openai.com/v1/chat/completions', { authorization: 'Bearer ' + env.OPENAI_API_KEY }, body);
        return { text: j.choices?.[0]?.message?.content || '', usage: { input: j.usage?.prompt_tokens || 0, output: j.usage?.completion_tokens || 0 } };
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
