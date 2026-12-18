import { signSession, verifySession, roleForCode } from './auth.js';
import { createState, isSuiviKey, validateSuivi } from './state.js';
import { createBudget } from './budget.js';
import { runChat, history, clearHistory } from './chat.js';
import { listRecipes, startRun, stepRun, getRun, listRuns, deleteRun } from './agent.js';

const COOKIE = 'saga_session';
const TTL = 30 * 24 * 3600;
const SECURITY = { 'x-robots-tag': 'noindex, nofollow', 'x-content-type-options': 'nosniff', 'referrer-policy': 'no-referrer' };
const NO_STORE = { ...SECURITY, 'cache-control': 'no-store' };
const PUBLIC = new Set(['/manifest.webmanifest', '/favicon.svg', '/logo.svg', '/sw.js']);
const isPublic = p => PUBLIC.has(p) || p.startsWith('/pwa/');

const json = (obj, status = 200, extra = {}) =>
  new Response(JSON.stringify(obj), { status, headers: { ...NO_STORE, 'content-type': 'application/json; charset=utf-8', ...extra } });

const bytesOf = f => (f.b64 ? Uint8Array.from(atob(f.b64), c => c.charCodeAt(0)) : f.body);

function readCookie(request) {
  const c = (request.headers.get('cookie') || '').split(/;\s*/).find(x => x.startsWith(COOKIE + '='));
  return c ? c.slice(COOKIE.length + 1) : '';
}

function loginPage(error) {
  return new Response(`<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><meta name="theme-color" content="#7B1E3A"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><title>Accès privé · Chef Jaouad</title>
<style>*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;padding:20px;background:radial-gradient(120% 90% at 50% 0%,#4A1C2A 0%,#2B0F18 55%,#1B080E 100%);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;color:#F3E9DD}
form{width:min(100%,380px);padding:36px 30px 30px;border:1px solid #A8823F;outline:1px solid #A8823F33;outline-offset:6px;background:#2B0F18cc;text-align:center}
.m{width:46px;height:46px;margin:0 auto 16px;border:1px solid #A8823F;border-radius:50%;display:grid;place-items:center}
.m i{width:22px;height:22px;background:#DDB970;-webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M5 5h14v14H5z M12 .8 23.2 12 12 23.2.8 12z'/%3E%3C/svg%3E") center/contain no-repeat;mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M5 5h14v14H5z M12 .8 23.2 12 12 23.2.8 12z'/%3E%3C/svg%3E") center/contain no-repeat}
h1{margin:0 0 6px;font:500 30px/1.1 "Bodoni 72","Bodoni MT",Didot,"Playfair Display",Georgia,serif;letter-spacing:-.01em;color:#F3E9DD}
p{margin:0 0 22px;color:#C7B1AB;font-size:14px}
input,button{font:inherit;width:100%;padding:13px 14px;border-radius:3px;border:1px solid #A8823F88}
input{background:#1B080E;color:#F3E9DD;text-align:center;letter-spacing:.08em}input::placeholder{color:#C7B1AB;letter-spacing:0}
input:focus,button:focus-visible{outline:2px solid #DDB970;outline-offset:2px}
button{margin-top:12px;background:#DDB970;color:#2B0F18;border:0;cursor:pointer;font-weight:700;letter-spacing:.02em}button:hover{background:#E8C98A}
.e{color:#F0A99F;font-size:14px;margin-top:14px}</style></head>
<body><form method="post" action="/login"><div class="m" aria-hidden="true"><i></i></div><h1>Studio Chef Jaouad</h1><p>Accès privé. Entre ton code.</p>
<input type="password" name="code" placeholder="Code d'accès" autofocus required autocomplete="current-password" aria-label="Code d'accès">
<button type="submit">Entrer</button>${error ? '<div class="e" role="alert">Code incorrect.</div>' : ''}</form></body></html>`,
    { status: error ? 401 : 200, headers: { ...NO_STORE, 'content-type': 'text/html; charset=utf-8' } });
}

export function makeHandler({ files, now = () => Date.now(), delay = ms => new Promise(r => setTimeout(r, ms)), fetchImpl }) {
  function serveStatic(path) {
    const key = path === '/' ? 'index.html' : path.slice(1);
    const f = files[key];
    if (!f) return new Response('Introuvable', { status: 404, headers: NO_STORE });
    const cacheable = !!f.b64;
    return new Response(bytesOf(f), { headers: { ...SECURITY, 'content-type': f.type, 'cache-control': cacheable ? 'private, max-age=86400' : 'no-store' } });
  }

  return async function handle(request, env) {
    const url = new URL(request.url);
    const path = url.pathname;
    if (!env.SESSION_SECRET) return json({ error: 'SESSION_SECRET manquant' }, 500);

    if (path === '/login' && request.method === 'POST') {
      const role = roleForCode((await request.formData()).get('code'), env);
      if (!role) { await delay(800); return loginPage(true); }
      const token = await signSession(role, env.SESSION_SECRET, TTL, now());
      return new Response(null, { status: 303, headers: { ...NO_STORE, location: '/',
        'set-cookie': `${COOKIE}=${token}; Path=/; Max-Age=${TTL}; HttpOnly; Secure; SameSite=Strict` } });
    }
    if (path === '/logout') {
      return new Response(null, { status: 303, headers: { ...NO_STORE, location: '/',
        'set-cookie': `${COOKIE}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Strict` } });
    }
    if (isPublic(path)) return serveStatic(path);

    const session = await verifySession(readCookie(request), env.SESSION_SECRET, now());
    if (path.startsWith('/api/')) {
      if (!session) return json({ error: 'non_connecte' }, 401);
      if (path === '/api/me') return json({ role: session.role });
      if (!env.DB) return json({ error: 'base_indisponible' }, 503);
      const state = createState(env.DB, now);
      if (path === '/api/state/suivi' && request.method === 'GET') {
        const out = {};
        for (const r of await state.list('suivi:')) out[r.k.slice(6)] = { ...r.value, updatedAt: r.updatedAt, updatedBy: r.updatedBy };
        return json(out);
      }
      if (path.startsWith('/api/chat')) {
        const budget = createBudget(state, now);
        const wrap = r => json(r.json, r.status);
        const active = !!(env.OPENAI_API_KEY || env.MISTRAL_API_KEY || env.ANTHROPIC_API_KEY);
        if (path === '/api/chat/budget' && request.method === 'GET') return json({ ...(await budget.status()), actif: active });
        if (path === '/api/chat/history' && request.method === 'GET') return wrap(await history({ role: session.role, state }));
        if (path === '/api/chat/history' && request.method === 'DELETE') return wrap(await clearHistory({ role: session.role, state }));
        if (path === '/api/chat' && request.method === 'POST') {
          let body;
          try { body = await request.json(); } catch { return json({ error: 'json_invalide' }, 400); }
          return wrap(await runChat({ body, role: session.role, env, files, state, budget, fetchImpl: fetchImpl || globalThis.fetch }));
        }
        return json({ error: 'introuvable' }, 404);
      }
      if (path.startsWith('/api/agent')) {
        const deps = { role: session.role, env, files, state, budget: createBudget(state, now), fetchImpl: fetchImpl || globalThis.fetch, now };
        const wrap = r => json(r.json, r.status);
        if (path === '/api/agent/recipes' && request.method === 'GET') return wrap(listRecipes(deps));
        if (path === '/api/agent/runs' && request.method === 'GET') return wrap(await listRuns(deps));
        if (path === '/api/agent/runs' && request.method === 'POST') {
          let body;
          try { body = await request.json(); } catch { return json({ error: 'json_invalide' }, 400); }
          return wrap(await startRun({ ...deps, body }));
        }
        const a = path.match(/^\/api\/agent\/runs\/([A-Za-z0-9_-]{1,40})(\/step)?$/);
        if (a && a[2] && request.method === 'POST') return wrap(await stepRun({ ...deps, id: a[1] }));
        if (a && !a[2] && request.method === 'GET') return wrap(await getRun({ ...deps, id: a[1] }));
        if (a && !a[2] && request.method === 'DELETE') return wrap(await deleteRun({ ...deps, id: a[1] }));
        return json({ error: 'introuvable' }, 404);
      }
      const m = path.match(/^\/api\/state\/suivi\/(.+)$/);
      if (m && request.method === 'PUT') {
        let id;
        try { id = decodeURIComponent(m[1]); } catch { return json({ error: 'identifiant_invalide' }, 400); }
        const key = 'suivi:' + id;
        if (!isSuiviKey(key)) return json({ error: 'identifiant_invalide' }, 400);
        let body;
        try { body = await request.json(); } catch { return json({ error: 'json_invalide' }, 400); }
        const value = validateSuivi(body);
        if (!value) return json({ error: 'suivi_invalide' }, 400);
        await state.set(key, value, session.role);
        return json({ ok: true });
      }
      return json({ error: 'introuvable' }, 404);
    }
    if (!session) return path === '/' ? loginPage(false) : new Response(null, { status: 303, headers: { ...NO_STORE, location: '/' } });
    return serveStatic(path);
  };
}
