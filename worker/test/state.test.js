import test from 'node:test';
import assert from 'node:assert/strict';
import { createState, isSuiviKey, validateSuivi, SUIVI_STATES } from '../src/state.js';
import { fakeDb } from './fakeDb.js';

test('set puis get', async () => {
  const st = createState(fakeDb(), () => 111);
  await st.set('suivi:12', { s: 'filme', note: 'ok' }, 'jaouad');
  assert.deepEqual(await st.get('suivi:12'), { k: 'suivi:12', value: { s: 'filme', note: 'ok' }, updatedAt: 111, updatedBy: 'jaouad' });
  assert.equal(await st.get('suivi:99'), null);
});

test('dernière écriture gagne et garde l\'auteur', async () => {
  let t = 1;
  const st = createState(fakeDb(), () => t++);
  await st.set('suivi:1', { s: 'idee' }, 'jaouad');
  await st.set('suivi:1', { s: 'valide' }, 'operateur');
  const r = await st.get('suivi:1');
  assert.equal(r.value.s, 'valide');
  assert.equal(r.updatedBy, 'operateur');
});

test('list par préfixe, triée', async () => {
  const st = createState(fakeDb());
  await st.set('suivi:b', { s: 'idee' }, 'jaouad');
  await st.set('suivi:a', { s: 'idee' }, 'jaouad');
  await st.set('autre:z', { x: 1 }, 'jaouad');
  assert.deepEqual((await st.list('suivi:')).map(r => r.k), ['suivi:a', 'suivi:b']);
});

test('clé invalide refusée', async () => {
  const st = createState(fakeDb());
  await assert.rejects(() => st.set('pas une clé', {}, 'jaouad'));
  await assert.rejects(() => st.set('suivi:', {}, 'jaouad'));
});

test('validation du suivi', () => {
  assert.equal(isSuiviKey('suivi:12'), true);
  assert.equal(isSuiviKey('suivi:R01'), true);
  assert.equal(isSuiviKey('suivi:../x'), false);
  assert.deepEqual(SUIVI_STATES, ['idee', 'a_tourner', 'filme', 'monte', 'valide', 'publie']);
  assert.deepEqual(validateSuivi({ s: 'filme', note: 'n', date: '2026-12-16', extra: 1 }), { s: 'filme', note: 'n', date: '2026-12-16' });
  assert.equal(validateSuivi({ s: 'inconnu' }), null);
  assert.equal(validateSuivi({ date: '16/12/2026' }), null);
  assert.equal(validateSuivi('x'), null);
  assert.equal(validateSuivi({ note: 'a'.repeat(3000) }).note.length, 2000);
});
