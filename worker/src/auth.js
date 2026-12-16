const enc = new TextEncoder();
export const ROLES = ['jaouad', 'operateur'];

function b64url(buf) {
  let s = '';
  for (const b of new Uint8Array(buf)) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

async function hmac(secret, msg) {
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return b64url(await crypto.subtle.sign('HMAC', key, enc.encode(msg)));
}

export function safeEqual(a, b) {
  a = String(a); b = String(b);
  let r = a.length ^ b.length;
  const n = Math.max(a.length, b.length);
  for (let i = 0; i < n; i++) r |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
  return r === 0;
}

export async function signSession(role, secret, ttlSec, nowMs) {
  if (!ROLES.includes(role)) throw new Error('rôle inconnu');
  const exp = Math.floor(nowMs / 1000) + ttlSec;
  const body = `${role}.${exp}`;
  return `${body}.${await hmac(secret, body)}`;
}

export async function verifySession(token, secret, nowMs) {
  if (typeof token !== 'string') return null;
  const parts = token.split('.');
  if (parts.length !== 3) return null;
  const [role, expS, sig] = parts;
  if (!ROLES.includes(role)) return null;
  const exp = Number(expS);
  if (!Number.isInteger(exp) || exp * 1000 <= nowMs) return null;
  return safeEqual(sig, await hmac(secret, `${role}.${expS}`)) ? { role, exp } : null;
}

export function roleForCode(code, env) {
  const c = String(code ?? '');
  if (!c) return null;
  const operator = env.OPERATOR_CODE ?? env.PASSWORD;
  if (operator && safeEqual(c, operator)) return 'operateur';
  if (env.JAOUAD_CODE && safeEqual(c, env.JAOUAD_CODE)) return 'jaouad';
  return null;
}
