// Password-protected static site (Cloudflare Worker). The password is the secret binding PASSWORD, never stored in the repo.
// Build: python3 deploy/build_worker.py  ->  deploy/dist/worker.js (embeds docs/bank/site)
const FILES = __FILES__;

const enc = new TextEncoder();
async function sha(s) {
  const d = await crypto.subtle.digest("SHA-256", enc.encode(s));
  return [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, "0")).join("");
}
function same(a, b) {
  if (a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return r === 0;
}
const HEAD = { "x-robots-tag": "noindex, nofollow", "cache-control": "no-store", "x-content-type-options": "nosniff", "referrer-policy": "no-referrer" };

function loginPage(error) {
  return new Response(`<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Accès protégé · Chef Jaouad</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#faf7f2;font:16px/1.5 system-ui,sans-serif;color:#1f2328}
form{background:#fff;border:1px solid #e7e1d6;border-radius:16px;padding:28px;width:min(92vw,360px);box-shadow:0 6px 24px #0001}
h1{margin:0 0 4px;font-size:20px;color:#7b1e3a}p{margin:0 0 16px;color:#6b7280;font-size:14px}
input,button{font:inherit;width:100%;padding:11px 12px;border-radius:10px;border:1px solid #d9d2c5;box-sizing:border-box}
button{margin-top:12px;background:#7b1e3a;color:#fff;border:0;cursor:pointer;font-weight:600}.e{color:#b42318;font-size:14px;margin-top:10px}</style></head>
<body><form method="post" action="/login"><h1>Chef Jaouad</h1><p>Banque d'idées · accès privé</p>
<input type="password" name="password" placeholder="Mot de passe" autofocus required autocomplete="current-password">
<button type="submit">Entrer</button>${error ? '<div class="e">Mot de passe incorrect.</div>' : ""}</form></body></html>`,
    { status: error ? 401 : 200, headers: { ...HEAD, "content-type": "text/html; charset=utf-8" } });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const token = await sha("saga-site|" + env.PASSWORD);
    const cookie = (request.headers.get("cookie") || "").split(/;\s*/).find(c => c.startsWith("saga_auth="));
    const authed = !!cookie && same(cookie.slice(10), token);

    if (url.pathname === "/login" && request.method === "POST") {
      const pw = String((await request.formData()).get("password") || "");
      if (same(await sha("saga-site|" + pw), token)) {
        return new Response(null, { status: 303, headers: { ...HEAD, location: "/",
          "set-cookie": `saga_auth=${token}; Path=/; Max-Age=2592000; HttpOnly; Secure; SameSite=Strict` } });
      }
      await new Promise(r => setTimeout(r, 800));
      return loginPage(true);
    }
    if (url.pathname === "/logout") {
      return new Response(null, { status: 303, headers: { ...HEAD, location: "/", "set-cookie": "saga_auth=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Strict" } });
    }
    if (!authed) {
      return url.pathname === "/" ? loginPage(false) : new Response(null, { status: 303, headers: { ...HEAD, location: "/" } });
    }
    const key = url.pathname === "/" ? "index.html" : url.pathname.slice(1);
    const f = FILES[key];
    if (!f) return new Response("Introuvable", { status: 404, headers: HEAD });
    const body = f.b64 ? Uint8Array.from(atob(f.b64), c => c.charCodeAt(0)) : f.body;
    return new Response(body, { headers: { ...HEAD, "content-type": f.type } });
  },
};
