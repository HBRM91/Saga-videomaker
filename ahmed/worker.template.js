// Radar Ahmed: password-protected site (Cloudflare Worker). Secret binding PASSWORD (never in the repo); KV binding NEWS holds the daily news.
const FILES = __FILES__;
const enc = new TextEncoder();
async function sha(s) { const d = await crypto.subtle.digest("SHA-256", enc.encode(s)); return [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, "0")).join(""); }
function same(a, b) { if (a.length !== b.length) return false; let r = 0; for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i); return r === 0; }
const HEAD = { "x-robots-tag": "noindex, nofollow", "cache-control": "no-store", "x-content-type-options": "nosniff", "referrer-policy": "no-referrer" };
const JSONH = { ...HEAD, "content-type": "application/json; charset=utf-8" };

function loginPage(error) {
  return new Response(`<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>Accès protégé · Radar Ahmed</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f4f7f5;font:16px/1.5 system-ui,sans-serif;color:#17211c}
form{background:#fff;border:1px solid #dde6e1;border-radius:16px;padding:28px;width:min(92vw,360px);box-shadow:0 6px 24px #0001}
h1{margin:0 0 4px;font-size:20px;color:#0f6b4f}p{margin:0 0 16px;color:#5d6b64;font-size:14px}
input,button{font:inherit;width:100%;padding:11px 12px;border-radius:10px;border:1px solid #cfdcd5;box-sizing:border-box}
button{margin-top:12px;background:#0f6b4f;color:#fff;border:0;cursor:pointer;font-weight:600}.e{color:#b42318;font-size:14px;margin-top:10px}</style></head>
<body><form method="post" action="/login"><h1>Radar Ahmed</h1><p>Finance · énergie verte · économie · accès privé</p>
<input type="password" name="password" placeholder="Mot de passe" autofocus required autocomplete="current-password"><button type="submit">Entrer</button>${error ? '<div class="e">Mot de passe incorrect.</div>' : ""}</form></body></html>`,
    { status: error ? 401 : 200, headers: { ...HEAD, "content-type": "text/html; charset=utf-8" } });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const token = await sha("ahmed-radar|" + env.PASSWORD);
    const cookie = (request.headers.get("cookie") || "").split(/;\s*/).find(c => c.startsWith("ahmed_auth="));
    const authed = !!cookie && same(cookie.slice(11), token);
    if (url.pathname === "/login" && request.method === "POST") {
      const pw = String((await request.formData()).get("password") || "");
      if (same(await sha("ahmed-radar|" + pw), token)) {
        return new Response(null, { status: 303, headers: { ...HEAD, location: "/", "set-cookie": `ahmed_auth=${token}; Path=/; Max-Age=2592000; HttpOnly; Secure; SameSite=Strict` } });
      }
      await new Promise(r => setTimeout(r, 800));
      return loginPage(true);
    }
    if (url.pathname === "/logout") {
      return new Response(null, { status: 303, headers: { ...HEAD, location: "/", "set-cookie": "ahmed_auth=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Strict" } });
    }
    if (!authed) return url.pathname === "/" ? loginPage(false) : new Response(null, { status: 303, headers: { ...HEAD, location: "/" } });

    if (url.pathname === "/api/index") {
      return new Response((await env.NEWS.get("index")) || '{"dates":[]}', { headers: JSONH });
    }
    const m = url.pathname.match(/^\/api\/news\/(\d{4}-\d{2}-\d{2})$/);
    if (m) {
      const v = await env.NEWS.get("news:" + m[1]);
      return v ? new Response(v, { headers: JSONH }) : new Response("{}", { status: 404, headers: JSONH });
    }
    const key = url.pathname === "/" ? "index.html" : url.pathname.slice(1);
    const f = FILES[key];
    if (!f) return new Response("Introuvable", { status: 404, headers: HEAD });
    return new Response(f.body, { headers: { ...HEAD, "content-type": f.type } });
  },
};
