import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const JL = createRequire(import.meta.url)('../../docs/bank/site/jaouad-logic.js');

const mk = (rank, over = {}) => ({
  rank,
  idea: { vague: 1, score: 10, preuve_reelle: 'Filme ton pot.', statut: null, ...(over.idea || {}) },
  script: over.script === null ? null : { factcheck: { verdict: 'pass' }, fr_reference: ['Un.', 'Deux.'],
    scenes: [{ role: 'hook', text: '[hook] أول', on_screen: 'A' }, { role: 'step', text: 'ثاني', on_screen: '' }], ...(over.script || {}) },
});

test('état par défaut: idee, ou monte si le brouillon existe', () => {
  assert.equal(JL.stateOf(mk(1), {}), 'idee');
  assert.equal(JL.stateOf(mk(1, { idea: { statut: 'En production' } }), {}), 'monte');
  assert.equal(JL.stateOf(mk(1), { 1: { s: 'valide' } }), 'valide');
});

test('isReadable exclut sans script et fact-check block', () => {
  assert.equal(JL.isReadable(mk(1)), true);
  assert.equal(JL.isReadable(mk(2, { script: null })), false);
  assert.equal(JL.isReadable(mk(3, { script: { factcheck: { verdict: 'block' } } })), false);
});

test('queue: a_tourner d\'abord, puis vague, puis score; ignore filmé/validé/publié', () => {
  const e = [mk(1, { idea: { vague: 2, score: 30 } }), mk(2, { idea: { vague: 1, score: 5 } }), mk(3, { idea: { vague: 1, score: 9 } }),
    mk(4, { idea: { vague: 3 } }), mk(5), mk(6, { script: { factcheck: { verdict: 'block' } } })];
  const s = { 4: { s: 'a_tourner' }, 5: { s: 'filme' }, 6: { s: 'a_tourner' } };
  assert.deepEqual(JL.queue(e, s, 10).map(x => x.rank), [4, 3, 2, 1]);
  assert.equal(JL.nextToShoot(e, s).rank, 4);
  assert.equal(JL.nextToShoot([], {}), null);
  assert.equal(JL.queue(e, s, 2).length, 2);
});

test('filmChecklist commence par le plan réel', () => {
  const c = JL.filmChecklist(mk(1));
  assert.equal(c[0], 'Filme ton pot.');
  assert.equal(c.length, 4);
  assert.ok(c.every(x => typeof x === 'string' && x.length > 5));
});

test('promptLines: balises retirées, repère FR aligné', () => {
  const l = JL.promptLines(mk(1));
  assert.deepEqual(l, [{ role: 'hook', text: 'أول', fr: 'Un.', onScreen: 'A' }, { role: 'step', text: 'ثاني', fr: 'Deux.', onScreen: '' }]);
  const m = mk(2); m.script.fr_reference = ['Seul'];
  assert.equal(JL.promptLines(m)[0].fr, '');
});
