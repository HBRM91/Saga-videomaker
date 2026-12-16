import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const req = createRequire(import.meta.url);
globalThis.AL = req('../../docs/bank/site/analytics-logic.js');
const CL = req('../../docs/bank/site/commentaires-logic.js');

test('découpage : lignes, blocs séparés par une ligne vide, doublons et trop courts retirés', () => {
  assert.deepEqual(CL.parseComments('Super vidéo\nSuper vidéo\nok\nPourquoi le miel cristallise ?'), ['Super vidéo', 'Pourquoi le miel cristallise ?']);
  assert.deepEqual(CL.parseComments('Une longue\nremarque\n\nUne autre'), ['Une longue remarque', 'Une autre']);
  assert.equal(CL.parseComments('x'.repeat(900))[0].length, 500);
});

test('découpage : colonne « comment » d’un CSV', () => {
  assert.deepEqual(CL.parseComments('user,comment,likes\na,"Merci chef, top",3\nb,Comment conserver le safran ?,1'), ['Merci chef, top', 'Comment conserver le safran ?']);
});

test('classement : question, merci, critique, spam, autre (français, darija, arabe)', () => {
  assert.equal(CL.classify('Comment conserver le safran ?'), 'question');
  assert.equal(CL.classify('wach kayn l3asl l7orr f souk'), 'question');
  assert.equal(CL.classify('Belle présentation du safran'), 'autre');
  assert.equal(CL.classify('kifach nhres l9ahwa'), 'question');
  assert.equal(CL.classify('كيفاش نعرف الزعفران الحر'), 'question');
  assert.equal(CL.classify('Merci Chef, super utile'), 'merci');
  assert.equal(CL.classify('شكرا بارك الله فيك'), 'merci');
  assert.equal(CL.classify('C’est faux, vous mentez'), 'critique');
  assert.equal(CL.classify('Abonne-toi https://x.co gagne 100'), 'spam');
  assert.equal(CL.classify('Une critique et une question ? https://spam.co'), 'spam');
});

test('questions qui reviennent regroupées', () => {
  const a = CL.analyse(['Comment conserver le safran longtemps ?', 'Merci !', 'Comment bien conserver le safran ?', 'Combien coûte le vrai safran ?', 'Quelle huile pour friture ?']);
  assert.equal(a.counts.question, 4); assert.equal(a.counts.merci, 1);
  assert.equal(a.clusters.length, 1); assert.equal(a.clusters[0].count, 2);
});
