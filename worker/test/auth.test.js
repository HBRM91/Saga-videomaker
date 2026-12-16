import test from 'node:test';
import assert from 'node:assert/strict';
import { signSession, verifySession, roleForCode, safeEqual, ROLES } from '../src/auth.js';

const NOW = 1_800_000_000_000;
const SECRET = 'secret-de-test';

test('aller-retour d\'une session', async () => {
  const t = await signSession('jaouad', SECRET, 3600, NOW);
  assert.deepEqual(await verifySession(t, SECRET, NOW + 1000), { role: 'jaouad', exp: NOW / 1000 + 3600 });
});

test('session expirée refusée', async () => {
  const t = await signSession('operateur', SECRET, 10, NOW);
  assert.equal(await verifySession(t, SECRET, NOW + 11_000), null);
});

test('rôle falsifié refusé', async () => {
  const t = await signSession('jaouad', SECRET, 3600, NOW);
  const forged = t.replace(/^jaouad/, 'operateur');
  assert.equal(await verifySession(forged, SECRET, NOW), null);
});

test('mauvais secret et entrées absurdes refusés', async () => {
  const t = await signSession('jaouad', SECRET, 3600, NOW);
  assert.equal(await verifySession(t, 'autre', NOW), null);
  for (const bad of ['', 'a.b', 'a.b.c.d', undefined, null, 42, 'jaouad.abc.sig']) {
    assert.equal(await verifySession(bad, SECRET, NOW), null);
  }
});

test('rôle inconnu refusé à la signature', async () => {
  await assert.rejects(() => signSession('admin', SECRET, 10, NOW));
  assert.deepEqual(ROLES, ['jaouad', 'operateur']);
});

test('codes d\'accès', () => {
  const env = { OPERATOR_CODE: 'op-123', JAOUAD_CODE: 'jj-456' };
  assert.equal(roleForCode('op-123', env), 'operateur');
  assert.equal(roleForCode('jj-456', env), 'jaouad');
  assert.equal(roleForCode('nope', env), null);
  assert.equal(roleForCode('', env), null);
  assert.equal(roleForCode('ancien', { PASSWORD: 'ancien' }), 'operateur');
  assert.equal(roleForCode('x', {}), null);
});

test('safeEqual', () => {
  assert.equal(safeEqual('abc', 'abc'), true);
  assert.equal(safeEqual('abc', 'abd'), false);
  assert.equal(safeEqual('abc', 'abcd'), false);
});
