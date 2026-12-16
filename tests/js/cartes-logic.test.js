import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const CARD = createRequire(import.meta.url)('../../docs/bank/site/cartes-logic.js');
const mk = (sources, verdict = 'pass') => ({ rank: 3, script: { hook_title: { fr: 'VIERGE ≠ EXTRA VIERGE' }, fr_reference: ['Vierge et extra vierge : pas pareil.', 'La différence : qualité et acidité.'], factcheck: { verdict, sources } } });

test('source : https seulement, liens de redirection exclus', () => {
  const e = mk(['https://vertexaisearch.cloud.google.com/x', 'http://non-securise.org', 'https://www.internationaloliveoil.org/a']);
  assert.deepEqual(CARD.sourceOf(e), { url: 'https://www.internationaloliveoil.org/a', host: 'internationaloliveoil.org' });
  assert.equal(CARD.canShare(e), true);
});
test('partage refusé : sans source utilisable ou verdict block', () => {
  assert.equal(CARD.canShare(mk([])), false);
  assert.equal(CARD.canShare(mk(['https://vertexaisearch.cloud.google.com/x'])), false);
  assert.equal(CARD.canShare(mk(['https://eur-lex.europa.eu/a'], 'block')), false);
});
test('texte par défaut : accroche + une ligne de référence', () => {
  assert.equal(CARD.factOf(mk(['https://a.org'])), 'VIERGE ≠ EXTRA VIERGE\nLa différence : qualité et acidité.');
});
test('découpage en lignes', () => {
  const m = t => t.length * 10;
  assert.deepEqual(CARD.wrapLines(m, 'un deux trois quatre', 100), ['un deux', 'trois', 'quatre']);
  assert.deepEqual(CARD.wrapLines(m, 'a\nb', 100), ['a', 'b']);
});
