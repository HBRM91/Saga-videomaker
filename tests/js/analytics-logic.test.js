import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import fs from 'node:fs';
const AL = createRequire(import.meta.url)('../../docs/bank/site/analytics-logic.js');
const BANQUE = JSON.parse(fs.readFileSync(new URL('../../docs/bank/site/banque.json', import.meta.url), 'utf8'));

test('CSV : guillemets, séparateur point-virgule, BOM', () => {
  const p = AL.parseCSV('﻿a;b;c\n"x;y";2;"il dit ""oui"""\n\n4;5;6\n');
  assert.deepEqual(p.headers, ['a', 'b', 'c']);
  assert.deepEqual(p.rows, [['x;y', '2', 'il dit "oui"'], ['4', '5', '6']]);
});

test('nombres : milliers, virgule décimale, K/M, pourcentage ; durées', () => {
  assert.equal(AL.num('1,234'), 1234); assert.equal(AL.num('1 234'), 1234); assert.equal(AL.num('12,5'), 12.5);
  assert.equal(AL.num('1.2K'), 1200); assert.equal(AL.num('3 %'), 3); assert.equal(AL.num('-'), null);
  assert.equal(AL.seconds('0:15'), 15); assert.equal(AL.seconds('1:05'), 65); assert.equal(AL.seconds('15,5s'), 15.5); assert.equal(AL.seconds('22'), 22);
});

test('exemple TikTok : plateforme, colonnes, 9 publications', () => {
  const r = AL.toPosts(AL.parseCSV(AL.SAMPLE_CSV));
  assert.equal(r.platform, 'TikTok'); assert.equal(r.posts.length, 9);
  assert.equal(r.map.shares != null && r.map.saves != null && r.map.views != null, true);
  assert.equal(r.posts[0].shares, 220);
});

test('colonnes françaises (Instagram)', () => {
  const r = AL.toPosts(AL.parseCSV('Description;Vues;Portée;J’aime;Commentaires;Partages;Enregistrements\nBonjour #3;1000;800;50;5;40;20\n'));
  assert.equal(r.platform, 'Instagram'); assert.equal(r.posts[0].saves, 20); assert.equal(r.posts[0].shares, 40);
});

test('appariement : étiquette #id, titre proche, ambigu = rien', () => {
  assert.deepEqual(AL.matchIdea({ title: 'Mon test #12' }, BANQUE), { rank: 12, how: 'étiquette' });
  assert.equal(AL.matchIdea({ title: 'recette de tajine' }, BANQUE), null);
  const e = BANQUE[0]; const m = AL.matchIdea({ title: e.idea.working_title }, BANQUE);
  assert.equal(m && m.rank, e.rank);
});

test('moins de 8 publications : pas assez de données', () => {
  const s = AL.summarize(AL.toPosts(AL.parseCSV(AL.SAMPLE_CSV)).posts.slice(0, 5), BANQUE);
  assert.equal(s.enough, false); assert.deepEqual(s.top, []);
  assert.match(AL.tableToText(s), /Pas assez de données/);
});

test('calculs : taux pondérés, haut/bas 20 %, groupes par série', () => {
  const s = AL.summarize(AL.toPosts(AL.parseCSV(AL.SAMPLE_CSV)).posts, BANQUE);
  assert.equal(s.enough, true); assert.equal(s.total, 9); assert.equal(s.matched, 9);
  const views = 5200 + 1800 + 7400 + 900 + 3100 + 2500 + 6100 + 1300 + 4300;
  const shares = 220 + 20 + 410 + 6 + 90 + 50 + 300 + 11 + 140;
  assert.ok(Math.abs(s.overall.share - shares / views) < 1e-12);
  assert.equal(s.top.length, 2); assert.equal(s.bottom.length, 2);
  assert.equal(s.top[0].title.includes('#3'), true);
  assert.equal(s.bottom[0].title.includes('#4'), true);
  assert.ok(s.bySeries.length >= 1);
  assert.ok(s.bySeries.every(g => g.enough === (g.n >= 8)));
  assert.match(AL.tableToText(s), /Par série/);
});
