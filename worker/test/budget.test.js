import test from 'node:test';
import assert from 'node:assert/strict';
import { createBudget, priceUsd, estimateUsd } from '../src/budget.js';
import { createState } from '../src/state.js';
import { fakeDb } from './fakeDb.js';

const mk = start => { let t = Date.parse(start); const now = () => t; const state = createState(fakeDb(), now); return { b: createBudget(state, now), adv: ms => { t += ms; } }; };

test('prix et estimation', () => {
  assert.equal(priceUsd('claude', { input: 1_000_000, output: 0 }), 3);
  assert.ok(estimateUsd('claude', 3000, 700) > priceUsd('claude', { input: 1000, output: 0 }));
});

test('cumul, plafond du jour puis remise à zéro le lendemain', async () => {
  const { b, adv } = mk('2026-12-16T10:00:00Z');
  assert.equal((await b.check(0.5)).ok, true);
  await b.record(1.8);
  const s = await b.status();
  assert.ok(Math.abs(s.day.spent - 1.8) < 1e-9 && s.day.cap === 2);
  const r = await b.check(0.5);
  assert.equal(r.ok, false);
  assert.match(r.message, /Plafond du jour/);
  adv(24 * 3600 * 1000);
  assert.equal((await b.check(0.5)).ok, true);
  assert.ok(Math.abs((await b.status()).month.spent - 1.8) < 1e-9);
});

test('plafond du mois', async () => {
  const { b, adv } = mk('2026-12-01T10:00:00Z');
  for (let d = 0; d < 13; d++) { await b.record(1.9); adv(24 * 3600 * 1000); }
  const r = await b.check(1.5);
  assert.equal(r.ok, false);
  assert.match(r.message, /Plafond du mois/);
});

test('limite de débit : 12 par minute et par rôle', async () => {
  const { b, adv } = mk('2026-12-16T10:00:00Z');
  for (let i = 0; i < 12; i++) assert.equal(await b.allowRate('jaouad'), true);
  assert.equal(await b.allowRate('jaouad'), false);
  assert.equal(await b.allowRate('operateur'), true);
  adv(61_000);
  assert.equal(await b.allowRate('jaouad'), true);
});
