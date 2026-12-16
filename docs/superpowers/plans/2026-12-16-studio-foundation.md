# Studio Foundation (Étape 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Poser la fondation du Studio Chef Jaouad : design system bordeaux + safran sur crème (clair/sombre), navigation propre, icônes Lucide sans lettre ni emoji, photos Unsplash créditées, PWA installable, bundle de déploiement corrigé, et un Worker Cloudflare (`worker/`) avec authentification à deux rôles et état partagé D1 (suivi des idées).

**Architecture:** Le site reste statique (`docs/bank/site/`, JS sans framework, `MOUNT.<id>` + routage par hash). On y ajoute `tokens.css` (variables), `shell.css` (coque : barre latérale, tiroir mobile, toasts), un sprite d'icônes `icons.svg`, des polices auto-hébergées, `ui.js` (icône, toast, thème), `api.js` (client du Worker, repli local). Le Worker (`worker/src/`) sert le site embarqué + `/api/*` (cookie de session HMAC signé, rôles `jaouad` / `operateur`, état partagé dans D1 table `kv`). Aucune clé de fournisseur d'IA dans cette étape.

**Tech Stack:** Python 3 + pytest (tests, scripts d'outillage), Playwright Python (e2e, déjà installé avec Chromium), Node 22 (`node --test`, Worker en ES modules, `crypto.subtle`), Cloudflare Workers + D1 (déploiement à l'étape 5 seulement), `lucide-static` (ISC) et paquets fontsource (OFL) installés par npm dans des dossiers d'outillage, Pillow (webp).

**Spec:** `docs/superpowers/specs/2026-12-16-copilot-engine-design.md` (§4 architecture, §9 accès, §12 étape 1, §14 barre UX, §15 icônes/palette/images/assistant, §16 maquettes validées).

## Global Constraints

- Tout texte adressé à Jaouad est en **français uniquement** ; unités marocaines/métriques (°C, g/kg, ml/L, dirhams).
- **Aucune icône à lettre, aucun emoji dans l'interface** : le logo « J » et l'icône « in » disparaissent ; icônes = Lucide (licence ISC) en sprite SVG auto-hébergé ; pas d'emoji (✓ ✔ ✗ ⚠ ✂ 🎬 🎙 🎵 💬 💾 📂 🖼 💡 📚 🎥 🎨 ✨ 🧰 🗓️ ⬇ ＋ ↶ ↷ …) dans `index.html` ni dans les `.js` du site.
- Palette (spec §15), clair : fond `#FAF7F2`, surface `#FFFFFF`, encre `#1F2328`, atténué `#6B7280` (texte : `#5F6673`), ligne `#E7E1D6`, accent bordeaux `#7B1E3A`, safran `#C8962B` (petites marques décoratives seulement, jamais du texte ; texte safran = `#7A5A12`), ok `#1F7A4D`. Sombre : fond `#16120F`, surface `#1F1A16`, encre `#F3EEE7`, accent `#D4728F`, ligne `#2E2722`.
- Contraste **WCAG AA** (≥ 4,5:1 pour le texte) sur toutes les paires texte/fond des tokens, en clair et en sombre.
- Polices auto-hébergées (Inter variable, Source Serif 4 variable, Noto Naskh Arabic 400/600) ; plus aucun appel à Google Fonts.
- Photos Unsplash : téléchargées via le connecteur, **auto-hébergées**, créditées dans `img/CREDITS.json`, images du premier écran ≤ 600 Ko, pas de texte lisible ni de marque (CLAUDE.md : le plan montre un format, jamais une vraie marque).
- Cibles Lighthouse mobile : accessibilité ≥ 95, bonnes pratiques ≥ 95, performance ≥ 90.
- Les clés OpenAI / Anthropic / OpenRouter n'existent **que** comme secrets du Worker, jamais dans le dépôt ni le navigateur ; **cette étape n'en utilise aucune**.
- Plafonds de dépense IA (étape 3) : 2 $/jour et 25 $/mois ; l'IA ne marque jamais un script `valide`, un fait `pass` ni `publie`.
- **Rien n'est déployé et aucune clé n'est demandée** sans l'accord explicite de l'utilisateur (étape 5 uniquement sur « go » explicite).
- Le site de lecture est mis à jour en premier ; le rendu est vérifié avec Playwright avant de répondre (règle CLAUDE.md).
- Pas de secret dans le dépôt ; branche de travail `ccr-577e0fc3-7kd7pp` ; pas de PR sauf demande.
- Pied de chaque commit :
  ```
  Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_015hUcxwcRrbrPXMhku4kj2e
  ```

## Plans suivants (hors de ce plan)

Étape 2 « Mode Jaouad » (`#aujourdhui`, barre d'onglets basse mobile), étape 3 « Assistant IA » (`llm.js`, `lint.js`, budget, outils), étape 4 « Analytics », étape 5 « Déploiement » (sur « go » explicite). Chacune aura son plan, écrit quand l'étape précédente est livrée.

## File Structure

| Fichier | Rôle |
|---|---|
| `tools/site_bundle.py` (nouveau) | `collect_files(base)` : tous les fichiers du site → dict `{clé: {type, body | b64}}` |
| `deploy/build_worker.py`, `deploy/worker.template.js` | Ancien bundle protégé par mot de passe, corrigé (inclut JS/CSS/binaires) ; reste jusqu'à l'étape 5 |
| `tools/build_files_module.py` (nouveau) | Écrit `worker/src/files.generated.js` (ignoré par git) |
| `worker/package.json`, `worker/wrangler.toml`, `worker/schema.sql` | Config Worker + schéma D1 |
| `worker/src/auth.js` | Session HMAC, rôles, codes d'accès |
| `worker/src/state.js` | Accès D1 `kv`, validation du suivi |
| `worker/src/handler.js` | Routeur (login, `/api/*`, statique) ; `makeHandler()` testable |
| `worker/src/entry.js` | Point d'entrée Cloudflare |
| `worker/test/*.test.js` | Tests `node:test` (+ `fakeDb.js`) |
| `docs/bank/site/tokens.css` | Polices `@font-face` + variables clair/sombre |
| `docs/bank/site/app.css` | Composants hérités, repassés sur les tokens (script `tools/css_tokenise.py`) |
| `docs/bank/site/shell.css` | Coque : barre latérale, tiroir, barre du haut, focus, toasts, mouvement réduit |
| `docs/bank/site/ui.js` | `icon()`, `toast()`, thème |
| `docs/bank/site/api.js` | `window.API` (client `/api`, repli local) |
| `docs/bank/site/icons.svg`, `logo.svg`, `favicon.svg`, `manifest.webmanifest`, `sw.js`, `pwa/*.png` | Icônes, identité, PWA |
| `docs/bank/site/fonts/*.woff2`, `img/*.webp`, `img/CREDITS.json` | Polices et photos |
| `tools/icons/`, `tools/fonts/`, `tools/images/` | Scripts de fabrication (npm / PIL) |
| `tests/test_deploy_bundle.py`, `tests/test_worker_js.py`, `tests/test_site_design.py`, `tests/test_site_e2e.py` | Tests pytest |

---

### Task 1: Corriger le bundle de déploiement (bug : JS/CSS absents)

**Files:**
- Create: `tools/site_bundle.py`
- Modify: `deploy/build_worker.py`, `deploy/worker.template.js`
- Test: `tests/test_deploy_bundle.py`

**Interfaces:**
- Produces: `tools/site_bundle.py::collect_files(base: pathlib.Path = SITE) -> dict[str, dict]` ; chaque entrée = `{"type": str, "body": str}` (texte) ou `{"type": str, "b64": str}` (binaire). Clé = chemin relatif POSIX (`fonts/inter.woff2`). Extension inconnue → `SystemExit`. Constante `SITE`.

- [ ] **Step 1: Écrire le test qui échoue**

```python
# tests/test_deploy_bundle.py
import importlib.util, pathlib
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent

def load():
    spec = importlib.util.spec_from_file_location("site_bundle", ROOT / "tools" / "site_bundle.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod

def test_every_site_file_is_bundled():
    mod = load()
    files = mod.collect_files()
    site = ROOT / "docs" / "bank" / "site"
    on_disk = {p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()}
    assert set(files) == on_disk
    for key in ("index.html", "app.js", "app.css", "banque.js", "sources.js", "studio.js", "editor.js"):
        assert key in files, key

def test_binary_is_base64_and_text_is_inline(tmp_path):
    mod = load()
    (tmp_path / "a.js").write_text("let a=1;", encoding="utf-8")
    (tmp_path / "f.woff2").write_bytes(b"\x00\x01")
    files = mod.collect_files(tmp_path)
    assert files["a.js"] == {"type": "text/javascript; charset=utf-8", "body": "let a=1;"}
    assert files["f.woff2"] == {"type": "font/woff2", "b64": "AAE="}

def test_unknown_type_is_rejected(tmp_path):
    mod = load()
    (tmp_path / "x.exe").write_bytes(b"MZ")
    with pytest.raises(SystemExit):
        mod.collect_files(tmp_path)
```

- [ ] **Step 2: Lancer le test** — `pytest tests/test_deploy_bundle.py -q` → ÉCHEC (`tools/site_bundle.py` introuvable).

- [ ] **Step 3: Implémenter**

```python
# tools/site_bundle.py
"""Embarque tout le site (texte + binaire) dans un dict, pour le Worker."""
import base64
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "docs" / "bank" / "site"
TEXT = {
    ".html": "text/html; charset=utf-8", ".json": "application/json; charset=utf-8",
    ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json",
    ".txt": "text/plain; charset=utf-8",
}
BINARY = {
    ".woff2": "font/woff2", ".png": "image/png", ".jpg": "image/jpeg",
    ".webp": "image/webp", ".avif": "image/avif", ".ico": "image/x-icon",
}


def collect_files(base: pathlib.Path = SITE) -> dict:
    files = {}
    for p in sorted(base.rglob("*")):
        if not p.is_file():
            continue
        key = p.relative_to(base).as_posix()
        ext = p.suffix.lower()
        if ext in TEXT:
            files[key] = {"type": TEXT[ext], "body": p.read_text(encoding="utf-8")}
        elif ext in BINARY:
            files[key] = {"type": BINARY[ext], "b64": base64.b64encode(p.read_bytes()).decode("ascii")}
        else:
            raise SystemExit(f"Type de fichier non géré dans le site : {key}")
    return files
```

- [ ] **Step 4: Brancher l'ancien script de déploiement et le gabarit**

`deploy/build_worker.py` devient :

```python
"""Embed docs/bank/site into one Worker script: deploy/dist/worker.js."""
import json, pathlib, sys
root = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(root.parent / "tools"))
from site_bundle import collect_files  # noqa: E402

files = collect_files()
out = root / "dist"; out.mkdir(exist_ok=True)
js = (root / "worker.template.js").read_text(encoding="utf-8").replace("__FILES__", json.dumps(files, ensure_ascii=False))
(out / "worker.js").write_text(js, encoding="utf-8")
print(f"{out/'worker.js'}  {len(js)//1024} KB, {len(files)} fichiers")
```

Dans `deploy/worker.template.js`, remplacer la dernière ligne de réponse :

```js
    const f = FILES[key];
    if (!f) return new Response("Introuvable", { status: 404, headers: HEAD });
    const body = f.b64 ? Uint8Array.from(atob(f.b64), c => c.charCodeAt(0)) : f.body;
    return new Response(body, { headers: { ...HEAD, "content-type": f.type } });
```

- [ ] **Step 5: Test vert** — `pytest tests/test_deploy_bundle.py -q` → 3 passed. Vérifier aussi `python3 deploy/build_worker.py` (affiche « N fichiers » dont `app.js`).

- [ ] **Step 6: Commit**

```bash
git add tools/site_bundle.py deploy/build_worker.py deploy/worker.template.js tests/test_deploy_bundle.py
git commit -m "fix(deploy): le bundle embarque tout le site (JS, CSS, binaires) et pas seulement html/json" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" -m "Claude-Session: https://claude.ai/code/session_015hUcxwcRrbrPXMhku4kj2e"
```

---

### Task 2: Worker — sessions signées et rôles (`auth.js`)

**Files:**
- Create: `worker/package.json`, `worker/src/auth.js`
- Test: `worker/test/auth.test.js`

**Interfaces:**
- Produces: `ROLES = ['jaouad','operateur']` ; `safeEqual(a,b): boolean` ; `signSession(role, secret, ttlSec, nowMs): Promise<string>` (`role.exp.sig`) ; `verifySession(token, secret, nowMs): Promise<{role, exp}|null>` ; `roleForCode(code, env): 'operateur'|'jaouad'|null` (`env.OPERATOR_CODE ?? env.PASSWORD`, puis `env.JAOUAD_CODE`).

- [ ] **Step 1: `worker/package.json`**

```json
{
  "name": "chef-jaouad-studio-worker",
  "private": true,
  "type": "module",
  "scripts": { "test": "node --test test/auth.test.js test/state.test.js test/handler.test.js" }
}
```

- [ ] **Step 2: Test qui échoue**

```js
// worker/test/auth.test.js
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
  assert.equal(roleForCode('ancien', { PASSWORD: 'ancien' }), 'operateur'); // repli sur l'ancien mot de passe
  assert.equal(roleForCode('x', {}), null);
});

test('safeEqual', () => {
  assert.equal(safeEqual('abc', 'abc'), true);
  assert.equal(safeEqual('abc', 'abd'), false);
  assert.equal(safeEqual('abc', 'abcd'), false);
});
```

- [ ] **Step 3: Lancer** — `cd worker && node --test test/auth.test.js` → ÉCHEC (module absent).

- [ ] **Step 4: Implémenter**

```js
// worker/src/auth.js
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
```

- [ ] **Step 5: Tests verts** — `cd worker && node --test test/auth.test.js` → 6 tests passés.

- [ ] **Step 6: Commit** — `git add worker/package.json worker/src/auth.js worker/test/auth.test.js && git commit -m "feat(worker): sessions HMAC et deux rôles (jaouad, operateur)"` (+ pied de commit des Global Constraints).

---

### Task 3: Worker — état partagé D1 (`state.js`, `schema.sql`)

**Files:**
- Create: `worker/schema.sql`, `worker/src/state.js`, `worker/test/fakeDb.js`
- Test: `worker/test/state.test.js`

**Interfaces:**
- Consumes: rien.
- Produces: `createState(db, now = () => Date.now())` → `{ get(k), set(k, value, by), list(prefix) }` ; `get` → `{k, value, updatedAt, updatedBy}|null` ; `list` → tableau de ces objets triés par `k` ; `isSuiviKey(k): boolean` (`^suivi:[A-Za-z0-9_-]{1,40}$`) ; `validateSuivi(v): object|null` ; `SUIVI_STATES`. `fakeDb()` (D1 minimal en mémoire : `prepare(sql).bind(...).first()/run()/all()`).

- [ ] **Step 1: Schéma**

```sql
-- worker/schema.sql
CREATE TABLE IF NOT EXISTS kv (
  k TEXT PRIMARY KEY,
  v TEXT NOT NULL,
  updated_at INTEGER NOT NULL,
  updated_by TEXT NOT NULL
);
```

- [ ] **Step 2: Fausse base D1**

```js
// worker/test/fakeDb.js
export function fakeDb() {
  const rows = new Map();
  return {
    prepare(sql) {
      return {
        args: [],
        bind(...a) { this.args = a; return this; },
        async first() {
          if (/^SELECT .* FROM kv WHERE k = \?/.test(sql)) return rows.get(this.args[0]) ?? null;
          throw new Error('sql non géré: ' + sql);
        },
        async run() {
          if (/^INSERT INTO kv/.test(sql)) {
            const [k, v, t, by] = this.args;
            rows.set(k, { k, v, updated_at: t, updated_by: by });
            return { success: true };
          }
          throw new Error('sql non géré: ' + sql);
        },
        async all() {
          if (/FROM kv WHERE k LIKE \?/.test(sql)) {
            const p = String(this.args[0]).replace(/%$/, '');
            return { results: [...rows.values()].filter(r => r.k.startsWith(p)).sort((a, b) => (a.k < b.k ? -1 : 1)) };
          }
          throw new Error('sql non géré: ' + sql);
        },
      };
    },
  };
}
```

- [ ] **Step 3: Test qui échoue**

```js
// worker/test/state.test.js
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
```

- [ ] **Step 4: Lancer** → ÉCHEC. **Step 5: Implémenter**

```js
// worker/src/state.js
const KEY_RE = /^[a-z]{2,12}:[A-Za-z0-9_-]{1,40}$/;
const SUIVI_RE = /^suivi:[A-Za-z0-9_-]{1,40}$/;
export const SUIVI_STATES = ['idee', 'a_tourner', 'filme', 'monte', 'valide', 'publie'];
const MAX_CHARS = 200_000;

export const isSuiviKey = k => SUIVI_RE.test(String(k));

export function validateSuivi(v) {
  if (!v || typeof v !== 'object' || Array.isArray(v)) return null;
  const out = {};
  if (v.s !== undefined) { if (!SUIVI_STATES.includes(v.s)) return null; out.s = v.s; }
  if (v.note !== undefined) { if (typeof v.note !== 'string') return null; out.note = v.note.slice(0, 2000); }
  if (v.date !== undefined) { if (typeof v.date !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(v.date)) return null; out.date = v.date; }
  return out;
}

const row = r => ({ k: r.k, value: JSON.parse(r.v), updatedAt: r.updated_at, updatedBy: r.updated_by });

export function createState(db, now = () => Date.now()) {
  return {
    async get(k) {
      const r = await db.prepare('SELECT k, v, updated_at, updated_by FROM kv WHERE k = ?').bind(k).first();
      return r ? row(r) : null;
    },
    async set(k, value, by) {
      if (!KEY_RE.test(String(k))) throw new Error('clé invalide');
      const v = JSON.stringify(value);
      if (v.length > MAX_CHARS) throw new Error('valeur trop grande');
      await db.prepare(
        'INSERT INTO kv (k, v, updated_at, updated_by) VALUES (?, ?, ?, ?) ' +
        'ON CONFLICT(k) DO UPDATE SET v = excluded.v, updated_at = excluded.updated_at, updated_by = excluded.updated_by'
      ).bind(k, v, now(), by).run();
    },
    async list(prefix) {
      const r = await db.prepare('SELECT k, v, updated_at, updated_by FROM kv WHERE k LIKE ? ORDER BY k').bind(prefix + '%').all();
      return r.results.map(row);
    },
  };
}
```

- [ ] **Step 6: Tests verts** — `cd worker && node --test test/state.test.js` → 5 passés.
- [ ] **Step 7: Commit** — `feat(worker): état partagé D1 (table kv) et validation du suivi`.

---

### Task 4: Worker — routeur, statique, point d'entrée, test pytest

**Files:**
- Create: `worker/src/handler.js`, `worker/src/entry.js`, `worker/wrangler.toml`, `tools/build_files_module.py`, `tests/test_worker_js.py`
- Modify: `.gitignore`
- Test: `worker/test/handler.test.js`

**Interfaces:**
- Consumes: `signSession`, `verifySession`, `roleForCode` (Task 2) ; `createState`, `isSuiviKey`, `validateSuivi` (Task 3) ; `collect_files` (Task 1).
- Produces: `makeHandler({files, now?, delay?}) -> async (request, env) => Response`. Cookie `saga_session`. Routes : `POST /login` (champ `code`), `GET /logout`, `GET /api/me` → `{role}`, `GET /api/state/suivi` → `{[id]: {s?, note?, date?, updatedAt, updatedBy}}`, `PUT /api/state/suivi/:id` (corps JSON) → `{ok:true}`. Chemins publics sans connexion : `/manifest.webmanifest`, `/favicon.svg`, `/logo.svg`, `/sw.js`, `/pwa/*`. `env`: `SESSION_SECRET`, `OPERATOR_CODE` (ou `PASSWORD`), `JAOUAD_CODE`, `DB`.

- [ ] **Step 1: Test qui échoue**

```js
// worker/test/handler.test.js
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
  const js = await handle(req('/app.js'), env);
  assert.equal(js.status, 303);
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
  const badId = await handle(req('/api/state/suivi/BAD%20ID', { method: 'PUT', headers: h, body: '{}' }), env);
  assert.equal(badId.status, 400);
  const badState = await handle(req('/api/state/suivi/13', { method: 'PUT', headers: h, body: JSON.stringify({ s: 'publie_direct' }) }), env);
  assert.equal(badState.status, 400);
  const badJson = await handle(req('/api/state/suivi/13', { method: 'PUT', headers: h, body: '{pas du json' }), env);
  assert.equal(badJson.status, 400);
});

test('SESSION_SECRET manquant: 500', async () => {
  const r = await handle(req('/'), { OPERATOR_CODE: 'op' });
  assert.equal(r.status, 500);
});

test('déconnexion efface le cookie', async () => {
  const r = await handle(req('/logout'), mkEnv());
  assert.match(r.headers.get('set-cookie'), /Max-Age=0/);
});
```

- [ ] **Step 2: Lancer** → ÉCHEC. **Step 3: Implémenter `handler.js`**

```js
// worker/src/handler.js
import { signSession, verifySession, roleForCode } from './auth.js';
import { createState, isSuiviKey, validateSuivi } from './state.js';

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
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#FAF7F2;font:16px/1.5 system-ui,sans-serif;color:#1F2328}
@media(prefers-color-scheme:dark){body{background:#16120F;color:#F3EEE7}form{background:#1F1A16!important;border-color:#2E2722!important}p{color:#A79F94!important}input{background:#16120F!important;color:#F3EEE7!important;border-color:#2E2722!important}h1{color:#D4728F!important}button{background:#D4728F!important;color:#1A0E12!important}}
form{background:#fff;border:1px solid #E7E1D6;border-radius:16px;padding:28px;width:min(92vw,360px);box-shadow:0 6px 24px #0001}
img{width:44px;height:44px;display:block;margin-bottom:12px}h1{margin:0 0 4px;font-size:20px;color:#7B1E3A}p{margin:0 0 16px;color:#5F6673;font-size:14px}
input,button{font:inherit;width:100%;padding:12px;border-radius:10px;border:1px solid #D9D2C5;box-sizing:border-box}
button{margin-top:12px;background:#7B1E3A;color:#fff;border:0;cursor:pointer;font-weight:600}.e{color:#B42318;font-size:14px;margin-top:10px}</style></head>
<body><form method="post" action="/login"><img src="/logo.svg" alt=""><h1>Studio Chef Jaouad</h1><p>Accès privé. Entre ton code.</p>
<input type="password" name="code" placeholder="Code d'accès" autofocus required autocomplete="current-password" aria-label="Code d'accès">
<button type="submit">Entrer</button>${error ? '<div class="e" role="alert">Code incorrect.</div>' : ''}</form></body></html>`,
    { status: error ? 401 : 200, headers: { ...NO_STORE, 'content-type': 'text/html; charset=utf-8' } });
}

export function makeHandler({ files, now = () => Date.now(), delay = ms => new Promise(r => setTimeout(r, ms)) }) {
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
      const m = path.match(/^\/api\/state\/suivi\/(.+)$/);
      if (m && request.method === 'PUT') {
        const key = 'suivi:' + decodeURIComponent(m[1]);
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
```

Note : le suivi existant garde, pour une même idée, `s`/`date` et `note` écrits séparément côté client ; le client (Task 11) envoie toujours l'enregistrement complet de l'idée (fusion locale avant envoi), donc le `set` serveur remplace la ligne.

- [ ] **Step 4: `entry.js`, `wrangler.toml`, générateur du module de fichiers**

```js
// worker/src/entry.js
import { FILES } from './files.generated.js';
import { makeHandler } from './handler.js';

const handle = makeHandler({ files: FILES });
export default { fetch: (request, env) => handle(request, env) };
```

```toml
# worker/wrangler.toml  (le database_id réel est renseigné à l'étape 5, sur « go » de l'utilisateur)
name = "chef-jaouad-studio"
main = "src/entry.js"
compatibility_date = "2026-11-01"

[[d1_databases]]
binding = "DB"
database_name = "chef-jaouad-studio"
database_id = "00000000-0000-0000-0000-000000000000"
```

```python
# tools/build_files_module.py
"""Écrit worker/src/files.generated.js (le site embarqué). Ignoré par git."""
import json, pathlib, sys
here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from site_bundle import collect_files  # noqa: E402

out = here.parent / "worker" / "src" / "files.generated.js"
files = collect_files()
out.write_text("export const FILES = " + json.dumps(files, ensure_ascii=False) + ";\n", encoding="utf-8")
print(f"{out}  {out.stat().st_size // 1024} Ko, {len(files)} fichiers")
```

Ajouter à `.gitignore` : `worker/src/files.generated.js` et `tools/images/raw/` et `tools/**/node_modules/`.

- [ ] **Step 5: Test pytest qui lance les tests Node**

```python
# tests/test_worker_js.py
import pathlib, shutil, subprocess
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent

@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_worker_node_tests_pass():
    files = sorted(str(p) for p in (ROOT / "worker" / "test").glob("*.test.js"))
    assert files, "aucun test Worker trouvé"
    r = subprocess.run(["node", "--test", *files], capture_output=True, text=True, cwd=ROOT / "worker")
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1500:]
```

- [ ] **Step 6: Tout vert** — `cd worker && node --test test/auth.test.js test/state.test.js test/handler.test.js` (≈ 20 tests) puis `pytest tests/test_worker_js.py -q` ; vérifier aussi `python3 tools/build_files_module.py` (écrit le module ; non commité).
- [ ] **Step 7: Commit** — `feat(worker): routeur (connexion, /api, statique), D1, point d'entrée`.

---

### Task 5: Design tokens, polices auto-hébergées, `app.css` repassé sur les tokens

**Files:**
- Create: `tools/fonts/fetch.sh`, `docs/bank/site/tokens.css`, `docs/bank/site/fonts/*.woff2`, `tools/css_tokenise.py`
- Modify: `docs/bank/site/app.css`
- Test: `tests/test_site_design.py`

**Interfaces:**
- Produces: variables CSS (clair par défaut, `[data-theme="dark"]` pour le sombre) : `--bg --surf --ink --mute --line --acc --acc-ink --acc-soft --gold --gold-ink --ok --ok-bg --ok-line --warn --warn-bg --bad --bad-bg --info --info-bg --info-line --violet --violet-bg --note-bg --note-line --soft --chip`, plus alias hérités (`--card`, `--accent`, `--yellow`, `--r`) ; familles `Inter`, `Source Serif 4`, `Noto Naskh Arabic` ; `tools/css_tokenise.py` convertit les hex de `app.css` en `var(--…)`.

- [ ] **Step 1: Récupérer les polices (npm, licences OFL)**

```bash
# tools/fonts/fetch.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
dest="$here/../../docs/bank/site/fonts"
mkdir -p "$dest" "$here/work"
cd "$here/work"
npm init -y >/dev/null 2>&1
npm install --no-audit --no-fund @fontsource-variable/inter@5.3.2 @fontsource-variable/source-serif-4@5.3.2 @fontsource/noto-naskh-arabic@5.3.1
cp node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2 "$dest/inter-latin-wght-normal.woff2"
cp node_modules/@fontsource-variable/source-serif-4/files/source-serif-4-latin-wght-normal.woff2 "$dest/source-serif-4-latin-wght-normal.woff2"
cp node_modules/@fontsource/noto-naskh-arabic/files/noto-naskh-arabic-arabic-400-normal.woff2 "$dest/noto-naskh-arabic-400.woff2"
cp node_modules/@fontsource/noto-naskh-arabic/files/noto-naskh-arabic-arabic-600-normal.woff2 "$dest/noto-naskh-arabic-600.woff2"
printf 'Inter, Source Serif 4, Noto Naskh Arabic : SIL Open Font License 1.1 (via fontsource).\n' > "$dest/LICENSE.txt"
ls -l "$dest"
```

Lancer `bash tools/fonts/fetch.sh` ; le dossier `tools/fonts/work/` est ignoré par git (ajouter `tools/fonts/work/` à `.gitignore`).

- [ ] **Step 2: Test qui échoue**

```python
# tests/test_site_design.py
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "docs" / "bank" / "site"
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")

def lum(h):
    h = h.lstrip("#"); r, g, b = (int(h[i:i+2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)

def tokens(block):
    return dict(re.findall(r"--([a-z-]+):\s*(#[0-9A-Fa-f]{6})", block))

def blocks():
    css = (SITE / "tokens.css").read_text(encoding="utf-8")
    light = css.split(":root", 1)[1].split("}", 1)[0]
    dark = css.split('[data-theme="dark"]', 1)[1].split("}", 1)[0]
    return tokens(light), tokens(dark)

PAIRS = [("ink", "bg"), ("ink", "surf"), ("mute", "bg"), ("mute", "surf"), ("acc", "bg"), ("acc", "surf"),
         ("acc-ink", "acc"), ("gold-ink", "bg"), ("gold-ink", "surf"), ("ok", "ok-bg"), ("warn", "warn-bg"),
         ("bad", "bad-bg"), ("info", "info-bg"), ("violet", "violet-bg"), ("ink", "note-bg"), ("ink", "chip"),
         ("acc", "acc-soft"), ("mute", "chip")]

def test_contrast_aa_light_and_dark():
    light, dark = blocks()
    bad = []
    for name, theme in (("clair", light), ("sombre", dark)):
        for fg, bg in PAIRS:
            assert fg in theme and bg in theme, (name, fg, bg)
            r = ratio(theme[fg], theme[bg])
            if r < 4.5:
                bad.append((name, fg, bg, round(r, 2)))
    assert not bad, bad

def test_spec_palette_values():
    light, dark = blocks()
    assert light["bg"].upper() == "#FAF7F2" and light["acc"].upper() == "#7B1E3A" and light["ink"].upper() == "#1F2328"
    assert dark["bg"].upper() == "#16120F" and dark["acc"].upper() == "#D4728F"

def test_no_hex_outside_tokens():
    for name in ("app.css", "shell.css"):
        p = SITE / name
        if p.exists():
            assert not HEX.findall(p.read_text(encoding="utf-8")), f"hex en dur dans {name}"

def test_fonts_selfhosted_no_google():
    for f in ("inter-latin-wght-normal.woff2", "source-serif-4-latin-wght-normal.woff2",
              "noto-naskh-arabic-400.woff2", "noto-naskh-arabic-600.woff2"):
        assert (SITE / "fonts" / f).stat().st_size > 5000, f
    for p in SITE.glob("*.html"):
        assert "googleapis" not in p.read_text(encoding="utf-8")
```

- [ ] **Step 3: Lancer** → ÉCHEC (tokens.css absent).

- [ ] **Step 4: Écrire `tokens.css`**

```css
/* docs/bank/site/tokens.css : polices auto-hébergées + variables de design (spec §14-§15) */
@font-face{font-family:"Inter";src:url("fonts/inter-latin-wght-normal.woff2") format("woff2");font-weight:100 900;font-display:swap}
@font-face{font-family:"Source Serif 4";src:url("fonts/source-serif-4-latin-wght-normal.woff2") format("woff2");font-weight:200 900;font-display:swap}
@font-face{font-family:"Noto Naskh Arabic";src:url("fonts/noto-naskh-arabic-400.woff2") format("woff2");font-weight:400;font-display:swap}
@font-face{font-family:"Noto Naskh Arabic";src:url("fonts/noto-naskh-arabic-600.woff2") format("woff2");font-weight:600 700;font-display:swap}

:root{
  color-scheme:light;
  --bg:#FAF7F2;--surf:#FFFFFF;--ink:#1F2328;--mute:#5F6673;--line:#E7E1D6;
  --acc:#7B1E3A;--acc-ink:#FFFFFF;--acc-soft:#F4E6EA;
  --gold:#C8962B;--gold-ink:#7A5A12;
  --ok:#1F7A4D;--ok-bg:#DCF3E6;--ok-line:#BFE3CF;
  --warn:#8A5A0F;--warn-bg:#FDF0D5;
  --bad:#B42318;--bad-bg:#FDE3E0;
  --info:#2A4A9B;--info-bg:#E8EEFC;--info-line:#CFD8F6;
  --violet:#6B2A86;--violet-bg:#F3E6F6;
  --note-bg:#FFF6E0;--note-line:#F0DCA8;
  --soft:#F7F4EE;--chip:#F1ECE3;--on-photo:#FFFFFF;
  /* alias hérités (composants existants) */
  --card:var(--surf);--accent:var(--acc);--yellow:var(--gold);--r:14px;
  --font-sans:"Inter",system-ui,-apple-system,"Segoe UI",sans-serif;
  --font-serif:"Source Serif 4",Georgia,serif;
  --font-ar:"Noto Naskh Arabic","Geeza Pro",serif;
}
[data-theme="dark"]{
  color-scheme:dark;
  --bg:#16120F;--surf:#1F1A16;--ink:#F3EEE7;--mute:#A79F94;--line:#2E2722;
  --acc:#D4728F;--acc-ink:#1A0E12;--acc-soft:#2B1A20;
  --gold:#C8962B;--gold-ink:#E0B14E;
  --ok:#58C08A;--ok-bg:#14281E;--ok-line:#24523A;
  --warn:#E0B14E;--warn-bg:#2D2412;
  --bad:#F0857A;--bad-bg:#35181A;
  --info:#8FA8F0;--info-bg:#1B2238;--info-line:#34406A;
  --violet:#C79BDC;--violet-bg:#2A1E33;
  --note-bg:#2A2212;--note-line:#4A3C1C;
  --soft:#1A1612;--chip:#26201B;
}
```

(Si un couple échoue au test de contraste, ajuster uniquement la valeur du token fautif vers plus sombre en clair / plus clair en sombre, jamais le seuil.)

- [ ] **Step 5: Script de conversion des hex de `app.css`**

```python
# tools/css_tokenise.py
"""Remplace les couleurs hex de app.css par des variables (var(--…)). Usage: python3 tools/css_tokenise.py docs/bank/site/app.css"""
import pathlib, re, sys

MAP = {
    "#fff": "surf", "#fdf0d5": "warn-bg", "#dcf3e6": "ok-bg", "#2a4a9b": "info", "#e8eefc": "info-bg",
    "#fde3e0": "bad-bg", "#f3e6f6": "violet-bg", "#eee": "line", "#6b2a86": "violet", "#1f7a4d": "ok",
    "#fff6e0": "note-bg", "#f7f4ee": "soft", "#f1ece2": "chip", "#f0dca8": "note-line", "#e9f6ef": "ok-bg",
    "#bfe3cf": "ok-line", "#555": "mute", "#ffd23f": "gold", "#fbf9f5": "soft", "#faf7f2": "bg",
    "#eef2ff": "info-bg", "#cfd8f6": "info-line", "#c8962b": "gold", "#c2410c": "warn", "#b7791f": "warn",
    "#b42318": "bad", "#8a6d00": "warn", "#7b1e3a": "acc", "#6b7280": "mute", "#4b4338": "ink",
    "#3a0f1c": "acc", "#1f2328": "ink", "#111": "ink", "#000": "ink", "#e7e1d6": "line",
}
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")

def convert(css: str) -> str:
    # un « #fff » utilisé comme couleur de texte/trait sur fond accent devient acc-ink
    css = re.sub(r"(?<![-\w])(color|fill|stroke)\s*:\s*#fff\b", r"\1:var(--acc-ink)", css, flags=re.I)
    def sub(m):
        key = m.group(0).lower()
        if key not in MAP:
            raise SystemExit(f"couleur sans token: {m.group(0)}")
        return f"var(--{MAP[key]})"
    return HEX.sub(sub, css)

if __name__ == "__main__":
    p = pathlib.Path(sys.argv[1])
    p.write_text(convert(p.read_text(encoding="utf-8")), encoding="utf-8")
    print("ok", p)
```

- [ ] **Step 6: Convertir et nettoyer `app.css`**
  1. `python3 tools/css_tokenise.py docs/bank/site/app.css` (si « couleur sans token », ajouter la couleur à `MAP` avec le token sémantique le plus proche et relancer).
  2. Supprimer de `app.css` la ligne `:root{…}` d'origine (les variables vivent dans `tokens.css`) et les règles de l'ancienne coque : `.top`, `.brand`, `.brand b`, `.brand small`, `.logo`, `nav`, `nav::-webkit-scrollbar`, `nav a`, `nav a.on`, `main`, ainsi que `font:16px/1.5 Inter,...` du `body` (remplacée par `shell.css`). Les règles `section{display:none}section.on{display:block}` restent.
  3. Remplacer `input,select,textarea{... background:var(--surf) ...}` si nécessaire pour qu'il utilise `var(--surf)` (déjà fait par le script).
  4. Les zones arabes (`.ar`, `[dir=rtl]`) : ajouter `font-family:var(--font-ar)` à la règle `.ar` existante.
- [ ] **Step 7: Tests verts** — `pytest tests/test_site_design.py -q` (4 tests).
- [ ] **Step 8: Commit** — `feat(site): tokens de design clair/sombre, polices auto-hébergées, app.css sur variables`.

---

### Task 6: Sprite d'icônes Lucide et identité sans lettre

**Files:**
- Create: `tools/icons/package.json`, `tools/icons/used.json`, `tools/icons/build.mjs`, `docs/bank/site/icons.svg`, `docs/bank/site/icons.LICENSE.txt`, `docs/bank/site/logo.svg`, `docs/bank/site/favicon.svg`, `docs/bank/site/ui.js`
- Modify: `docs/bank/site/banque.js`, `sources.js`, `studio.js`, `editor.js`, `app.js` (emojis et glyphes → icônes ou texte)
- Test: `tests/test_site_design.py` (ajouts)

**Interfaces:**
- Produces: `window.icon(name, cls?) -> string` (HTML `<svg class="ic …" aria-hidden="true"><use href="icons.svg#name"/></svg>`), `window.iconEl(name) -> SVGElement`, sprite avec `<symbol id="{name}">` pour chaque nom de `used.json`.

- [ ] **Step 1: Liste des icônes utilisées** — `tools/icons/used.json` :

```json
["lightbulb","library","briefcase","clapperboard","mic","palette","sparkles","scissors","wrench","calendar-days",
 "sun","moon","menu","x","check","check-circle","x-circle","triangle-alert","clapperboard","upload","download",
 "save","folder-open","image","music","message-square","plus","undo-2","redo-2","play","pause","copy","external-link",
 "chevron-right","chevron-down","search","video","film","send","bot","info","trash-2","settings","log-out","file-text","flag","list-checks"]
```

- [ ] **Step 2: Générateur du sprite**

```json
// tools/icons/package.json
{ "name": "saga-icons-build", "private": true, "type": "module", "dependencies": { "lucide-static": "^0.468.0" } }
```

```js
// tools/icons/build.mjs
import { readFileSync, writeFileSync, copyFileSync, existsSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(here, '../../docs/bank/site');
const names = [...new Set(JSON.parse(readFileSync(resolve(here, 'used.json'), 'utf8')))].sort();
const symbols = names.map(n => {
  const p = resolve(here, 'node_modules/lucide-static/icons', n + '.svg');
  if (!existsSync(p)) throw new Error('icône Lucide introuvable: ' + n);
  const inner = readFileSync(p, 'utf8').replace(/<svg[^>]*>/, '').replace('</svg>', '').replace(/<!--.*?-->/gs, '').trim();
  return `<symbol id="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${inner}</symbol>`;
});
writeFileSync(resolve(out, 'icons.svg'), `<svg xmlns="http://www.w3.org/2000/svg" style="display:none">\n${symbols.join('\n')}\n</svg>\n`);
copyFileSync(resolve(here, 'node_modules/lucide-static/LICENSE'), resolve(out, 'icons.LICENSE.txt'));
console.log(names.length + ' icônes → icons.svg');
```

Lancer : `cd tools/icons && npm install --no-audit --no-fund && node build.mjs` (si une icône est introuvable dans la version installée, la remplacer dans `used.json` par son équivalent Lucide le plus proche, ex. `check-circle` → `circle-check`, `x-circle` → `circle-x`, `triangle-alert` → `alert-triangle`). Ajouter `tools/icons/node_modules/` à `.gitignore`.

- [ ] **Step 3: Logo et favicon (étiquette alimentaire + loupe safran, aucune lettre)**

```xml
<!-- docs/bank/site/logo.svg (aussi copié en favicon.svg) -->
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="Chef Jaouad : l'étiquette sous la loupe">
  <rect width="64" height="64" rx="14" fill="#7B1E3A"/>
  <path d="M16 14h22l10 10v26a2 2 0 0 1-2 2H18a2 2 0 0 1-2-2V16a2 2 0 0 1 2-2z" fill="#FAF7F2"/>
  <path d="M38 14v10h10" fill="none" stroke="#7B1E3A" stroke-width="2" stroke-linejoin="round"/>
  <path d="M22 32h16M22 38h12M22 44h8" stroke="#7B1E3A" stroke-width="2.4" stroke-linecap="round"/>
  <circle cx="42" cy="42" r="8" fill="#C8962B" fill-opacity=".18" stroke="#C8962B" stroke-width="3.4"/>
  <path d="M48 48l6 6" stroke="#C8962B" stroke-width="3.8" stroke-linecap="round"/>
</svg>
```

`cp docs/bank/site/logo.svg docs/bank/site/favicon.svg`.

- [ ] **Step 4: `ui.js`**

```js
// docs/bank/site/ui.js : icônes (sprite Lucide), toasts, thème
(function () {
  const NS = 'http://www.w3.org/2000/svg';
  window.icon = (name, cls) => `<svg class="ic${cls ? ' ' + cls : ''}" aria-hidden="true" focusable="false"><use href="icons.svg#${name}"/></svg>`;
  window.iconEl = name => {
    const s = document.createElementNS(NS, 'svg'); s.setAttribute('class', 'ic'); s.setAttribute('aria-hidden', 'true'); s.setAttribute('focusable', 'false');
    const u = document.createElementNS(NS, 'use'); u.setAttribute('href', 'icons.svg#' + name); s.append(u); return s;
  };
  // sprite injecté une fois (fonctionne aussi hors-ligne via le service worker)
  fetch('icons.svg').then(r => r.text()).then(t => { const d = document.createElement('div'); d.innerHTML = t; document.body.prepend(d.firstElementChild); }).catch(() => {});
  window.toast = (msg, kind) => {
    let box = document.getElementById('toasts');
    if (!box) { box = document.createElement('div'); box.id = 'toasts'; box.setAttribute('role', 'status'); box.setAttribute('aria-live', 'polite'); document.body.append(box); }
    const t = document.createElement('div'); t.className = 'toast' + (kind ? ' ' + kind : ''); t.textContent = msg; box.append(t);
    setTimeout(() => t.remove(), 3200);
  };
  window.THEME = {
    get() { return localStorage.getItem('studio.theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); },
    set(v) { localStorage.setItem('studio.theme', v); document.documentElement.dataset.theme = v === 'dark' ? 'dark' : 'light';
      const m = document.querySelector('meta[name=theme-color]'); if (m) m.content = v === 'dark' ? '#16120F' : '#7B1E3A'; },
    toggle() { this.set(this.get() === 'dark' ? 'light' : 'dark'); }
  };
})();
```

Le sprite est référencé par `<use href="icons.svg#id">` (fichier externe, fonctionne en HTTP) ; l'injection inline ci-dessus sert de repli pour les navigateurs qui refusent `<use>` externe. Le script inline qui pose `data-theme` avant le premier rendu est dans `index.html` (Task 7).

- [ ] **Step 5: Remplacer tous les emojis/glyphes de l'interface.** Commande de repérage : `grep -nP "[\x{2190}-\x{21FF}\x{2600}-\x{27BF}\x{1F000}-\x{1FFFF}\x{FF0B}\x{2713}\x{2714}]" docs/bank/site/*.js docs/bank/site/index.html`. Règles de remplacement :
  - `'🎬 '+i.statut` (banque.js:46) → étiquette sans glyphe : `i.statut`.
  - `'⚠ '+weak+' point…'` (banque.js:51) → `el('span','tag risk-medium')` avec `innerHTML = icon('triangle-alert') + ' ' + texte`.
  - `'✂️ Monter dans l’éditeur'` (banque.js:80, studio.js:56) → bouton avec `innerHTML = icon('scissors') + ' Monter dans l’éditeur'`.
  - `'🎬 Prochaine à tourner : '` (banque.js:116) → `el('span','')` avec `innerHTML = icon('clapperboard') + ' Prochaine à tourner : '`.
  - editor.js:194-202 : `＋ Vidéos / images` → `icon('plus')`, `🎙 Voix` → `icon('mic')`, `🎵` → `icon('music')`, `💬 Sous-titres .srt` → `icon('message-square')`, `＋ Mot-clé` → `icon('plus')`, `✂ Couper (S)` → `icon('scissors')`, `↶`/`↷` → `icon('undo-2')`/`icon('redo-2')` avec `aria-label`, `💾 Projet` → `icon('save')`, `📂 Ouvrir` → `icon('folder-open')`, `⬇ Exporter la vidéo` → `icon('download')`, `🖼 Image` → `icon('image')`. Les helpers `btn()`/`fileBtn()` de editor.js construisent déjà des éléments à partir d'un libellé : les faire accepter `{icon, label}` ou une chaîne HTML (affecter `innerHTML` uniquement pour des libellés constants du code, jamais pour des données utilisateur).
  - studio.js:127 (`⚠ ✂ ✓ ✗` dans le linter) → `icon('triangle-alert')`, `icon('check')`, `icon('x')` ; sources.js:36 (`✔`) → `icon('check')` ; app.js:5 `'Copié ✓'` → `'Copié'` (le toast confirme).
  - Aucun emoji dans les titres/`data-icon` : voir Task 7.
- [ ] **Step 6: Tests (ajouter à `tests/test_site_design.py`)**

```python
import json, subprocess

EMOJI = re.compile("[←-⇿☀-➿\U0001F000-\U0001FFFF＋✓✔✗]")

def test_no_emoji_or_glyph_icons_in_ui_sources():
    for name in ("index.html", "app.js", "banque.js", "sources.js", "studio.js", "editor.js", "ui.js", "shell.css"):
        p = SITE / name
        if p.exists():
            hits = EMOJI.findall(p.read_text(encoding="utf-8"))
            assert not hits, (name, hits[:5])

def test_icon_sprite_has_every_used_icon():
    used = set(json.loads((ROOT / "tools" / "icons" / "used.json").read_text()))
    sprite = (SITE / "icons.svg").read_text(encoding="utf-8")
    ids = set(re.findall(r'<symbol id="([a-z0-9-]+)"', sprite))
    assert used <= ids, used - ids
    assert (SITE / "icons.LICENSE.txt").exists()

def test_icons_referenced_in_code_exist():
    ids = set(re.findall(r'<symbol id="([a-z0-9-]+)"', (SITE / "icons.svg").read_text(encoding="utf-8")))
    ref = set()
    for p in SITE.glob("*.js"):
        ref |= set(re.findall(r"icon(?:El)?\('([a-z0-9-]+)'", p.read_text(encoding="utf-8")))
    html = (SITE / "index.html").read_text(encoding="utf-8")
    ref |= set(re.findall(r'data-icon="([a-z0-9-]+)"', html))
    assert ref <= ids, ref - ids

def test_logo_has_no_letter():
    for n in ("logo.svg", "favicon.svg"):
        svg = (SITE / n).read_text(encoding="utf-8")
        assert "<text" not in svg
```

- [ ] **Step 7: Tests verts** (le test `test_icons_referenced_in_code_exist` passe une fois Task 7 faite pour `data-icon` ; l'exécuter à la fin de Task 7). Commit : `feat(site): icônes Lucide en sprite, logo sans lettre, emojis retirés de l'interface`.

---

### Task 7: Coque (shell) : barre latérale, tiroir mobile, thème, accessibilité

**Files:**
- Create: `docs/bank/site/shell.css`
- Modify: `docs/bank/site/index.html`, `docs/bank/site/app.js`
- Test: `tests/test_site_e2e.py`

**Interfaces:**
- Consumes: `icon()`, `THEME`, `toast` (Task 6), tokens (Task 5).
- Produces: structure `<div class="app"><aside class="side">…<nav id="nav">…</nav></aside><div class="main-col"><header class="topbar">…</header><main id="main">…</main></div></div>` ; `app.js` génère les liens de `#nav` avec `icon(s.dataset.icon)` + titre, pose `aria-current="page"` ; la route par défaut reste `#banque` ; `SECTIONS`, `MOUNT`, `STUDIO`, `BANQUE`, `SUIVI`, `el`, `copyBtn` inchangés (autres scripts en dépendent).

- [ ] **Step 1: Test e2e qui échoue (Playwright Python, serveur statique local)**

```python
# tests/test_site_e2e.py
import contextlib, functools, http.server, pathlib, threading
import pytest

pw = pytest.importorskip("playwright.sync_api")
ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "docs" / "bank" / "site"

@pytest.fixture(scope="module")
def base_url():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()

@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()

def open_page(browser, base_url, w, h, scheme="light"):
    ctx = browser.new_context(viewport={"width": w, "height": h}, color_scheme=scheme)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base_url + "/index.html#banque")
    page.wait_for_selector("#list .card")
    return ctx, page, errors

@pytest.mark.parametrize("w,h", [(390, 844), (1280, 800)])
def test_no_horizontal_overflow_and_no_js_errors(browser, base_url, w, h):
    ctx, page, errors = open_page(browser, base_url, w, h)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert errors == []
    ctx.close()

def test_navigation_between_sections(browser, base_url):
    ctx, page, _ = open_page(browser, base_url, 1280, 800)
    page.click('#nav a[href="#sources"]')
    page.wait_for_selector("#sources.on")
    assert page.get_attribute('#nav a[href="#sources"]', "aria-current") == "page"
    assert page.get_attribute('#nav a[href="#banque"]', "aria-current") is None
    ctx.close()

def test_mobile_drawer_opens_and_closes(browser, base_url):
    ctx, page, _ = open_page(browser, base_url, 390, 844)
    assert not page.is_visible(".side")
    page.click("#menu-btn")
    assert page.is_visible(".side")
    page.click('#nav a[href="#plan"]')
    page.wait_for_selector("#plan.on")
    assert not page.is_visible(".side")
    ctx.close()

def test_dark_theme_follows_system_and_toggle(browser, base_url):
    ctx, page, _ = open_page(browser, base_url, 1280, 800, scheme="dark")
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.click("#theme-btn")
    assert page.evaluate("document.documentElement.dataset.theme") == "light"
    ctx.close()

def test_no_letter_icons_in_nav(browser, base_url):
    ctx, page, _ = open_page(browser, base_url, 1280, 800)
    for a in page.query_selector_all("#nav a"):
        assert a.query_selector("svg.ic"), a.inner_text()
    assert page.query_selector(".logo") is None
    ctx.close()
```

- [ ] **Step 2: Lancer** → ÉCHEC. **Step 3: Nouveau `index.html`** (conserver tel quel le contenu des `<section>` — seuls l'en-tête, le `<head>` et `data-icon` changent) :

```html
<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#7B1E3A">
<meta name="robots" content="noindex">
<title>Studio · Chef Jaouad</title>
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="manifest" href="manifest.webmanifest" crossorigin="use-credentials">
<link rel="preload" href="fonts/inter-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="tokens.css">
<link rel="stylesheet" href="app.css">
<link rel="stylesheet" href="shell.css">
<script>
  (function(){var t=localStorage.getItem('studio.theme')||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');document.documentElement.dataset.theme=t==='dark'?'dark':'light';})();
</script>
</head>
<body>
<a class="skip" href="#main">Aller au contenu</a>
<div class="app">
  <aside class="side" id="side" aria-label="Navigation principale">
    <div class="brand"><img src="logo.svg" alt="" width="36" height="36"><div><b>Studio Chef Jaouad</b><small>Le chef qui lit l'étiquette à ta place</small></div></div>
    <nav id="nav" aria-label="Sections"></nav>
    <div class="side-foot"><button type="button" class="btn sm ghost" id="theme-btn" aria-label="Changer de thème"></button></div>
  </aside>
  <div class="scrim" id="scrim" hidden></div>
  <div class="main-col">
    <header class="topbar"><button type="button" class="icon-btn" id="menu-btn" aria-label="Ouvrir le menu" aria-controls="side" aria-expanded="false"></button><b id="page-title"></b></header>
    <main id="main" tabindex="-1">
      <!-- sections existantes inchangées, sauf data-icon -->
    </main>
  </div>
</div>
<script src="ui.js"></script>
<script src="app.js"></script>
<script src="api.js"></script>
<script src="banque.js"></script>
<script src="sources.js"></script>
<script src="studio.js"></script>
<script src="editor.js"></script>
<script>if('serviceWorker' in navigator){addEventListener('load',function(){navigator.serviceWorker.register('sw.js').catch(function(){});});}</script>
</body>
</html>
```

Les `data-icon` des sections deviennent : banque `lightbulb`, sources `library`, linkedin `briefcase`, reels `clapperboard`, podcast `mic`, marque `palette`, atelier `sparkles`, editeur `scissors`, outils `wrench`, plan `calendar-days`. Aucune section ne porte d'emoji ni de lettre. (`api.js` est créé à la Task 11 ; en attendant, créer un `api.js` vide commenté pour que le test passe, ou n'ajouter la balise qu'à la Task 11.)

- [ ] **Step 4: `shell.css`** (aucune couleur hex ; uniquement des variables)

```css
/* docs/bank/site/shell.css : coque de l'application */
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 var(--font-sans);-webkit-font-smoothing:antialiased}
h1,h2{font-family:var(--font-serif);font-weight:600;letter-spacing:-.01em}
h2{color:var(--acc)}
.ic{width:1.15em;height:1.15em;vertical-align:-.2em;flex:none;stroke:currentColor}
.skip{position:absolute;left:-999px;top:8px;background:var(--acc);color:var(--acc-ink);padding:8px 12px;border-radius:8px;z-index:100}
.skip:focus{left:8px}
:focus-visible{outline:2px solid var(--acc);outline-offset:2px;border-radius:6px}

.app{display:grid;grid-template-columns:260px minmax(0,1fr);min-height:100vh}
.side{position:sticky;top:0;height:100vh;overflow:auto;background:var(--surf);border-right:1px solid var(--line);display:flex;flex-direction:column;padding:16px 12px}
.brand{display:flex;gap:10px;align-items:center;padding:4px 8px 16px}
.brand img{border-radius:10px}
.brand b{display:block;font-size:15px}.brand small{color:var(--mute);font-size:12px;line-height:1.3;display:block}
#nav{display:flex;flex-direction:column;gap:2px;overflow:visible;margin:0;padding:0}
#nav a{display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:10px;color:var(--ink);text-decoration:none;font-size:15px;opacity:1;white-space:normal}
#nav a:hover{background:var(--chip)}
#nav a[aria-current="page"]{background:var(--acc-soft);color:var(--acc);font-weight:600}
.side-foot{margin-top:auto;padding:12px 8px 0}
.main-col{min-width:0}
.topbar{display:none}
main{max-width:1040px;margin:0 auto;padding:24px 28px 64px}
main:focus{outline:none}
.btn.ghost{background:transparent;border:1px solid var(--line);color:var(--ink)}
.icon-btn{display:inline-grid;place-items:center;width:44px;height:44px;border-radius:12px;border:1px solid var(--line);background:var(--surf);color:var(--ink);cursor:pointer}
.scrim{position:fixed;inset:0;background:rgb(0 0 0 / .45);z-index:40}

#toasts{position:fixed;left:50%;bottom:20px;transform:translateX(-50%);display:grid;gap:8px;z-index:90;width:min(92vw,420px)}
.toast{background:var(--ink);color:var(--bg);padding:10px 14px;border-radius:12px;font-size:14px;box-shadow:0 8px 24px rgb(0 0 0 / .25)}
.toast.err{background:var(--bad);color:var(--acc-ink)}

@media(max-width:819px){
  .app{grid-template-columns:minmax(0,1fr)}
  .side{position:fixed;inset:0 auto 0 0;width:min(86vw,320px);z-index:50;transform:translateX(-102%);transition:transform .2s ease;box-shadow:0 0 32px rgb(0 0 0 / .25)}
  .side.open{transform:none}
  .side:not(.open){visibility:hidden}
  .topbar{display:flex;align-items:center;gap:10px;position:sticky;top:0;z-index:30;background:var(--bg);border-bottom:1px solid var(--line);padding:8px 12px;padding-top:max(8px,env(safe-area-inset-top))}
  .topbar b{font-family:var(--font-serif);font-size:18px;color:var(--acc)}
  main{padding:16px 14px 48px}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important;scroll-behavior:auto!important}}
```

(`:not(.open){visibility:hidden}` fait que `is_visible(".side")` est faux fermé sur mobile ; sur ordinateur la règle `@media(max-width:819px)` ne s'applique pas.)

- [ ] **Step 5: Adapter `app.js`** (remplacer le bloc nav + route ; le reste du fichier inchangé)

```js
const SECTIONS=[...document.querySelectorAll('main > section')];
const nav=$('#nav'), side=$('#side'), scrim=$('#scrim'), menuBtn=$('#menu-btn'), themeBtn=$('#theme-btn');
SECTIONS.forEach(s=>{const a=el('a',''); a.href='#'+s.id; a.dataset.id=s.id; a.append(iconEl(s.dataset.icon), document.createTextNode(s.dataset.title)); nav.append(a);});
menuBtn.append(iconEl('menu'));
function setDrawer(open){side.classList.toggle('open',open); scrim.hidden=!open; menuBtn.setAttribute('aria-expanded',String(open));}
menuBtn.onclick=()=>setDrawer(!side.classList.contains('open'));
scrim.onclick=()=>setDrawer(false);
addEventListener('keydown',e=>{if(e.key==='Escape') setDrawer(false);});
function paintTheme(){themeBtn.textContent=''; themeBtn.append(iconEl(THEME.get()==='dark'?'sun':'moon'), document.createTextNode(THEME.get()==='dark'?' Thème clair':' Thème sombre'));}
themeBtn.onclick=()=>{THEME.toggle(); paintTheme();}; paintTheme();
const READY={};
function route(){
  const id=(location.hash||'#banque').slice(1); const sec=SECTIONS.find(s=>s.id===id)||SECTIONS[0];
  SECTIONS.forEach(s=>s.classList.toggle('on',s===sec));
  [...nav.children].forEach(a=>{const on=a.dataset.id===sec.id; a.classList.toggle('on',on); if(on) a.setAttribute('aria-current','page'); else a.removeAttribute('aria-current');});
  $('#page-title').textContent=sec.dataset.title; document.title=sec.dataset.title+' · Studio Chef Jaouad';
  setDrawer(false);
  if(!READY[sec.id] && window.MOUNT && MOUNT[sec.id]){READY[sec.id]=true; MOUNT[sec.id](sec);}
  window.scrollTo(0,0);
}
```

(Supprimer l'ancienne boucle `SECTIONS.forEach(... s.dataset.icon+' '+...)` et l'ancienne `route()`.)

- [ ] **Step 6: Tests verts** — `pytest tests/test_site_e2e.py tests/test_site_design.py -q` (le test du sprite référencé passe maintenant).
- [ ] **Step 7: Commit** — `feat(site): nouvelle coque (barre latérale, tiroir mobile, thème clair/sombre, accessibilité)`.

---

### Task 8: Photos Unsplash auto-hébergées et crédits

**Files:**
- Create: `tools/images/sources.json`, `tools/images/build.py`, `docs/bank/site/img/*.webp`, `docs/bank/site/img/CREDITS.json`
- Modify: `docs/bank/site/index.html`, `docs/bank/site/shell.css` (bandeau d'en-tête de la Banque)
- Test: `tests/test_site_design.py` (ajouts)

**Interfaces:**
- Produces: `img/<slug>-480.webp`, `-960.webp`, `-1440.webp` pour chaque photo ; `img/CREDITS.json` = liste `{slug, id, photographe, url_photo, url_unsplash, alt_fr, drapeau?}`.

- [ ] **Step 1: Télécharger via le connecteur** (obligatoire pour enregistrer le téléchargement) : pour chaque id de `sources.json`, appeler `mcp__Unsplash__download_asset` puis récupérer le fichier avec `curl` dans `tools/images/raw/` (dossier ignoré par git). Ids : `t5p4Jqet4OU` (bocaux, **héros**), `hbqWOEyy0x4` (épices, drapeau `review` : étiquettes de prix génériques lisibles, à remplacer si l'utilisateur le demande), `mYMB3fYPt1Y` (herbes). Si le lien de téléchargement n'est plus valide, relancer `mcp__Unsplash__search_photos` avec « moroccan spices jars », « fresh herbs market » et choisir des photos sans texte lisible.

```json
// tools/images/sources.json
[
  {"slug":"bocaux","id":"t5p4Jqet4OU","photographe":"Bartosz Kwitkowski","alt_fr":"Bocaux de verre d'épices alignés sur une étagère en bois"},
  {"slug":"epices","id":"hbqWOEyy0x4","photographe":"Tomasz Anusiewicz","alt_fr":"Étal d'épices en vrac sur un marché","drapeau":"review"},
  {"slug":"herbes","id":"mYMB3fYPt1Y","photographe":"Lena Kudryavtseva","alt_fr":"Bouquets d'herbes fraîches posés sur une table"}
]
```

- [ ] **Step 2: Test qui échoue**

```python
def test_images_credited_and_light():
    credits = json.loads((SITE / "img" / "CREDITS.json").read_text(encoding="utf-8"))
    assert credits, "aucun crédit"
    for c in credits:
        for k in ("slug", "id", "photographe", "url_photo", "alt_fr"):
            assert c.get(k), (c.get("slug"), k)
        for w in (480, 960, 1440):
            assert (SITE / "img" / f'{c["slug"]}-{w}.webp').exists()
    imgs = {p.name for p in (SITE / "img").glob("*.webp")}
    used = set(re.findall(r'img/([a-z0-9-]+-\d+\.webp)', (SITE / "index.html").read_text(encoding="utf-8")))
    assert used <= imgs, used - imgs
    # image(s) du premier écran: 960 px au plus, <= 600 Ko
    for n in used:
        assert (SITE / "img" / n).stat().st_size <= 600_000, n
    slugs = {c["slug"] for c in credits}
    for n in imgs:
        assert n.rsplit("-", 1)[0] in slugs, n
```

- [ ] **Step 3: `build.py`**

```python
# tools/images/build.py
"""Convertit les photos brutes (tools/images/raw/<id>.jpg) en webp 480/960/1440 et écrit img/CREDITS.json."""
import json, pathlib
from PIL import Image

here = pathlib.Path(__file__).resolve().parent
out = here.parent.parent / "docs" / "bank" / "site" / "img"
out.mkdir(exist_ok=True)
credits = []
for s in json.loads((here / "sources.json").read_text(encoding="utf-8")):
    raw = here / "raw" / f"{s['id']}.jpg"
    if not raw.exists():
        raise SystemExit(f"photo brute manquante: {raw} (télécharger via le connecteur Unsplash)")
    im = Image.open(raw).convert("RGB")
    for w in (480, 960, 1440):
        h = round(im.height * w / im.width)
        im.resize((w, h), Image.LANCZOS).save(out / f"{s['slug']}-{w}.webp", "WEBP", quality=72, method=6)
    entry = {k: s[k] for k in ("slug", "id", "photographe", "alt_fr") if k in s}
    entry["url_photo"] = f"https://unsplash.com/photos/{s['id']}"
    entry["url_unsplash"] = "https://unsplash.com/?utm_source=chef_jaouad_studio&utm_medium=referral"
    entry["licence"] = "Licence Unsplash (usage libre, crédit apprécié)"
    if "drapeau" in s:
        entry["drapeau"] = s["drapeau"]
    credits.append(entry)
(out / "CREDITS.json").write_text(json.dumps(credits, ensure_ascii=False, indent=2), encoding="utf-8")
print(len(credits), "photos →", out)
```

Lancer `python3 tools/images/build.py`, puis `ls -l docs/bank/site/img` (le 960 doit rester ≤ 600 Ko ; sinon baisser `quality`).

- [ ] **Step 4: Bandeau d'en-tête de la Banque** (premier écran, en haut de `<section id="banque">`, avant `.subtabs`) :

```html
<figure class="hero">
  <img src="img/bocaux-960.webp" srcset="img/bocaux-480.webp 480w, img/bocaux-960.webp 960w, img/bocaux-1440.webp 1440w" sizes="(max-width: 819px) 100vw, 1000px" width="960" height="540" alt="Bocaux de verre d'épices alignés sur une étagère en bois" fetchpriority="high">
  <figcaption><b>50 idées, une seule promesse :</b> lire l'étiquette à ta place.</figcaption>
</figure>
```

Dans `shell.css` : `.hero{position:relative;margin:0 0 16px;border-radius:var(--r);overflow:hidden;background:var(--chip)} .hero img{display:block;width:100%;height:clamp(140px,26vw,240px);object-fit:cover} .hero figcaption{position:absolute;inset:auto 0 0 0;padding:16px;color:var(--on-photo);background:linear-gradient(transparent,rgb(0 0 0 / .62));font-size:15px}`. (`--on-photo` est défini dans `tokens.css` à la Task 5 : texte blanc sur voile sombre, identique en clair et en sombre.)

Ajouter aussi dans le pied de l'onglet Outils (ou `index.html`) une ligne « Photos : Unsplash — voir `img/CREDITS.json` » via un lien « Crédits photos » qui charge le JSON et affiche photographe + lien (fonction `MOUNT.outils` existante : ajouter un bloc en fin de section dans `studio.js`, avec `fetch('img/CREDITS.json')`).

- [ ] **Step 5: Tests verts, commit** — `feat(site): photos Unsplash auto-hébergées, crédits, bandeau Banque`.

---

### Task 9: PWA (manifeste, service worker, icônes)

**Files:**
- Create: `docs/bank/site/manifest.webmanifest`, `docs/bank/site/sw.js`, `docs/bank/site/pwa/icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `tools/pwa/make_icons.py`
- Test: `tests/test_site_e2e.py` (ajouts), `tests/test_site_design.py` (ajouts)

- [ ] **Step 1: Manifeste**

```json
{
  "name": "Studio Chef Jaouad",
  "short_name": "Chef Jaouad",
  "description": "Le chef qui lit l'étiquette à ta place : banque d'idées, tournage et suivi.",
  "lang": "fr",
  "start_url": "./index.html#banque",
  "scope": "./",
  "display": "standalone",
  "background_color": "#FAF7F2",
  "theme_color": "#7B1E3A",
  "icons": [
    {"src": "pwa/icon-192.png", "sizes": "192x192", "type": "image/png"},
    {"src": "pwa/icon-512.png", "sizes": "512x512", "type": "image/png"},
    {"src": "pwa/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}
  ]
}
```

- [ ] **Step 2: Icônes PNG rendues depuis `logo.svg` avec Playwright** :

```python
# tools/pwa/make_icons.py
import pathlib
from playwright.sync_api import sync_playwright

site = pathlib.Path(__file__).resolve().parent.parent.parent / "docs" / "bank" / "site"
svg = (site / "logo.svg").read_text(encoding="utf-8")
(site / "pwa").mkdir(exist_ok=True)

def render(size, pad, name, page):
    inner = int(size * (1 - 2 * pad))
    page.set_viewport_size({"width": size, "height": size})
    page.set_content(f'<body style="margin:0;background:#7B1E3A;display:grid;place-items:center;width:{size}px;height:{size}px">'
                     f'<div style="width:{inner}px;height:{inner}px">{svg}</div></body>')
    page.screenshot(path=str(site / "pwa" / name))

with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    render(192, 0.0, "icon-192.png", pg); render(512, 0.0, "icon-512.png", pg); render(512, 0.12, "icon-maskable-512.png", pg)
    b.close()
print("icônes PWA écrites")
```

`python3 tools/pwa/make_icons.py` (le logo a déjà ses coins arrondis ; pour l'icône 192/512 non masquable on garde le fond bordeaux plein écran, acceptable).

- [ ] **Step 3: Service worker** (cache statique d'abord, réseau d'abord pour JSON/API ; jamais de cache de `/api` ni de `/login`)

```js
// docs/bank/site/sw.js
const VERSION = 'studio-v1';
const SHELL = ['./', 'index.html', 'tokens.css', 'app.css', 'shell.css', 'ui.js', 'app.js', 'api.js', 'banque.js', 'sources.js', 'studio.js', 'editor.js',
  'icons.svg', 'logo.svg', 'favicon.svg', 'fonts/inter-latin-wght-normal.woff2', 'fonts/source-serif-4-latin-wght-normal.woff2',
  'fonts/noto-naskh-arabic-400.woff2', 'fonts/noto-naskh-arabic-600.woff2'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL).catch(() => {})).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request; const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin) return;
  if (url.pathname.startsWith('/api/') || url.pathname === '/login' || url.pathname === '/logout') return;
  const dataFile = /\.(json)$/.test(url.pathname);
  if (dataFile) { // réseau d'abord, cache en secours
    e.respondWith(fetch(req).then(r => { const copy = r.clone(); caches.open(VERSION).then(c => c.put(req, copy)); return r; }).catch(() => caches.match(req)));
    return;
  }
  e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(r => { if (r.ok) { const copy = r.clone(); caches.open(VERSION).then(c => c.put(req, copy)); } return r; })));
});
```

- [ ] **Step 4: Tests** — ajouter à `test_site_design.py` :

```python
def test_manifest_valid_and_icons_exist():
    m = json.loads((SITE / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert m["display"] == "standalone" and m["lang"] == "fr"
    assert {i["sizes"] for i in m["icons"]} >= {"192x192", "512x512"}
    assert any(i.get("purpose") == "maskable" for i in m["icons"])
    for i in m["icons"]:
        assert (SITE / i["src"]).stat().st_size > 500
```

et à `test_site_e2e.py` :

```python
def test_service_worker_registers_and_manifest_loads(browser, base_url):
    ctx, page, _ = open_page(browser, base_url, 390, 844)
    page.wait_for_function("navigator.serviceWorker.ready.then(()=>true)", timeout=10000)
    assert page.evaluate("fetch('manifest.webmanifest').then(r=>r.json()).then(j=>j.short_name)") == "Chef Jaouad"
    ctx.close()
```

- [ ] **Step 5: Tests verts, commit** — `feat(site): PWA installable (manifeste, service worker, icônes)`.

---

### Task 10: Suivi partagé côté site (`api.js`, repli local)

**Files:**
- Create: `docs/bank/site/api.js`
- Modify: `docs/bank/site/app.js` (objet `SUIVI`), `docs/bank/site/banque.js` (rafraîchir après chargement serveur)
- Test: `tests/test_site_e2e.py` (ajouts)

**Interfaces:**
- Consumes: routes `/api/me`, `GET /api/state/suivi`, `PUT /api/state/suivi/:id` (Task 4).
- Produces: `window.API = { me(): Promise<{role}|null>, getSuivi(): Promise<object|null>, putSuivi(id, record): Promise<boolean> }` ; `SUIVI.set(k, v)` écrit en local puis (si connecté) envoie `PUT` de l'enregistrement complet après 600 ms ; `SUIVI.sync(): Promise<boolean>` charge le serveur et fusionne (plus récent gagne selon `updatedAt` vs `_t` local) ; événement `document` `suivi:sync` quand la fusion change quelque chose.

- [ ] **Step 1: Test e2e (route simulée, sans Worker réel)**

```python
def test_suivi_syncs_with_server_when_connected(browser, base_url):
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    puts = []
    page.route("**/api/me", lambda r: r.fulfill(status=200, content_type="application/json", body='{"role":"jaouad"}'))
    page.route("**/api/state/suivi", lambda r: r.fulfill(status=200, content_type="application/json",
        body='{"1":{"s":"valide","updatedAt":9999999999999,"updatedBy":"operateur"}}'))
    page.route("**/api/state/suivi/*", lambda r: (puts.append((r.request.url.rsplit("/", 1)[1], r.request.post_data)), r.fulfill(status=200, content_type="application/json", body='{"ok":true}')))
    page.goto(base_url + "/index.html#banque")
    page.wait_for_selector("#list .card")
    # l'état serveur est fusionné dans le suivi local
    page.wait_for_function("JSON.parse(localStorage.getItem('studio.suivi')||'{}')['1']?.s === 'valide'")
    page.evaluate("SUIVI.set('2', {s:'filme'})")
    page.wait_for_function("true", timeout=1500)
    page.wait_for_timeout(900)
    assert any(k == "2" and '"filme"' in body for k, body in puts), puts
    ctx.close()

def test_suivi_works_offline_when_not_connected(browser, base_url):
    ctx, page, errors = open_page(browser, base_url, 1280, 800)  # le serveur statique n'a pas /api: 404
    page.evaluate("SUIVI.set('3', {s:'a_tourner'})")
    assert page.evaluate("JSON.parse(localStorage.getItem('studio.suivi'))['3'].s") == "a_tourner"
    assert errors == []
    ctx.close()
```

- [ ] **Step 2: Lancer** → ÉCHEC. **Step 3: `api.js`**

```js
// docs/bank/site/api.js : client du Worker (/api). Repli silencieux quand le site est ouvert hors du Worker.
(function () {
  async function j(path, init) {
    try {
      const r = await fetch(path, Object.assign({ credentials: 'same-origin' }, init));
      if (!r.ok) return null;
      return await r.json();
    } catch (_) { return null; }
  }
  window.API = {
    me: () => j('/api/me'),
    getSuivi: () => j('/api/state/suivi'),
    async putSuivi(id, record) {
      const out = await j('/api/state/suivi/' + encodeURIComponent(id), {
        method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify(record)
      });
      return !!(out && out.ok);
    }
  };
})();
```

- [ ] **Step 4: `SUIVI` dans `app.js`** (remplacer l'objet existant, en gardant `STATES`, `get`, `key`) :

```js
window.SUIVI={
  key:'studio.suivi',
  get(){try{return JSON.parse(localStorage.getItem('studio.suivi')||'{}');}catch(_){return {};}},
  _save(d){localStorage.setItem('studio.suivi',JSON.stringify(d));},
  _timers:{}, online:null,
  set(k,v){
    const d=this.get(); d[k]=Object.assign(d[k]||{},v,{_t:Date.now()}); this._save(d);
    clearTimeout(this._timers[k]); this._timers[k]=setTimeout(()=>this._push(k),600);
  },
  async _push(k){
    if(!window.API) return;
    if(this.online===null) this.online=!!(await API.me());
    if(!this.online) return;
    const {s,note,date}=this.get()[k]||{}; const rec={}; if(s) rec.s=s; if(note!==undefined) rec.note=note; if(date) rec.date=date;
    await API.putSuivi(k,rec);
  },
  async sync(){
    if(!window.API) return false;
    const me=await API.me(); this.online=!!me; if(!me) return false;
    const srv=await API.getSuivi(); if(!srv) return false;
    const d=this.get(); let changed=false;
    for(const [k,r] of Object.entries(srv)){
      const loc=d[k];
      if(!loc || (r.updatedAt||0)>(loc._t||0)){ d[k]=Object.assign({},loc,{s:r.s,note:r.note,date:r.date,_t:r.updatedAt}); changed=true; }
      else if((loc._t||0)>(r.updatedAt||0)) this._push(k);
    }
    for(const k of Object.keys(d)) if(!(k in srv)) this._push(k);
    if(changed){this._save(d); document.dispatchEvent(new Event('suivi:sync'));}
    return true;
  },
  STATES:[['idee','Idée'],['a_tourner','À tourner'],['filme','Filmé'],['monte','Brouillon monté'],['valide','Validé par Jaouad'],['publie','Publié']]
};
```

Et à la fin de `app.js`, après `route` : `addEventListener('load',()=>SUIVI.sync());` ; dans `banque.js`, repeindre le tableau de bord et les cartes quand `suivi:sync` se déclenche (`document.addEventListener('suivi:sync',()=>{ /* appeler la fonction existante qui rend la liste et le dashboard */ })` — repérer dans banque.js la fonction de rendu appelée par les filtres, probablement `render()`, et l'appeler).

- [ ] **Step 5: Tests verts** — `pytest tests/test_site_e2e.py -q`. Commit : `feat(site): suivi partagé via le Worker avec repli local`.

---

### Task 11: Documentation, vérification visuelle, suite complète, push

**Files:**
- Modify: `docs/STUDIO.md`, `CLAUDE.md`, `.gitignore`
- Create: `docs/bank/site/` captures non commitées (dans le scratchpad)

- [ ] **Step 1: Mettre à jour les docs**
  - `docs/STUDIO.md` : nouvelle section « Fondation (16 déc. 2026) » : design system (tokens, clair/sombre), icônes Lucide (sprite, pas de lettre/emoji), polices et photos auto-hébergées + crédits, PWA, Worker (`worker/`, rôles, `kv`), commandes `python3 tools/build_files_module.py`, `cd worker && node --test …`, `bash tools/fonts/fetch.sh`, `node tools/icons/build.mjs`, `python3 tools/images/build.py`, `python3 tools/pwa/make_icons.py`.
  - `CLAUDE.md` § Studio web : ajouter 3 lignes : interface sans lettre ni emoji (Lucide), tokens obligatoires (aucun hex en dur hors `tokens.css`), Worker/PWA présents mais **déployés seulement sur « go » explicite**.
  - `.gitignore` : `worker/src/files.generated.js`, `tools/images/raw/`, `tools/fonts/work/`, `tools/icons/node_modules/`.
- [ ] **Step 2: Vérification Playwright visuelle** (règle CLAUDE.md) : lancer `python3 -m http.server 8765 --directory docs/bank/site` en arrière-plan, puis script Python Playwright qui prend 4 captures (390×844 et 1280×800, clair et sombre) de `#banque` et `#sources` vers le dossier scratchpad ; les ouvrir avec Read et contrôler : bandeau photo, nav à icônes sans lettre, cartes lisibles en sombre, aucun débordement horizontal. Arrêter le serveur : `pkill -f "http.server 8765"`.
- [ ] **Step 3: Audit optionnel Lighthouse** si `npx lighthouse` est disponible hors-ligne (sinon l'indiquer à l'utilisateur sans bloquer) : viser a11y ≥ 95, best-practices ≥ 95, perf ≥ 90 (mobile).
- [ ] **Step 4: Suite complète** — `pytest -q` en arrière-plan (≈ 3,5 min) : tout vert (les 62 tests existants + nouveaux).
- [ ] **Step 5: Commit et push**

```bash
git add -A
git commit -m "docs(studio): fondation (design system, PWA, Worker) documentée; vérification visuelle" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" -m "Claude-Session: https://claude.ai/code/session_015hUcxwcRrbrPXMhku4kj2e"
git push -u origin ccr-577e0fc3-7kd7pp
```

- [ ] **Step 6: Rapport à l'utilisateur** (en français) : ce qui change (aperçu clair/sombre), ce qui reste hors périmètre (étapes 2 à 5), rappel que rien n'est déployé, signaler la photo `epices` marquée `review`.

---

## Self-Review (faite à l'écriture)

**Couverture de la spec (étape 1, §12 + §14 + §15 + §16) :** design system et tokens (Task 5) ; navigation propre, thème sombre, accessibilité, mouvement réduit (Task 7) ; icônes Lucide sans lettre ni emoji, logo et favicon sans lettre (Task 6) ; polices auto-hébergées (Task 5) ; photos Unsplash auto-hébergées + crédits + ≤ 600 Ko (Task 8) ; PWA (Task 9) ; `worker/` avec auth à deux rôles et D1 partagé (Tasks 2-4) ; correction du bug de bundle (Task 1) ; suivi partagé avec repli local (Task 10) ; docs/vérification (Task 11). Volontairement hors plan : assistant global « Chef Copilote » et chat (étape 3), mode Jaouad + barre d'onglets basse (étape 2), analytics (étape 4), déploiement/secrets/D1 réel (étape 5, sur « go »).

**Cohérence des noms :** `collect_files` (Tasks 1, 4) ; `signSession/verifySession/roleForCode` (Tasks 2, 4) ; `createState/isSuiviKey/validateSuivi` (Tasks 3, 4) ; cookie `saga_session` ; routes `/api/me`, `/api/state/suivi[/:id]` identiques dans Tasks 4 et 10 ; `icon()/iconEl()` (Task 6) utilisés par Tasks 7 et 8 ; tokens (`--surf`, `--acc`, `--on-photo`…) identiques dans Tasks 5, 7, 8.

**Points à surveiller à l'exécution :** noms exacts des icônes Lucide dans la version installée (Task 6 Step 2) ; fonction de rendu de `banque.js` à rappeler sur `suivi:sync` (Task 10 Step 4) ; `app.css` réel peut contenir des couleurs absentes de `MAP` (le script s'arrête et le dit) ; la page de connexion du Worker contient quelques hex en ligne : c'est du HTML autonome, hors des fichiers contrôlés par `test_no_hex_outside_tokens`.
