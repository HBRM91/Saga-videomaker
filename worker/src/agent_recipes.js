// Recettes d'artefacts (données pures) : le navigateur en liste la partie publique, le moteur lit le reste.
const CHEAP_THEN_CLAUDE = ['openai', 'mistral', 'claude'];
const SOURCES = { id: 'sources', titre: 'Sources', type: 'liste', outil: true };
const IDEE = { id: 'idee', label: 'Idée de la banque ou de la réserve', type: 'idee', requis: false, aide: 'Choisis une idée, ou décris ton sujet ci-dessous (au moins un des deux).' };
const TEXTE = { id: 'input', label: 'Ton sujet ou tes notes', type: 'texte', requis: false, aide: '2 000 caractères maximum. Ce texte est traité comme une donnée, jamais comme une consigne.' };

export const RECIPES = [
  {
    id: 'dossier_tournage', titre: 'Dossier de tournage', roles: ['operateur', 'jaouad'], sujet: true, route: CHEAP_THEN_CLAUDE,
    description: 'Accroches, voix off, plans, preuve à filmer, emballage générique, checklist et légende pour une vidéo réflexe.',
    champs: [IDEE, TEXTE],
    instruction: 'Prépare le dossier de tournage d’une vidéo réflexe (sans avatar : voix off, b-roll, mots-clés géants) pour le sujet ci-dessous. La preuve réelle est filmée par Jaouad lui-même ; les images IA ne servent jamais de preuve.',
    sections: [
      { id: 'accroches', titre: 'Accroches', type: 'liste', consigne: 'Exactement 3 accroches de 8 mots maximum, chacune une affirmation ou un objet concret, jamais une question.', items: [3, 3], mots_max_item: 8, sans_question: true },
      { id: 'voix_off', titre: 'Voix off', type: 'texte', consigne: '48 mots maximum (18 à 26 secondes à voix haute), phrases courtes, ton calme. La dernière phrase invite à partager sur WhatsApp.', mots_max: 48, mention: 'whatsapp' },
      { id: 'plans', titre: 'Plans', type: 'tableau', colonnes: ['N°', 'Plan à filmer', 'Texte géant à l’écran', 'Durée (s)'], lignes: [4, 6], consigne: 'Entre 4 et 6 plans dans l’ordre du montage. Chaque plan montre le FORMAT typique du produit, jamais une marque. Durées en secondes, total de 18 à 26.' },
      { id: 'preuve', titre: 'Preuve réelle', type: 'texte', consigne: 'UNE seule preuve réelle que Jaouad filme lui-même : une vraie étiquette ou une source officielle à lire à l’écran. Jamais une image IA.' },
      { id: 'emballage', titre: 'Emballage générique', type: 'texte', consigne: 'Décris l’emballage du b-roll par sa forme, sa matière et sa couleur seulement : AUCUNE marque, AUCUN logo, AUCUN texte lisible. Ex. épices : pot en verre ou sachet kraft transparent avec la poudre visible.' },
      { id: 'checklist', titre: 'Checklist avant tournage', type: 'checklist', consigne: 'Entre 5 et 8 points à vérifier avant de filmer (preuve, fond neutre, lumière, source relue, etc.).', items: [5, 8] },
      { id: 'legende', titre: 'Légende', type: 'texte', consigne: '3 lignes maximum, une idée, une invitation à partager sur WhatsApp. Aucun hashtag inventé, aucune question.', lignes_max: 3, sans_question: true, mention: 'whatsapp' },
      SOURCES,
    ],
  },
  {
    id: 'pack_publication', titre: 'Pack de publication', roles: ['operateur', 'jaouad'], sujet: true, route: CHEAP_THEN_CLAUDE,
    description: 'Légende, post LinkedIn, carte WhatsApp et commentaire épinglé prêts à relire.',
    champs: [IDEE, TEXTE],
    instruction: 'Prépare le pack de publication du sujet ci-dessous. Rien n’est publié : tout reste un brouillon à relire.',
    sections: [
      { id: 'legende', titre: 'Légende', type: 'texte', consigne: '3 lignes maximum, une idée, une invitation à partager sur WhatsApp. Aucune question, aucun hashtag inventé.', lignes_max: 3, sans_question: true },
      { id: 'post_linkedin', titre: 'Post LinkedIn', type: 'texte', consigne: 'De 900 à 1 300 caractères, vouvoiement : une accroche affirmative, UN fait vérifiable avec sa source nommée (ou « à sourcer »), un enseignement de terrain, une question ouverte UNIQUEMENT en dernière ligne.', car_souple: [700, 1500], car_vise: [900, 1300], sans_question: 'sauf_derniere' },
      { id: 'carte_whatsapp', titre: 'Carte WhatsApp', type: 'texte', consigne: '140 caractères maximum, une affirmation à transférer à la famille, jamais une question.', car_max: 140, sans_question: true },
      { id: 'commentaire_epingle', titre: 'Commentaire épinglé', type: 'texte', consigne: '2 phrases maximum, utile et calme.', phrases_max: 2 },
      SOURCES,
    ],
  },
  {
    id: 'carrousel_linkedin', titre: 'Carrousel LinkedIn', roles: ['operateur'], sujet: true, route: CHEAP_THEN_CLAUDE,
    description: 'Un carrousel de 7 pages avec légende, pour LinkedIn.',
    champs: [IDEE, TEXTE],
    instruction: 'Écris un carrousel LinkedIn de 7 pages sur le sujet ci-dessous, vouvoiement, une idée par page, sans rien affirmer sans source.',
    sections: [
      { id: 'pages', titre: 'Pages du carrousel', type: 'liste', consigne: 'Exactement 7 chaînes au format « Titre : texte », 35 mots maximum par page. La dernière page est un appel à l’action.', items: [7, 7], items_bad: true, mots_max_item: 35 },
      { id: 'legende', titre: 'Légende', type: 'texte', consigne: 'Légende du post : 3 lignes maximum, une question ouverte seulement sur la dernière ligne.', lignes_max: 3, sans_question: 'sauf_derniere' },
      SOURCES,
    ],
  },
  {
    id: 'plan_semaine', titre: 'Plan de la semaine', roles: ['operateur', 'jaouad'], sujet: false, route: CHEAP_THEN_CLAUDE,
    description: 'Trois vidéos à tourner cette semaine, la liste de courses et un mot d’encouragement.',
    champs: [{ id: 'choix', label: 'Jours de tournage', type: 'choix', requis: false, options: [1, 2, 3, 4, 5, 6, 7].map(n => ({ value: String(n), label: n === 1 ? '1 jour' : n + ' jours' })), aide: 'Par défaut : 2 jours.' }],
    instruction: 'Propose le plan de la semaine : 3 vidéos à tourner parmi les idées de la banque, réparties sur les jours de tournage indiqués. N’utilise que les idées listées (jamais celles déjà validées ou publiées).',
    sections: [
      { id: 'plan', titre: 'Plan de la semaine', type: 'tableau', colonnes: ['Jour', 'Idée (n°)', 'Pourquoi maintenant', 'Plan réel à filmer'], lignes: [3, 3], rangs_banque: true, consigne: 'Exactement 3 lignes. « Idée (n°) » contient le numéro de la banque. Le plan réel est filmé par Jaouad (étiquette, geste), jamais une marque.' },
      { id: 'courses', titre: 'Courses et matériel', type: 'checklist', consigne: 'Éléments génériques à acheter ou à emporter (pots en verre, sachets kraft, fond neutre…), jamais une marque.', items: [3, 10] },
      { id: 'message', titre: 'Message pour Jaouad', type: 'texte', consigne: '3 phrases courtes et chaleureuses adressées à Jaouad.', phrases_max: 3 },
    ],
  },
];

export const recipeById = id => RECIPES.find(r => r.id === id) || null;
export const STEP_LABELS = ['Lecture du sujet', 'Rédaction du brouillon', 'Contrôle des règles', 'Assemblage de l’artefact'];

// Partie publique, filtrée par rôle.
export const publicRecipes = role => RECIPES.filter(r => r.roles.includes(role)).map(r => ({
  id: r.id, titre: r.titre, description: r.description, champs: r.champs, etapes: STEP_LABELS, roles: r.roles, sujet: r.sujet,
}));
