import test from 'node:test';
import assert from 'node:assert/strict';
import { lintText } from '../src/lint.js';

const R = { mots_max: 48, termes_sante: ['guérit', 'détox'], unites_interdites: ['°f', 'oz'], marques_a_eviter: ['Danone'], absolus: ['toujours'] };
const bad = (t, k) => lintText(t, R, k).problems.filter(p => p.level === 'bad').map(p => p.code);

test('texte propre', () => assert.deepEqual(lintText('Lis l’étiquette, partage à ta famille.', R), { ok: true, problems: [] }));
test('promesse de santé, unité, marque', () => {
  assert.deepEqual(bad('Ce miel guérit tout'), ['sante']);
  assert.deepEqual(bad('Cuire à 350 °F'), ['unite']);
  assert.deepEqual(bad('Meilleur que Danone'), ['marque']);
});
test('limites de mot : pas de faux positif dans un autre mot', () => assert.deepEqual(bad('une once de safran, 5 oz'), ['unite']));
test('absolu = avertissement seulement', () => {
  const r = lintText('Toujours vérifier', R);
  assert.equal(r.ok, true);
  assert.equal(r.problems[0].level, 'warn');
});
test('reel : mots max et accroche question', () => {
  const long = Array(60).fill('mot').join(' ');
  assert.deepEqual(bad(long, 'reel'), ['mots']);
  assert.deepEqual(bad('C’est quoi ce sachet ?\nPartage.', 'reel'), ['accroche_question']);
});
