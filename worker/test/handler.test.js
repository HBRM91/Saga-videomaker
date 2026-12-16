import test from 'node:test';
import assert from 'node:assert/strict';
import { makeHandler } from '../src/handler.js';
import { fakeDb } from './fakeDb.js';

const FILES = {
  'index.html': { type: 'text/html; charset=utf-8', body: '<h1>studio</h1>' },
  'app.js': { type: 'text/javascript; charset=utf-8', body: 'let x=1;' },
  'sw.js': { type: 'text/javascript; charset=utf-8', body: 'self.x=1;' },
  'manifest.webmanifest': { type: 'application/manifest+json', body: '{}' },
  'fonts/a.woff2': { type: 'font/woff2', b64: 'AAE=' },
};
const mkEnv = () => ({ SESSION_SECRET: 's3cret', OPERATOR_CODE: 'op', JAOUAD_CODE: 'jj', DB: fakeDb() });
let delays = [];
const handle = makeHandler({ files: FILES, now: () => 1_800_000_000_000, delay: async ms => { delays.push(ms); } });
const req = (path, init) => new Request('https://x.test' + path, init);

async function login(env, code) {
  const r = await handle(req('/login', { method: 'POST', body: new URLSearchParams({ code }) }), env);
  const c = r.headers.get('set-cookie');
  return { r, cookie: c ? c.split(';')[0] : null };
}

test('page de connexion à la racine, 303 ailleurs, 401 JSON pour /api', async () => {
  const env = mkEnv();
  const home = await handle(req('/'), env);
  assert.equal(home.status, 200);
  assert.match(await home.text(), /name="code"/);
  assert.equal((await handle(req('/app.js'), env)).status, 303);
  const api = await handle(req('/api/me'), env);
  assert.equal(api.status, 401);
  assert.deepEqual(await api.json(), { error: 'non_connecte' });
});

test('chemins publics PWA sans connexion', async () => {
  const env = mkEnv();
  assert.equal((await handle(req('/sw.js'), env)).status, 200);
  assert.equal((await handle(req('/manifest.webmanifest'), env)).status, 200);
});

test('mauvais code: 401, délai, pas de cookie', async () => {
  delays = [];
  const { r, cookie } = await login(mkEnv(), 'faux');
  assert.equal(r.status, 401);
  assert.equal(cookie, null);
  assert.deepEqual(delays, [800]);
});

test('bon code: cookie HttpOnly et rôle', async () => {
  const env = mkEnv();
  const { r, cookie } = await login(env, 'jj');
  assert.equal(r.status, 303);
  assert.match(r.headers.get('set-cookie'), /HttpOnly; Secure; SameSite=Strict/);
  const me = await handle(req('/api/me', { headers: { cookie } }), env);
  assert.deepEqual(await me.json(), { role: 'jaouad' });
  const op = await login(env, 'op');
  assert.deepEqual(await (await handle(req('/api/me', { headers: { cookie: op.cookie } }), env)).json(), { role: 'operateur' });
});

test('ancien mot de passe accepté tant qu\'OPERATOR_CODE est absent', async () => {
  const env = { SESSION_SECRET: 's', PASSWORD: 'vieux', DB: fakeDb() };
  const { cookie } = await login(env, 'vieux');
  assert.ok(cookie);
});

test('statique: texte, binaire en octets, en-têtes de sécurité', async () => {
  const env = mkEnv();
  const { cookie } = await login(env, 'op');
  const html = await handle(req('/', { headers: { cookie } }), env);
  assert.equal(await html.text(), '<h1>studio</h1>');
  assert.equal(html.headers.get('x-content-type-options'), 'nosniff');
  const font = await handle(req('/fonts/a.woff2', { headers: { cookie } }), env);
  assert.equal(new Uint8Array(await font.arrayBuffer()).length, 2);
  assert.match(font.headers.get('cache-control'), /max-age=86400/);
  assert.equal((await handle(req('/nope', { headers: { cookie } }), env)).status, 404);
});

test('suivi partagé: écriture puis lecture, validations', async () => {
  const env = mkEnv();
  const { cookie } = await login(env, 'jj');
  const h = { cookie, 'content-type': 'application/json' };
  const put = await handle(req('/api/state/suivi/12', { method: 'PUT', headers: h, body: JSON.stringify({ s: 'filme', note: 'ok' }) }), env);
  assert.equal(put.status, 200);
  const all = await (await handle(req('/api/state/suivi', { headers: { cookie } }), env)).json();
  assert.equal(all['12'].s, 'filme');
  assert.equal(all['12'].updatedBy, 'jaouad');
  assert.equal((await handle(req('/api/state/suivi/BAD%20ID', { method: 'PUT', headers: h, body: '{}' }), env)).status, 400);
  assert.equal((await handle(req('/api/state/suivi/13', { method: 'PUT', headers: h, body: JSON.stringify({ s: 'publie_direct' }) }), env)).status, 400);
  assert.equal((await handle(req('/api/state/suivi/13', { method: 'PUT', headers: h, body: '{pas du json' }), env)).status, 400);
});

test('SESSION_SECRET manquant: 500', async () => {
  assert.equal((await handle(req('/'), { OPERATOR_CODE: 'op' })).status, 500);
});

test('déconnexion efface le cookie', async () => {
  const r = await handle(req('/logout'), mkEnv());
  assert.match(r.headers.get('set-cookie'), /Max-Age=0/);
});
