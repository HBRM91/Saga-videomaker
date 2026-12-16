import test from 'node:test';
import assert from 'node:assert/strict';
import { ROUTES, routeFor, makeProvider, ProviderError } from '../src/llm.js';

const fakeFetch = (reply, calls = []) => async (url, init) => { calls.push({ url, init, body: JSON.parse(init.body) }); return reply; };
const ok = j => ({ ok: true, status: 200, json: async () => j });

test('table de routage', () => {
  for (const t of ['hooks', 'legende', 'reponse_commentaire', 'aujourdhui']) assert.equal(routeFor(t), 'openai');
  for (const t of ['post_linkedin', 'analyse_stats', 'semaine', 'veille', 'libre']) assert.equal(routeFor(t), 'claude');
  assert.equal(routeFor('hooks', { factual: true }), 'claude');
  assert.equal(routeFor('inconnu'), null);
  assert.equal(Object.keys(ROUTES).length, 9);
});

test('sans clé : pas de fournisseur', () => {
  assert.equal(makeProvider('openai', {}), null);
  assert.equal(makeProvider('claude', {}), null);
  assert.equal(makeProvider('claude', { LLM_MODE: 'openrouter' }), null);
});

test('OpenAI : requête et lecture', async () => {
  const calls = [];
  const p = makeProvider('openai', { OPENAI_API_KEY: 'k' }, fakeFetch(ok({ choices: [{ message: { content: 'salut' } }], usage: { prompt_tokens: 10, completion_tokens: 3 } }), calls));
  const r = await p.complete({ system: 'S', messages: [{ role: 'user', content: 'U' }], maxTokens: 50 });
  assert.deepEqual(r, { text: 'salut', usage: { input: 10, output: 3 } });
  assert.equal(calls[0].url, 'https://api.openai.com/v1/chat/completions');
  assert.equal(calls[0].init.headers.authorization, 'Bearer k');
  assert.equal(calls[0].body.messages[0].role, 'system');
  assert.equal(calls[0].body.max_completion_tokens, 50);
});

test('Claude : requête et lecture', async () => {
  const calls = [];
  const p = makeProvider('claude', { ANTHROPIC_API_KEY: 'k' }, fakeFetch(ok({ content: [{ type: 'text', text: 'a' }, { type: 'text', text: 'b' }], usage: { input_tokens: 7, output_tokens: 2 } }), calls));
  const r = await p.complete({ system: 'S', messages: [{ role: 'user', content: 'U' }] });
  assert.deepEqual(r, { text: 'ab', usage: { input: 7, output: 2 } });
  assert.equal(calls[0].url, 'https://api.anthropic.com/v1/messages');
  assert.equal(calls[0].init.headers['x-api-key'], 'k');
  assert.equal(calls[0].body.system, 'S');
});

test('OpenRouter : une seule clé pour les deux', async () => {
  const calls = [];
  const env = { LLM_MODE: 'openrouter', OPENROUTER_API_KEY: 'or' };
  const f = fakeFetch(ok({ choices: [{ message: { content: 'x' } }], usage: { prompt_tokens: 1, completion_tokens: 1 } }), calls);
  await makeProvider('claude', env, f).complete({ system: 'S', messages: [] });
  await makeProvider('openai', env, f).complete({ system: 'S', messages: [] });
  assert.ok(calls.every(c => c.url === 'https://openrouter.ai/api/v1/chat/completions'));
  assert.match(calls[0].body.model, /^anthropic\//);
  assert.match(calls[1].body.model, /^openai\//);
});

test('erreurs fournisseur', async () => {
  const p = makeProvider('claude', { ANTHROPIC_API_KEY: 'k' }, fakeFetch({ ok: false, status: 500, json: async () => ({}) }));
  await assert.rejects(() => p.complete({ system: 'S', messages: [] }), e => e instanceof ProviderError && e.status === 500);
  const q = makeProvider('claude', { ANTHROPIC_API_KEY: 'k' }, async () => { throw new Error('net'); });
  await assert.rejects(() => q.complete({ system: 'S', messages: [] }), ProviderError);
});
