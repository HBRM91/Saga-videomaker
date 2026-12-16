# Mode Jaouad (Étape 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un parcours mobile en français pour Jaouad : voir la vidéo à tourner maintenant, filmer, lire le script au téléprompteur, enregistrer sa voix, valider ou demander une correction.

**Architecture:** Logique pure testable (`jaouad-logic.js`, tests `node:test`) + interface (`jaouad.js`, section `#aujourdhui`) branchées sur `SUIVI` (localStorage, synchronisé via le Worker si présent). Barre d'onglets basse sur mobile. Rôle `jaouad` (via `/api/me`) = navigation réduite et page d'accueil « Aujourd'hui ». Aucune API de texte, aucun envoi du fichier audio (téléchargement seulement, upload R2 hors v1).

**Tech Stack:** JS sans framework (comme le reste du site), MediaRecorder / getUserMedia, Playwright Python (e2e avec micro factice), `node --test`.

**Spec:** `docs/superpowers/specs/2026-12-16-copilot-engine-design.md` §5 (Mode Jaouad), §14, §15.

## Global Constraints

- Tout texte de ce mode est en **français uniquement** (le texte du script lu au téléprompteur est celui du script : darija en écriture arabe, avec le repère FR affichable); unités métriques; aucun emoji ni icône-lettre (icônes Lucide du sprite); couleurs uniquement via `tokens.css`.
- Le mode ne publie rien et ne marque jamais un script `valide` automatiquement : seul le bouton « Je valide » de Jaouad écrit `valide` dans le suivi. Un script dont le fact-check est `block` n'est jamais proposé (CLAUDE.md).
- Le téléprompteur affiche le script tel que dans `banque.json` (brouillon à reformuler par Jaouad : le bandeau le rappelle).
- L'enregistrement reste sur l'appareil (téléchargement du fichier), pas d'envoi réseau.
- Cibles de qualité: aucun débordement horizontal à 390 px, zones tactiles >= 44 px, contrastes AA, clair et sombre.
- Site mis à jour en premier; rendu vérifié par Playwright; commit avec le pied `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` + `Claude-Session: https://claude.ai/code/session_015hUcxwcRrbrPXMhku4kj2e`; branche `ccr-577e0fc3-7kd7pp`.

## File Structure

| Fichier | Rôle |
|---|---|
| `docs/bank/site/jaouad-logic.js` | Fonctions pures : `stateOf`, `isReadable`, `queue`, `nextToShoot`, `filmChecklist`, `promptLines` (+ `module.exports` pour Node) |
| `tests/js/jaouad-logic.test.js`, `tests/test_site_logic_js.py` | Tests unitaires Node lancés par pytest |
| `docs/bank/site/jaouad.js` | `MOUNT.aujourdhui` : 5 écrans (accueil, je filme, je lis, je m'enregistre, je valide) |
| `docs/bank/site/jaouad.css` | Styles (tokens uniquement) |
| `docs/bank/site/index.html`, `app.js`, `shell.css`, `sw.js` | Section, onglets bas mobile, rôle, route par défaut, cache |
| `tests/test_site_e2e.py` | Parcours e2e complet (micro factice) |

### Task 1: Logique pure (`jaouad-logic.js`)
**Interfaces — Produces:** `JL.stateOf(entry, suiviMap)`; `JL.isReadable(entry)` (script présent et verdict != `block`); `JL.queue(entries, suiviMap, n)` = entrées lisibles dont l'état est `a_tourner`, `idee` ou `monte`, triées : `a_tourner` d'abord, puis `vague` croissante, puis `score` décroissant, puis `rank`; `JL.nextToShoot(entries, suiviMap)` = `queue(...,1)[0] || null`; `JL.filmChecklist(entry)` = `[preuve_reelle, ...3 conseils fixes]`; `JL.promptLines(entry)` = `[{role, text, fr, onScreen}]` (texte sans balises `[xxx]`, `fr` = repère aligné ou chaîne vide).
- [ ] Écrire `tests/js/jaouad-logic.test.js` (état par défaut `monte` si `idea.statut`, `a_tourner` prioritaire, tri par vague, exclusion `block` et sans script, checklist contient `preuve_reelle` en premier, lignes sans balises, alignement FR), le voir échouer.
- [ ] Implémenter `jaouad-logic.js`, tests verts; `tests/test_site_logic_js.py` lance `node --test tests/js/*.test.js`.

### Task 2: Interface `jaouad.js`
- [ ] Section `#aujourdhui` (icône `sun`, première de la navigation).
- [ ] Écrans : **Accueil** (vidéo du jour, accroche, pourquoi ça marche, bouton « Je commence », liste « Ensuite » 3 idées), **Je filme** (cases à cocher persistées, bouton « C'est filmé » → `SUIVI.set(key,{s:'filme',date})`), **Je lis** (téléprompteur : texte arabe RTL grand, repère FR optionnel, vitesse, taille, lecture/pause), **Je m'enregistre** (getUserMedia audio, minuteur, réécoute, téléchargement `voix_<rang>.webm|mp4`, message clair si micro refusé/absent), **Je valide** (« Je valide » → `valide`; « À corriger » avec note obligatoire → état `monte` + note préfixée « À corriger : »).
- [ ] Stepper en haut (1 Tourner, 2 Lire, 3 M'enregistrer, 4 Valider) navigable; états vides (« Rien à tourner pour l'instant ») ; pas de texte en anglais.

### Task 3: Coque mobile et rôle
- [ ] Barre d'onglets basse (mobile < 820 px) : Aujourd'hui, Banque, Sources, Menu (ouvre le tiroir); marge de sécurité iOS.
- [ ] `app.js` : `window.ROLE` via `API.me()`; rôle `jaouad` ⇒ classe `mode-jaouad` (navigation réduite : Aujourd'hui, Banque, Sources, Reels vie réelle); route par défaut = `#aujourdhui` si rôle `jaouad` ou écran étroit, sinon `#banque`.
- [ ] `sw.js` : ajouter `jaouad-logic.js`, `jaouad.js`, `jaouad.css` au cache; version `studio-v2`.

### Task 4: Tests, vérification, docs, push
- [ ] e2e : parcours complet (accueil → filme → lis → enregistre (micro factice) → valide), état sauvegardé dans `studio.suivi`, route par défaut mobile, rôle `jaouad` (route simulée `/api/me`), pas de débordement horizontal, pas d'erreur JS.
- [ ] `tests/test_site_design.py` couvre déjà emojis/hex/icônes pour les nouveaux fichiers (étendre les listes).
- [ ] Captures Playwright 390 px clair/sombre, `pytest -q` complet, docs (`docs/STUDIO.md`), commit, push.
