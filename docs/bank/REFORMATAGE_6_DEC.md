# Reformatage des 50 scripts (6 déc. 2026) : points à relire

Les 50 scripts ont été réécrits au **format sans avatar** : 6 à 8 plans, 18 à 24 s, **36 à 48 mots** (moyenne 44), un mot-clé géant à l'écran par plan, aucun avatar.
**Aucune affirmation nouvelle** n'a été ajoutée : chaque script ne garde ou ne retire que des affirmations déjà vérifiées. Le script darija est la version à dire ; le **repère FR** est la version française.
Les 15 idées « Mes réflexes courses » sont maintenant dans la série **Le Réflexe du Chef**. Les validations restent à faire par Jaouad (surtout *Vrai ou Faux*).

## À relire en priorité (signalé pendant la réécriture)

| N° | Point |
|---|---|
| 01, 11, 14, 49 | Série *Vrai ou Faux* (risque élevé) : validation humaine obligatoire. 01 : aucune température citée. 49 : la durée « 1 à 2 jours max » au frigo reste `partiel` (sources divergentes). |
| 03 | Huile d'olive : le seuil d'acidité (0,8 %) peut être révisé par le COI : confirmer la norme actuelle avant approbation. |
| 05 | Beurre/sellou : l'ancienne promesse « 3 mots sur l'emballage » est retirée (elle n'était pas tenue dans le script). |
| 09 | Safran : le « test de 10 secondes » est retiré (le safran réel colore l'eau en plusieurs minutes) ; le script dit « indice, pas analyse » et cite l'AOP Taliouine. |
| 12 | « 2x plus vite » remplacé par « cuisson express » (seul un temps de cuisson plus court est étayé). |
| 18 | La scène « odeur / couleur » est retirée ; l'affirmation correspondante a été corrigée. |
| 20 | Aïd : l'affirmation sur le chien reste `partiel` (source d'un ministère algérien, à confirmer avec l'ONSSA). |
| 22, 25 | Vocabulaire darija à faire relire par un locuteur : « الحوامض » (agrumes), « الحشرات » (insectes, à la place de « البخوش »). |
| 24, 27 | « البرتقال » = orange (l'ancien n° 27 écrivait « الليمون », qui veut dire citron). |
| 28, 29 | 28 : « pas besoin de frigo » reste `partiel`, à confirmer par Jaouad (pâtissier). 29 : « beurre de cacao fond mieux en bouche » reste `partiel`. |
| 30 | La règle marocaine d'étiquetage du poids égoutté reste à confirmer ; le script ne cite aucune règle. |
| 31, 33, 35, 37, 40 | Affirmations `partiel` gardées avec un wording prudent (« غالبا »). 35 : cuisson à 75 °C à cœur (l'affirmation vérifiée dit 70 °C pendant 2 min ou 75 °C). 37 : la dénomination légale marocaine du fromage rouge reste à confirmer. 40 : sources de l'UE, la réglementation marocaine n'est pas vérifiée. |
| 34 | Charbon : `needs_expert_review` reste vrai ; monoxyde de carbone étayé (CPSC, CDC). |
| 43, 44 | Deux affirmations de cuisson restent `partiel` (pas de source directe). |
| 50 | Thon en boîte : le script ne dit pas « boîte bombée ou rouillée = ne pas manger » (absent de l'ancien script, pas ajouté). |

## Rappels
- Toutes les températures sont en °C, les unités métriques.
- La voix et la musique seront celles de Jaouad ; la vidéo brouillon n'a qu'un son provisoire.
- Produire un brouillon : `saga load-bank docs/bank/banque.json --lang fr --rank 3` puis `SAGA_PROFILE=draft saga make <projet>` (Kling pour les plans).
