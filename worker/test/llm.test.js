import test from 'node:test';
import assert from 'node:assert/strict';
import { ROUTES, routeFor, makeProvider, availableProviders, ProviderError } from '../src/llm.js';

const fakeFetch = (reply, calls = []) => async (url, init) => { calls.push({ url, init, body: JSON.parse(init.body) }); return reply; };
const ok = j => ({ ok: true, status: 200, json: async () => j });

test('table de routage : chaînes de fournisseurs', () => {
  for (const t of ['hooks', 'legende', 'reponse_commentaire', 'aujourdhui', 'post_linkedin', 'semaine', 'libre']) assert.deepEqual(routeFor(t), ['openai', 'mistral', 'terra', 'claude']);
  for (const t of ['analyse_stats', 'veille']) assert.deepEqual(routeFor(t), ['claude']);
  assert.deepEqual(routeFor('hooks', { factual: true }), ['claude']);
  assert.equal(routeFor('inconnu'), null);
  assert.equal(Object.keys(ROUTES).length, 9);
});

test('sans clé : pas de fournisseur ; la chaîne saute les clés absentes', () => {
  assert.equal(makeProvider('openai', {}), null);
  assert.equal(makeProvider('mistral', {}), null);
  assert.equal(makeProvider('claude', {}), null);
  assert.equal(makeProvider('openrouter', { OPENROUTER_API_KEY: 'x' }), null);
  assert.deepEqual(availableProviders(['openai', 'mistral'], { MISTRAL_API_KEY: 'm' }).map(p => p.name), ['mistral']);
  assert.deepEqual(availableProviders(['claude'], {}), []);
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

test('GPT-6 : Luna par défaut, Terra en renfort, raisonnement coupé ; un autre modèle imposé ne reçoit pas ce réglage', async () => {
  const calls = [];
  const f = fakeFetch(ok({ choices: [{ message: { content: 'x' } }], usage: {} }), calls);
  await makeProvider('openai', { OPENAI_API_KEY: 'k' }, f).complete({ system: 'S', messages: [] });
  await makeProvider('terra', { OPENAI_API_KEY: 'k' }, f).complete({ system: 'S', messages: [] });
  await makeProvider('openai', { OPENAI_API_KEY: 'k', OPENAI_MODEL: 'gpt-4.1-mini' }, f).complete({ system: 'S', messages: [] });
  assert.deepEqual(calls.map(c => c.body.model), ['gpt-6-luna', 'gpt-6.1-terra', 'gpt-4.1-mini']);
  assert.deepEqual(calls.map(c => c.body.reasoning_effort), ['none', 'none', undefined]);
  assert.equal(makeProvider('terra', {}), null);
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

test('Mistral : requête compatible chat completions', async () => {
  const calls = [];
  const p = makeProvider('mistral', { MISTRAL_API_KEY: 'mk', MISTRAL_MODEL: 'mistral-tiny-test' }, fakeFetch(ok({ choices: [{ message: { content: 'bonjour' } }], usage: { prompt_tokens: 4, completion_tokens: 2 } }), calls));
  const r = await p.complete({ system: 'S', messages: [{ role: 'user', content: 'U' }], maxTokens: 30 });
  assert.deepEqual(r, { text: 'bonjour', usage: { input: 4, output: 2 } });
  assert.equal(calls[0].url, 'https://api.mistral.ai/v1/chat/completions');
  assert.equal(calls[0].init.headers.authorization, 'Bearer mk');
  assert.equal(calls[0].body.model, 'mistral-tiny-test');
  assert.equal(calls[0].body.max_tokens, 30);
});

test('erreurs fournisseur', async () => {
  const p = makeProvider('claude', { ANTHROPIC_API_KEY: 'k' }, fakeFetch({ ok: false, status: 500, json: async () => ({}) }));
  await assert.rejects(() => p.complete({ system: 'S', messages: [] }), e => e instanceof ProviderError && e.status === 500);
  const q = makeProvider('claude', { ANTHROPIC_API_KEY: 'k' }, async () => { throw new Error('net'); });
  await assert.rejects(() => q.complete({ system: 'S', messages: [] }), ProviderError);
});
