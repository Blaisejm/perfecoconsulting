/**
 * Contrôle éditorial PerfEco — les règles de forme, rendues exécutables.
 *
 * POURQUOI CE SCRIPT (23/09/2026)
 * -------------------------------
 * Le compte des règles du 23/09 a établi que 17 règles sur 43 sont parfaitement
 * testables et que rien ne les teste. Toutes les règles éditoriales vivaient dans
 * des fichiers Markdown, qu'aucune machine ne lit. Ce script est le premier à en
 * exécuter trois :
 *
 *   RÈGLE nº 7      — un slogan s'énonce, il ne se déduit pas.   → BLOQUANT
 *   RÈGLE §1        — coupures de ligne au niveau de la phrase.  → BLOQUANT
 *   RÈGLE §2        — épaisseur autant que taille.               → BLOQUANT
 *   RÈGLE §4        — le conseil doit dominer la slide.          → BLOQUANT
 *   CHARTE          — couleurs, logo, taille du logo.            → BLOQUANT
 *   RÈGLE §6a       — un visuel se lit sans traduction.          → avertissement
 *   EMOJIS          — densité de marqueurs sur un post.          → avertissement
 *   ANTI-DOUBLON    — même indicateur ET même angle (03/09).     → avertissement
 *   CANAUX          — le créneau part-il sur les bons réseaux ?  → bloquant à J-7
 *
 * POURQUOI 2 N'EST QU'UN AVERTISSEMENT
 * « pilotage » appartient au vocabulaire de marque (« Le Rythme de Pilotage »).
 * Un contrôle qui crie au loup à chaque slide finit ignoré — leçon du 21/09 :
 * « un contrôle qui n'a pas tourné n'est ni un succès ni 32 fausses erreurs ».
 * On signale, on ne bloque pas, et on dit toujours combien de fichiers ont été
 * réellement examinés.
 *
 * USAGE
 *   node scripts/controle-editorial.mjs <fichiers...>       HTML de carrousel, JSON de file
 *   node scripts/controle-editorial.mjs automation-agent/publications.json   tout le calendrier
 *   node scripts/controle-editorial.mjs --titre "..."       un slogan, avant génération
 *   node scripts/controle-editorial.mjs --sujet "..."       un sujet, avant de le caler
 *   node scripts/controle-editorial.mjs scripts/temoins/gabarit-casse.html   témoin : doit sortir 9 erreurs
 *
 * Sortie : code 1 si au moins une erreur bloquante, 0 sinon.
 */
import { readFileSync, statSync, readdirSync } from 'node:fs';
import { basename, extname, join, dirname } from 'node:path';

const ROUGE = '\x1b[31m', JAUNE = '\x1b[33m', VERT = '\x1b[32m', GRIS = '\x1b[90m', RAZ = '\x1b[0m';
const erreurs = [];
const avertissements = [];
let examines = 0;

const err = (fichier, regle, message, extrait) =>
  erreurs.push({ fichier, regle, message, extrait });
const avert = (fichier, regle, message, extrait) =>
  avertissements.push({ fichier, regle, message, extrait });

/* ─────────── RÈGLE nº 7 — un slogan s'énonce ─────────── */
// Marqueurs fermés. Chacun impose au lecteur une soustraction au lieu d'une affirmation.
const MARQUEURS_7 = [
  { re: /\bce\s+n['’]est\s+pas\b/i,        nom: "« ce n'est pas »" },
  { re: /\bn['’](est|sont)\s+pas\s+(un|une|le|la|les|des)\b/i, nom: '« n\'est pas un/une… »' },
  { re: /\bplut[oô]t\s+qu/i,               nom: '« plutôt que »' },
  { re: /\bmoins\b[^.!?]{2,40}\bque\b/i,   nom: '« moins … que »' },
  { re: /\bau\s+lieu\s+d/i,                nom: '« au lieu de »' },
  { re: /\bnon\s+pas\b/i,                  nom: '« non pas »' },
];
// Antithèse en deux temps : « Seul, on X. Ensemble, on Y. »
const ANTITHESE = /\b(seul|d['’]un\s+c[oô]t[ée]|avant)\b[^.!?]{5,70}[.!?]\s*\b(ensemble|de\s+l['’]autre|apr[eè]s|mais)\b/i;

// Antithèse par antonymes — « Les silos SÉPARENT… Les projets les RÉUNISSENT. »
// Uniquement À CHEVAL SUR UNE FRONTIÈRE DE PHRASE : c'est ce qui distingue une
// opposition en deux temps (à bannir) d'une affirmation double dans une seule
// proposition — « Moins de friction, plus d'énergie » affirme, elle n'oppose pas.
const ANTONYMES = [
  ['sépare', 'réunit'], ['séparent', 'réunissent'], ['divise', 'rassemble'],
  ['divisent', 'rassemblent'], ['éloigne', 'rapproche'], ['éloignent', 'rapprochent'],
  ['ralentit', 'accélère'], ['ralentissent', 'accélèrent'],
  ['complique', 'simplifie'], ['compliquent', 'simplifient'],
  ['coûte', 'rapporte'], ['ferme', 'ouvre'], ['ferment', 'ouvrent'],
  ['perd', 'gagne'], ['perdent', 'gagnent'], ['freine', 'libère'], ['freinent', 'libèrent'],
];

function antitheseParAntonymes(t) {
  const phrases = t.split(/[.!?]+/).map(p => p.trim().toLowerCase()).filter(Boolean);
  if (phrases.length < 2) return null;
  for (const [a, b] of ANTONYMES) {
    for (let i = 0; i < phrases.length - 1; i++) {
      const suite = phrases.slice(i + 1).join(' ');
      const ra = new RegExp(`\\b${a}\\b`), rb = new RegExp(`\\b${b}\\b`);
      if ((ra.test(phrases[i]) && rb.test(suite)) || (rb.test(phrases[i]) && ra.test(suite))) {
        return `${a} / ${b}`;
      }
    }
  }
  return null;
}

function regle7(texte, fichier) {
  const t = texte.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  if (!t) return;
  for (const m of MARQUEURS_7) {
    if (m.re.test(t)) {
      err(fichier, 'nº 7', `Négation dans un titre — ${m.nom}. Un slogan affirme, il ne demande pas une soustraction.`, t.slice(0, 90));
      return;
    }
  }
  if (ANTITHESE.test(t)) {
    err(fichier, 'nº 7', "Antithèse en deux temps — trois opérations mentales pour une image lue en deux secondes.", t.slice(0, 90));
    return;
  }
  const paire = antitheseParAntonymes(t);
  if (paire) {
    err(fichier, 'nº 7', `Antithèse par opposition (${paire}) à cheval sur deux phrases — le sens naît de l'écart, au lieu d'être énoncé.`, t.slice(0, 90));
  }
}

/* ─────────── RÈGLE §6a — un visuel se lit sans traduction ─────────── */
// Mots qui n'existent que dans le conseil en organisation.
const JARGON = ['capacité', 'capacités', 'arbitrage', 'arbitrages', 'alignement',
                'alignements', 'levier', 'leviers', 'portage', 'transversalité',
                'référentiel', 'opérationnalisation'];

function regle6a(texte, fichier) {
  const t = texte.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim().toLowerCase();
  if (!t) return;
  const trouves = JARGON.filter(j => new RegExp(`\\b${j}\\b`, 'i').test(t));
  if (trouves.length) {
    avert(fichier, '§6a', `Jargon de pilotage sur un visuel : ${trouves.join(', ')}. Nommer une chose concrète — des dossiers, des heures, des bras.`, t.slice(0, 90));
  }
}

/* ─────────── CHARTE — couleurs, logo ─────────── */
const PALETTES = [
  { nom: 'principale', couleurs: ['#001d9f', '#fbaa16'] },
  { nom: 'V2',         couleurs: ['#163d78', '#fbaa16'] },
];

function charte(html, fichier) {
  const bas = html.toLowerCase();
  const ok = PALETTES.some(p => p.couleurs.every(c => bas.includes(c)));
  if (!ok) {
    err(fichier, 'charte', `Aucune palette complète trouvée. Attendu #001D9F + #FBAA16, ou #163D78 + #FBAA16 pour le gabarit V2.`, null);
  }
  const logos = [...html.matchAll(/<img[^>]*logo-perfeco[^>]*>/gi)];
  if (!logos.length) {
    err(fichier, 'charte', "Logo absent. Il est obligatoire sur tous les visuels et ne se remplace jamais par du texte.", null);
  } else {
    for (const l of logos) {
      if (/src\s*=\s*["']file:\/\//i.test(l[0])) {
        err(fichier, 'charte', "Logo chargé en file:/// — toujours l'URL absolue https://www.perfeco.nc/logo-perfeco.svg.", l[0].slice(0, 80));
      } else if (!/src\s*=\s*["']https:\/\//i.test(l[0])) {
        err(fichier, 'charte', "Logo chargé par un chemin relatif — toujours l'URL absolue https.", l[0].slice(0, 80));
      }
    }
    // Tailles : 130 px sur fond clair, 150 px sur fond sombre. Non négociable.
    const hauteurs = [...html.matchAll(/logo-zone\s+img\s*\{[^}]*height:\s*(\d+)px/gi)].map(m => +m[1]);
    const hors = hauteurs.filter(h => h < 130);
    if (hors.length) {
      err(fichier, 'charte', `Logo à ${hors.join(', ')} px. Minimum 130 px sur fond clair, 150 px sur fond sombre — plusieurs retours de Jean-Michel sur ce point.`, null);
    }
  }
}

/* ─────────── RÈGLE §1 — coupures de ligne au niveau de la phrase ───────────
 *
 * Trois défauts seulement, tous objectifs. Volontairement PAS de contrôle
 * « un seul mot sur la dernière ligne » : « Le projet / d'abord. / L'argent /
 * ensuite. » est un rythme voulu, validé le 22/09. Un contrôle qui condamne une
 * mise en page approuvée se fait désactiver, et emporte les autres avec lui.
 */
const MOTS_OUTILS = new Set([
  'le','la','les','un','une','des','du','de','d','au','aux','à','en','et','ou',
  'qui','que','qu','dans','sur','pour','par','avec','sans','son','sa','ses',
  'leur','leurs','ce','cet','cette','ne','se','il','elle','on','nos','vos','notre','votre',
]);

const nettoyer = s => s.replace(/<[^>]+>/g, ' ').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ').trim();

function regle1(brut, fichier) {
  if (!/<br\s*\/?>/i.test(brut)) return;
  const segments = brut.split(/<br\s*\/?>/i).map(nettoyer).filter(Boolean);
  if (segments.length < 2) return;

  for (let i = 0; i < segments.length; i++) {
    const mots = segments[i].split(/\s+/);
    const dernier = mots[mots.length - 1].toLowerCase().replace(/[.,;:!?…'’]+$/g, '');

    // (a) un segment se termine par un mot outil — il a été coupé de son groupe
    if (i < segments.length - 1 && MOTS_OUTILS.has(dernier)) {
      err(fichier, '§1', `Coupure après « ${mots[mots.length - 1]} » : un mot de liaison reste seul en fin de ligne, séparé du groupe qu'il introduit.`, segments[i]);
    }
    // (b) un segment entier n'est qu'un mot outil
    if (mots.length === 1 && MOTS_OUTILS.has(dernier)) {
      err(fichier, '§1', `La ligne « ${segments[i]} » ne contient qu'un mot de liaison.`, null);
    }
    // (c) un nombre groupé coupé en deux — « 50 000 » sur deux lignes
    if (i < segments.length - 1 && /\d$/.test(segments[i]) && /^\d/.test(segments[i + 1])) {
      err(fichier, '§1', `Nombre coupé entre deux lignes : « ${segments[i].slice(-6)} » puis « ${segments[i + 1].slice(0, 6)} ».`, null);
    }
  }
}

/* ─────────── RÈGLES §2 et §4 — épaisseur, et le conseil doit dominer ───────────
 *
 * Deux lectures directes du CSS, sans jugement.
 *   §2 : un titre en dessous de 900, un encadré en dessous de 700, paraissent
 *        faibles même à la bonne taille.
 *   §4 : le conseil est la raison d'être de la slide. S'il est plus petit que
 *        le texte courant, il est illisible — défaut structurel du 17/08, où
 *        .callout p était à 21px contre 24px pour .item .text.
 */
function declarationsCss(html) {
  const css = [...html.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/gi)].map(m => m[1]).join('\n');
  const regles = new Map();
  for (const m of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const corps = m[2];
    const taille = corps.match(/font-size:\s*(\d+(?:\.\d+)?)px/i);
    const graisse = corps.match(/font-weight:\s*(\d{3})/i);
    if (!taille && !graisse) continue;
    for (const sel of m[1].split(',').map(s => s.trim()).filter(Boolean)) {
      const p = regles.get(sel) || {};
      if (taille) p.taille = parseFloat(taille[1]);
      if (graisse) p.graisse = parseInt(graisse[1], 10);
      regles.set(sel, p);
    }
  }
  return regles;
}

const trouver = (regles, motif) => {
  for (const [sel, p] of regles) if (motif.test(sel)) return { sel, ...p };
  return null;
};

function regles2et4(html, fichier) {
  const r = declarationsCss(html);
  if (!r.size) return;

  // §2 — graisses
  for (const [motif, mini, quoi] of [
    [/\.main-title\b/, 900, 'titre de couverture'],
    [/\.cta-title\b/, 900, 'titre de CTA'],
    [/\.callout p\b/, 700, 'texte de l\'encadré conseil'],
    [/\.diag-callout\b/, 700, 'encadré de diagnostic'],
    [/\.callout-label\b/, 800, 'intitulé de l\'encadré'],
  ]) {
    const t = trouver(r, motif);
    if (t && t.graisse !== undefined && t.graisse < mini) {
      err(fichier, '§2', `${quoi} en font-weight ${t.graisse} — minimum ${mini}. Si le texte ne tient pas, réduire la taille, jamais la graisse.`, t.sel);
    }
  }

  // §4 — le conseil doit dominer le texte courant
  const conseil = trouver(r, /\.callout p\b/);
  const courant = trouver(r, /\.item .text\b/) || trouver(r, /\.index-desc\b/);
  if (conseil?.taille && courant?.taille && conseil.taille <= courant.taille) {
    err(fichier, '§4', `L'encadré conseil (${conseil.taille}px) n'est pas plus grand que le texte courant (${courant.taille}px). Le conseil est la raison d'être de la slide : il doit dominer.`, `${conseil.sel} vs ${courant.sel}`);
  }

  // §9 (06/12/2026, revue qualité A-2026-12-06-03) — texte courant lisible sur téléphone.
  // Slide de 1200 px affichée sur ~360 px : 30 px deviennent 9 px, le minimum lisible.
  // Le carrousel du 01/12 était à 23-26 px (7 à 8 px sur téléphone). Si ça ne tient pas,
  // couper du texte ou alléger une carte, jamais réduire la police.
  for (const [motif, quoi] of [
    [/\.item \.text\b/, 'texte des cartes'],
    [/\.index-desc\b/, 'texte des cartes'],
    [/\.slide-content \.lead\b/, 'chapeau de slide'],
    [/\.slide-diag \.lead\b/, 'chapeau de la slide diagnostic'],
    [/\.q-text\b/, 'questions de diagnostic'],
  ]) {
    const t = trouver(r, motif);
    if (t?.taille && t.taille < 30) {
      err(fichier, '§9', `${quoi} à ${t.taille}px : moins de 9 px sur un téléphone. Minimum 30 px ; si le contenu ne tient plus, couper du texte, jamais réduire la police.`, t.sel);
    }
  }
}

/* ─────────── ANTI-DOUBLON — « même indicateur ET même angle » ───────────
 *
 * Règle du 03/09/2026 : un même indicateur peut revenir avec des chiffres neufs
 * si l'angle diffère. C'est la CONJONCTION qui bloque, pas le sujet voisin.
 *
 * Une machine sait mesurer la proximité d'indicateur. Elle ne sait pas juger de
 * l'angle — c'est une lecture, pas un calcul. Ce contrôle est donc un
 * AVERTISSEMENT par construction : il signale une proximité et donne la date de
 * l'autre publication ; la décision reste humaine. Le rendre bloquant
 * condamnerait des rapprochements légitimes et le ferait désactiver.
 *
 * Il aurait signalé la collision du 22/09 : mardi 13/10 « Le tableau de bord
 * vivant » et jeudi 15/10 « Un reporting qui aide à décider », à 48 heures.
 */
const VIDES = new Set([
  'avec','sans','pour','dans','plus','moins','tout','tous','toute','toutes','leur','leurs',
  'cette','cet','ces','celui','celle','ceux','autre','autres','meme','memes','entre','chaque',
  'quand','comme','mais','donc','alors','ainsi','encore','aussi','bien','faire','fait','etre',
  'avoir','peut','doit','sont','est','une','des','les','aux','par','sur','que','qui','quoi',
  'definir','post','court','long','carrousel','veille','economique','campagne','dediee','serie',
  'episode','banque','visuels','institutions','perfeco','nouvelle','caledonie','semaine','jeudi',
  'mardi','vendredi','annule','ferie','republication','facebook','linkedin','article',
  'niveau','angle','point','terme','chose','place','maniere','facon','moment','temp',
  'jour','annee','moi','fois','partie','ensemble','nombre','apres','avant','depuis',
]);

// FAMILLES D'INDICATEURS — c'est « le même indicateur » de la règle du 03/09.
// Le recouvrement littéral ne suffit pas : « Le tableau de bord vivant » et
// « Un reporting qui aide à décider » ne partagent AUCUN mot, et traitaient
// pourtant le même objet à 48 heures d'écart (collision relevée le 22/09).
const FAMILLES = {
  reporting:     ['tableau','bord','reporting','indicateur','kpi','donnee','mesure','chiffre','suivi'],
  decision:      ['decision','decider','arbitrage','trancher','arbitrer','comite','choix'],
  priorites:     ['priorite','cap','objectif','cascade','strategie','ambition'],
  coordination:  ['silo','transversal','service','equipe','coordination','collaborer','collaboration','ensemble'],
  argent:        ['cout','marge','tresorerie','depense','budget','financement','argent','investissement'],
  risques:       ['risque','anticiper','incident','panne','securite'],
  simplification:['processu','simplifier','simple','complexite','friction','lourdeur'],
  outils:        ['outil','numerique','digital','automatiser','logiciel','application'],
  competences:   ['competence','formation','recrutement','succession','depart','autonomie'],
};

function familles(texte) {
  const mots = new Set(normaliser(texte));
  const out = new Set();
  for (const [f, cles] of Object.entries(FAMILLES))
    if (cles.some(c => [...mots].some(m => m.startsWith(c) || c.startsWith(m))))
      out.add(f);
  return out;
}

const normaliser = t => (t || '')
  .toLowerCase()
  .normalize('NFD').replace(/[̀-ͯ]/g, '')
  .replace(/[^a-z0-9\s-]/g, ' ')
  .split(/\s+/)
  .map(m => m.replace(/s$/, ''))          // pluriel grossier, suffisant ici
  .filter(m => m.length >= 4 && !VIDES.has(m));

const semainesEntre = (a, b) =>
  Math.abs((new Date(a) - new Date(b)) / 604800000);

function proximite(a, b) {
  const A = new Set(normaliser(a)), B = new Set(normaliser(b));
  if (A.size < 2 || B.size < 2) return { score: 0, communs: [] };
  const communs = [...A].filter(m => B.has(m));
  return { score: communs.length, communs };
}

/* ─────────── CANAUX — sur quels réseaux part chaque créneau ─────────── */
// Ajouté le 23/09/2026 à la demande de Jean-Michel, en pendant de la même règle dans
// controle-pipeline.mjs. Les deux lisent la MÊME table — calendrier.json, section
// `formats` — et aucun des deux ne la redéclare. Deux tables de canaux finiraient par
// diverger, et une divergence dans un garde-fou est pire que pas de garde-fou.
//
// Ce n'est pas un doublon du contrôle nocturne : check-preparation-contenu.yml ne passe
// ici que `automation-queue/*.json`, jamais `publications.json`. La règle ne se déclenche
// donc qu'à la main, sur « tout le calendrier » — c'est-à-dire au moment où l'on CALE un
// sujet, pas au moment où l'on constate la dérive le soir.
//
// Ce qu'elle aurait évité : le 23/09/2026, 33 jeudis à venir annonçaient encore
// `linkedin_company + facebook`, valeur d'avant la décision du 15/09 qui a donné le jeudi
// à LinkedIn Company + profil perso. L'erreur a vécu huit jours et n'a été vue qu'à l'œil nu.
function canauxRegistre(chemin) {
  let cal;
  try {
    cal = JSON.parse(readFileSync('automation-agent/calendrier.json', 'utf8').replace(/^﻿/, ''));
  } catch {
    avert(chemin, 'CANAUX', 'automation-agent/calendrier.json illisible : impossible de vérifier sur quels réseaux part chaque créneau. C’est la source unique, partagée avec controle-pipeline.mjs.');
    return;
  }
  const attendus = Object.fromEntries(
    Object.entries(cal.formats ?? {})
      .filter(([, f]) => Array.isArray(f.canaux) && f.canaux.length > 0)
      .map(([cle, f]) => [cle, f.canaux]),
  );
  if (Object.keys(attendus).length === 0) {
    avert(chemin, 'CANAUX', 'aucun format de calendrier.json ne déclare de `canaux` : la source unique a disparu, plus rien ne dit sur quels réseaux part chaque créneau.');
    return;
  }

  let d;
  try { d = JSON.parse(readFileSync(chemin, 'utf8').replace(/^﻿/, '')); } catch { return; }
  if (!Array.isArray(d?.publications)) return;
  // Pas de examines++ : antiDoublonRegistre a déjà compté ce fichier. Le compte doit
  // rester un nombre de FICHIERS examinés, jamais un nombre de règles passées.

  const aujourdhui = new Date().toISOString().slice(0, 10);
  const seuil = cal.regle_j7?.seuil_alerte_jours ?? 7;
  const jours = (iso) =>
    Math.round((Date.parse(`${iso}T00:00:00Z`) - Date.parse(`${aujourdhui}T00:00:00Z`)) / 86400000);

  const derives = [];
  for (const p of d.publications) {
    // On ne juge QUE l'avenir. Une entrée passée enregistre ce qui a réellement eu lieu :
    // les jeudis d'avant le 15/09/2026 portent company+facebook parce que c'était vrai
    // ce jour-là. Les signaler reviendrait à demander de réécrire l'histoire.
    if (p.date_nc < aujourdhui) continue;
    if (p.statut === 'annule' || p.statut === 'non_publie' || p.statut === 'suspendu') continue;
    const att = attendus[p.format];
    if (!att) continue;   // ad-hoc, article, férié, republication : variables par nature
    const reel = [...(p.canaux ?? [])].sort().join('+');
    if (reel !== [...att].sort().join('+')) {
      derives.push({ date: p.date_nc, format: p.format, reel, att: att.join(' + ') });
    }
  }
  if (derives.length === 0) return;

  // Un résumé, jamais une ligne par entrée : 33 lignes noieraient le reste.
  const dates = derives.map((x) => x.date).sort();
  const cas = [...new Set(derives.map((x) => `${x.format} : « ${x.reel || '(aucun)'} » au lieu de « ${x.att} »`))];
  const message = `${derives.length} échéance(s) à venir annoncent des canaux qui ne correspondent pas à leur créneau (${dates[0]} → ${dates[dates.length - 1]}). ${cas.join(' ; ')}.`;
  const imminentes = derives.filter((x) => jours(x.date) <= seuil);
  if (imminentes.length > 0) {
    err(chemin, 'CANAUX', `${message} ${imminentes.length} à moins de ${seuil} jours (${imminentes.map((x) => x.date).join(', ')}) : c’est le champ qu’on lit pour savoir où part un contenu, avant de le rédiger.`);
  } else {
    avert(chemin, 'CANAUX', `${message} Aucune à moins de ${seuil} jours : dérive documentaire, à corriger sans urgence.`);
  }
}

function antiDoublonRegistre(chemin) {
  const brut = readFileSync(chemin, 'utf8').replace(/^﻿/, '');
  let d; try { d = JSON.parse(brut); } catch { return; }
  if (!Array.isArray(d?.publications)) return;
  examines++;

  const vivantes = d.publications.filter(p =>
    p.statut !== 'annule' && p.format !== 'ferie' &&
    p.sujet && !/^(a|à) d[ée]finir/i.test(p.sujet));

  const aujourdhui = new Date().toISOString().slice(0, 10);
  const aVenir = vivantes.filter(p => p.date_nc >= aujourdhui);

  const trouvailles = [];
  for (const p of aVenir) {
    let pire = null;
    for (const q of vivantes) {
      if (q === p || q.date_nc > p.date_nc) continue;   // on ne compare qu'au passé du candidat
      const ecart = semainesEntre(p.date_nc, q.date_nc);
      if (ecart > 8) continue;                           // au-delà de 8 semaines, on se tait
      const { score, communs } = proximite(p.sujet, q.sujet);
      const fam = [...familles(p.sujet)].filter(f => familles(q.sujet).has(f));

      // Deux voies vers le signalement :
      //   — même famille d'indicateur à 4 semaines ou moins, même sans mot commun
      //   — 3 mots significatifs partagés (2 si la même quinzaine)
      const parFamille = fam.length > 0 && ecart <= 4;
      const parMots    = score >= (ecart <= 2 ? 2 : 3);
      if (!parFamille && !parMots) continue;

      const poids = fam.length * 10 + score - ecart;  // priorité à la famille, puis à la proximité
      if (!pire || poids > pire.poids) pire = { q, score, communs, ecart, fam, poids };
    }
    if (pire) {
      const j = Math.round(pire.ecart * 7);
      const cause = pire.fam.length
        ? `même famille d'indicateur (${pire.fam.join(', ')})`
        : `${pire.score} terme(s) partagé(s)`;
      trouvailles.push({ j, message:
        `${p.date_nc} « ${p.sujet.slice(0, 54)} » — ${cause} avec ${pire.q.date_nc} « ${pire.q.sujet.slice(0, 44)} », ${j} jour(s) d'écart. Vérifier que l'ANGLE diffère : c'est la conjonction qui bloque, pas le sujet voisin.`,
        extrait: pire.communs.length ? pire.communs.join(', ') : null });
    }
  }

  // Du plus serré au plus large : deux jours d'écart se traite avant vingt-huit.
  trouvailles.sort((a, b) => a.j - b.j);
  for (const t of trouvailles) avert(basename(chemin), 'anti-doublon', t.message, t.extrait);
  if (trouvailles.length) {
    console.log(`  ${GRIS}anti-doublon : ${aVenir.length} échéance(s) à venir comparées à ${vivantes.length} publication(s), ${trouvailles.length} proximité(s) signalée(s).${RAZ}`);
  }
}

/* ─────────── EXPORT PUPPETEER — les garde-fous obligatoires ───────────
 *
 * Règle du 08/07/2026. Quatre exigences, toutes lisibles dans le source :
 *   — extension .cjs (un .mjs casse le require de puppeteer)
 *   — les trois arguments de lancement
 *   — l'attente explicite du chargement des images
 *   — la preuve que les images ont VRAIMENT chargé (naturalWidth > 0)
 *
 * La quatrième est celle qui manquait partout : sans elle, Puppeteer exporte
 * des slides sans photo et le run se termine en succès apparent.
 */
const ARGS_PUPPETEER = ['--allow-file-access-from-files', '--disable-web-security', '--no-sandbox'];

function exportPuppeteer(src, chemin) {
  const nom = basename(chemin);

  // Tous les scripts Puppeteer n'exportent pas des slides. `generate-rapport-chart.cjs`
  // fabrique son propre HTML et photographie un graphique : il n'a AUCUNE image à
  // attendre, et lui réclamer une attente serait un faux positif — le genre de bruit
  // qui fait désactiver un contrôle. On ne réclame les garde-fous d'images qu'aux
  // exportateurs de slides : ceux qui ouvrent un HTML externe ou sélectionnent .slide.
  const exportateurDeSlides = /HTML_FILE/.test(src) || /\$\$\(['"]\.slide/.test(src);

  if (!/\.cjs$/i.test(chemin)) {
    err(nom, 'puppeteer', "Script d'export en .mjs ou .js — il doit être en .cjs, sinon le require de puppeteer casse.", null);
  }
  const manquants = ARGS_PUPPETEER.filter(a => !src.includes(a));
  if (manquants.length) {
    err(nom, 'puppeteer', `Argument(s) de lancement absent(s) : ${manquants.join(', ')}.`, null);
  }
  if (!exportateurDeSlides) return;   // pas de slides, pas d'images à garantir

  if (!/document\.images/.test(src)) {
    err(nom, 'puppeteer', "Aucune attente du chargement des images. Puppeteer tirera avant que les photos soient là.", null);
  }
  if (!/naturalWidth/.test(src)) {
    err(nom, 'puppeteer', "Aucun contrôle naturalWidth — rien ne prouve que les images ont réellement chargé. Un export sans photo finit en succès apparent, et l'erreur n'est vue qu'une fois publiée.", null);
  }
}

/* ─────────── NOMMAGE — le jour de DIFFUSION, jamais celui d'exécution ───────────
 *
 * Règle du 18/08/2026, sept workflows renommés ce jour-là. Ne concerne que les
 * workflows de publication : les contrôles portent leur moment d'exécution, et
 * c'est normal.
 */
const JOURS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'];

function nommageWorkflow(src, chemin) {
  const nom = basename(chemin);
  if (!/^publish-/.test(nom)) return;
  const jour = JOURS.find(j => nom.includes(j));
  if (!jour) {
    err(nom, 'nommage', `Le nom ne porte aucun jour de diffusion. Attendu publish-<jour>-<type>.yml — jamais le jour d'exécution.`, null);
    return;
  }
  const reste = nom.replace(/^publish-/, '').replace(jour, '').replace(/[-_.]|ya?ml$/g, '');
  if (reste.length < 4) {
    err(nom, 'nommage', `Le nom porte le jour « ${jour} » mais pas le type de publication.`, null);
  }
  const champNom = src.match(/^name:\s*["']?(.+?)["']?\s*$/m);
  if (champNom && !JOURS.some(j => champNom[1].toLowerCase().includes(j))) {
    avert(nom, 'nommage', `Le champ name: « ${champNom[1].slice(0, 50)} » ne mentionne pas le jour de diffusion — c'est lui qu'on lit dans la liste des workflows.`, null);
  }
}

/* ─────────── SIGNATURE DES ROUTINES ───────────
 *
 * Règle du 12/09/2026 : chaque routine signe ses livrables de son propre nom,
 * dans l'objet du brouillon. C'est ce qui a rendu l'anti-doublon Gmail propre à
 * chaque routine — sans cela, deux routines se marchent dessus dans la boîte.
 */
function signatureRoutine(src, chemin) {
  const nom = basename(chemin);
  const m = src.match(/^name:\s*(.+?)\s*$/m);
  if (!m) return;
  const routine = m[1].trim();
  // Les fiches qui ne produisent aucun livrable Gmail sont hors sujet.
  if (!/brouillon|create_draft|gmail/i.test(src)) return;
  const signe = new RegExp(`\\[\\s*PerfEco\\s*[·.\\-]\\s*${routine.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`, 'i');
  if (!signe.test(src)) {
    err(nom, 'signature', `La fiche produit un brouillon Gmail mais ne porte pas l'objet « [PerfEco · ${routine}] ». Sans signature, l'anti-doublon Gmail confond les routines.`, null);
  }
}

/* ─────────── RÈGLE J-8 — le contenu existe, pas seulement l'échéance ───────────
 *
 * Règle du 19/08/2026 : « relancer » veut dire PRODUIRE le contenu manquant,
 * pas envoyer un rappel. Le contrôle vérifie donc qu'une échéance proche a
 * réellement un texte en file — pas qu'elle est inscrite au registre.
 */
function regleJ8(pubs, dossierQueue, fichier) {
  let files = [];
  try { files = readdirSync(dossierQueue).filter(f => f.endsWith('.json')); } catch { return; }

  // Tout ce qui porte une date_prevue et un message non vide, file courante ou staging.
  const couvertes = new Map();
  for (const f of files) {
    try {
      const d = JSON.parse(readFileSync(join(dossierQueue, f), 'utf8').replace(/^﻿/, ''));
      const msg = d?.social_post?.message;
      if (d?.date_prevue && typeof msg === 'string' && msg.trim().length > 120) {
        couvertes.set(d.date_prevue, f);
      }
    } catch { /* un JSON illisible est déjà signalé par check-syntaxe */ }
  }

  const auj = new Date();
  const limite = new Date(auj.getTime() + 8 * 86400000).toISOString().slice(0, 10);
  const aujStr = auj.toISOString().slice(0, 10);

  const proches = pubs.filter(p =>
    p.statut === 'prevu' || p.statut === 'en_file' || p.statut === 'en_staging')
    .filter(p => p.date_nc >= aujStr && p.date_nc <= limite)
    .filter(p => p.format !== 'ferie' && p.format !== 'article');

  for (const p of proches) {
    if (!couvertes.has(p.date_nc)) {
      const jours = Math.round((new Date(p.date_nc) - auj) / 86400000);
      err(fichier, 'J-8', `${p.date_nc} (${p.format}, dans ${jours} j) n'a aucun texte en file. La règle J-8 demande le contenu PRODUIT, pas l'échéance inscrite.`, p.sujet?.slice(0, 60));
    }
  }
  if (proches.length) {
    console.log(`  ${GRIS}J-8 : ${proches.length} échéance(s) dans les 8 jours, ${proches.filter(p => couvertes.has(p.date_nc)).length} couverte(s) par un texte en file.${RAZ}`);
  }
}

/* ─────────── MESURE À J+7 et CONVENTIONS DE SEMAINE ───────────
 *
 * Deux règles sur le même fichier, `mesures-j7.json` :
 *   — 18/08/2026 : toute impression de moins de 7 jours est provisoire et ne
 *     sert jamais à comparer. Une décision éditoriale a été prise le 16/08 sur
 *     une mesure trop fraîche.
 *   — 15/09/2026 : deux conventions « WXX » coexistent — la semaine de
 *     PRODUCTION et la semaine ISO de PUBLICATION, décalées d'une semaine.
 *     Quatre étiquettes sur huit étaient fausses. Ici, c'est la semaine ISO de
 *     la date de publication qui fait foi.
 *
 * L'âge est RECALCULÉ depuis les deux dates : on ne fait pas confiance au champ
 * `age_jours`, qui est précisément ce qu'un contrôle doit vérifier.
 */
function semaineIso(iso) {
  const d = new Date(iso + 'T00:00:00Z');
  const j = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()));
  j.setUTCDate(j.getUTCDate() + 4 - (j.getUTCDay() || 7));      // jeudi de la semaine
  const debut = new Date(Date.UTC(j.getUTCFullYear(), 0, 1));
  return { an: j.getUTCFullYear(), num: Math.ceil(((j - debut) / 86400000 + 1) / 7) };
}

function mesuresJ7(chemin) {
  let liste;
  try { liste = JSON.parse(readFileSync(chemin, 'utf8').replace(/^﻿/, '')); } catch { return; }
  if (!Array.isArray(liste)) return;
  examines++;

  for (const m of liste) {
    if (!m.date_publication || !m.date_mesure) continue;
    const age = Math.round((new Date(m.date_mesure) - new Date(m.date_publication)) / 86400000);

    if (age < 7) {
      err(basename(chemin), 'J+7', `${m.date_publication} mesurée à ${age} jour(s) — une impression de moins de 7 jours est provisoire et ne sert jamais à comparer.`, m.sujet?.slice(0, 55));
    }
    if (typeof m.age_jours === 'number' && m.age_jours !== age) {
      err(basename(chemin), 'J+7', `${m.date_publication} : age_jours vaut ${m.age_jours}, l'écart réel entre les deux dates est de ${age}. Le champ ment.`, null);
    }
    if (m.semaine) {
      const { num } = semaineIso(m.date_publication);
      const attendu = 'W' + String(num).padStart(2, '0');
      const pose = String(m.semaine).replace(/^W0?/, 'W').padStart(3, 'W');
      if (attendu.replace(/^W0/, 'W') !== pose.replace(/^W0/, 'W')) {
        err(basename(chemin), 'WXX', `${m.date_publication} étiquetée ${m.semaine} — sa semaine ISO de PUBLICATION est ${attendu}. Ne pas confondre avec la semaine de production, décalée d'une semaine.`, m.sujet?.slice(0, 50));
      }
    }
  }
  console.log(`  ${GRIS}mesures J+7 : ${liste.length} mesure(s) examinée(s).${RAZ}`);
}

/* ─────────── LIVRAISON — toute routine finit par un brouillon Gmail ───────────
 *
 * Règle du 01/07/2026 : « Afficher » seul est invisible sans session ouverte.
 * Le journal est du texte libre, donc AVERTISSEMENT : on signale une exécution
 * réussie dont l'effet ne mentionne aucune livraison, sans prétendre trancher.
 */
function livraisonJournal(chemin) {
  let lignes;
  try { lignes = readFileSync(chemin, 'utf8').split('\n').filter(l => l.trim()); } catch { return; }
  examines++;
  // On ne juge que la DERNIÈRE exécution de chaque routine : c'est la seule
  // question actionnable — « son dernier passage a-t-il laissé un livrable ? ».
  // Reprocher un passage d'il y a trois semaines ne mène à aucune action.
  const toutes = lignes.map(l => { try { return JSON.parse(l); } catch { return null; } }).filter(Boolean);
  const derniere = new Map();
  for (const e of toutes) if (e.routine) derniere.set(e.routine, e);   // le fichier est chronologique
  // Et seulement les routines VIVANTES : un dernier passage vieux de plus de
  // trente jours désigne une tâche one-time disparue — les quatre du 06/09 ont
  // toutes été supprimées. Les signaler serait reprocher l'absence de livrable
  // à quelque chose qui n'existe plus.
  const limite = Date.now() - 30 * 86400000;
  const recentes = [...derniere.values()].filter(e => {
    const t = Date.parse(e.fin_nc || '');
    return Number.isFinite(t) && t >= limite;
  });
  const muettes = recentes.filter(e =>
    e.resultat === 'succes' && e.effet &&
    !/brouillon|gmail|draft|courriel|mail/i.test(e.effet));
  for (const e of muettes.slice(0, 5)) {
    avert(basename(chemin), 'livraison', `${e.routine} (${(e.fin_nc || '').slice(0, 10)}) : exécution réussie dont l'effet ne mentionne aucun brouillon Gmail. Sans livrable, le travail est invisible.`, e.effet.slice(0, 70));
  }
  console.log(`  ${GRIS}livraison : dernier passage de ${recentes.length} routine(s) examiné, ${muettes.length} sans mention de livrable.${RAZ}`);
}

/* ─────────── Extraction des textes à contrôler ─────────── */
// Sur un carrousel, seuls les TITRES portent la règle nº 7 : pas les étiquettes,
// pas le corps des items, pas les listes.
function titresHtml(html) {
  const out = [];
  const motifs = [
    /<h1[^>]*class="[^"]*main-title[^"]*"[^>]*>([\s\S]*?)<\/h1>/gi,
    /<h2[^>]*class="[^"]*cta-title[^"]*"[^>]*>([\s\S]*?)<\/h2>/gi,
    /<h2(?![^>]*class="[^"]*cta-title)[^>]*>([\s\S]*?)<\/h2>/gi,
    /<p[^>]*class="[^"]*subtitle[^"]*"[^>]*>([\s\S]*?)<\/p>/gi,
  ];
  for (const re of motifs) for (const m of html.matchAll(re)) out.push(m[1]);
  return out;
}

// La règle §1 porte aussi sur les encadrés : « tous les <br> des callouts
// doivent être recalés après un changement de taille » — leçon du 17/08.
function blocsCoupables(html) {
  const out = [];
  for (const re of [
    /<h1[^>]*>([\s\S]*?)<\/h1>/gi,
    /<h2[^>]*>([\s\S]*?)<\/h2>/gi,
    /<p[^>]*class="[^"]*subtitle[^"]*"[^>]*>([\s\S]*?)<\/p>/gi,
    /<div[^>]*class="[^"]*callout[^"]*"[^>]*>[\s\S]*?<p[^>]*>([\s\S]*?)<\/p>/gi,
    /<div[^>]*class="[^"]*diag-callout[^"]*"[^>]*>([\s\S]*?)<\/div>/gi,
    /<div[^>]*class="[^"]*index-desc[^"]*"[^>]*>([\s\S]*?)<\/div>/gi,
  ]) for (const m of html.matchAll(re)) out.push(m[1]);
  return out;
}

function traiterHtml(chemin) {
  const html = readFileSync(chemin, 'utf8');
  const nom = basename(chemin);
  examines++;
  for (const t of titresHtml(html)) { regle7(t, nom); regle6a(t, nom); }
  for (const b of blocsCoupables(html)) regle1(b, nom);
  regles2et4(html, nom);
  charte(html, nom);
}

function traiterJson(chemin) {
  const brut = readFileSync(chemin, 'utf8').replace(/^﻿/, '');
  let d; try { d = JSON.parse(brut); } catch { return; }
  const nom = basename(chemin);
  examines++;
  const msg = d?.social_post?.message;
  if (typeof msg === 'string' && msg.trim()) {
    // Sur un POST, la règle nº 7 ne s'applique qu'à la première ligne — l'accroche.
    regle7(msg.split('\n').find(l => l.trim()) || '', nom + ' (accroche)');
    // Densité d'emoji : au moins un marqueur visuel toutes les 3 lignes non vides.
    const lignes = msg.split('\n').filter(l => l.trim());
    const avecMarqueur = lignes.filter(l => /\p{Extended_Pictographic}|[▪️①-⑳1-9]️?⃣/u.test(l)).length;
    if (lignes.length >= 6 && avecMarqueur / lignes.length < 0.33) {
      avert(nom, 'emojis', `Densité de marqueurs faible : ${avecMarqueur} lignes sur ${lignes.length}. La règle demande un marqueur par idée.`, null);
    }
    // 06/12/2026 (revue qualité A-2026-12-06-02) : Facebook coupe l'aperçu vers le
    // 165e caractère (mesuré : 167 le 04/12, 168 le 05/12), au milieu d'un mot. Le premier
    // paragraphe doit tenir en entier dans l'aperçu : 150 caractères au plus.
    const premier = (msg.split('\n').find(l => l.trim()) || '').trim();
    const long = [...premier].length;
    if (long > 150) {
      err(nom, 'aperçu', `Premier paragraphe de ${long} caractères : Facebook le coupe vers 165, au milieu d'un mot. Le ramener à 150 au plus (une accroche complète, puis un saut de ligne).`, premier.slice(0, 90));
    }
    // 06/12/2026 (revue qualité A-2026-12-06-01) : social_post part sur la page Company
    // (et Facebook) : le cabinet parle en « nous ». Le « je » est réservé à linkedin_profil.
    const je = msg.match(/(?<![\p{L}'’])(je|j['’]|ma recommandation|mon conseil)(?![\p{L}])/iu);
    if (je) {
      err(nom, 'voix', `« ${je[0]} » dans le texte de la page Company : le cabinet parle en « nous » (« Notre conseil », « Ce que nous vous recommandons »). Le « je » est réservé au profil personnel.`, msg.slice(Math.max(0, je.index - 30), je.index + 50));
    }
  }
}

/* ─────────── Entrée ─────────── */
const args = process.argv.slice(2);
if (!args.length) {
  console.error('Usage : node scripts/controle-editorial.mjs <fichiers...> | --titre "slogan"');
  process.exit(2);
}

if (args[0] === '--sujet') {
  // Tester un sujet candidat AVANT de le poser au calendrier.
  const sujet = args.slice(1).join(' ');
  const REG = 'automation-agent/publications.json';
  examines = 1;
  try {
    const d = JSON.parse(readFileSync(REG, 'utf8').replace(/^﻿/, ''));
    const vivantes = d.publications.filter(p => p.statut !== 'annule' && p.sujet && !/^(a|à) d[ée]finir/i.test(p.sujet));
    const proches = vivantes
      .map(q => ({ q, ...proximite(sujet, q.sujet) }))
      .filter(x => x.score >= 2)
      .sort((a, b) => b.score - a.score)
      .slice(0, 5);
    if (!proches.length) console.log(`
${VERT}Aucun sujet proche dans le registre.${RAZ}`);
    else for (const x of proches)
      avert('(sujet fourni)', 'anti-doublon',
        `${x.q.date_nc} « ${x.q.sujet.slice(0, 60)} » — ${x.score} terme(s) en commun.`, x.communs.join(', '));
  } catch (e) { console.error(`Registre illisible : ${e.message}`); process.exit(2); }
} else if (args[0] === '--titre') {
  const titre = args.slice(1).join(' ');
  examines = 1;
  regle7(titre, '(titre fourni)');
  regle6a(titre, '(titre fourni)');
} else {
  for (const a of args) {
    let st; try { st = statSync(a); } catch { console.error(`${JAUNE}Introuvable : ${a}${RAZ}`); continue; }
    if (!st.isFile()) continue;
    const ext = extname(a).toLowerCase();
    if (ext === '.html') traiterHtml(a);
    else if (basename(a) === 'publications.json') {
      antiDoublonRegistre(a); canauxRegistre(a);
      try {
        const reg = JSON.parse(readFileSync(a, 'utf8').replace(/^﻿/, ''));
        regleJ8(reg.publications || [], join(dirname(a), '..', 'automation-queue'), basename(a));
      } catch { /* registre illisible : signalé ailleurs */ }
    }
    else if (basename(a) === 'mesures-j7.json') mesuresJ7(a);
    else if (/journal-executions\.jsonl$/.test(a)) livraisonJournal(a);
    else if (ext === '.json') traiterJson(a);
    else if (['.cjs', '.mjs', '.js'].includes(ext)) {
      const src = readFileSync(a, 'utf8');
      if (/puppeteer/.test(src)) { examines++; exportPuppeteer(src, a); }
    }
    else if (ext === '.yml' || ext === '.yaml') { examines++; nommageWorkflow(readFileSync(a, 'utf8'), a); }
    else if (/\.SKILL\.md$/i.test(a)) { examines++; signatureRoutine(readFileSync(a, 'utf8'), a); }
  }
}

/* ─────────── Rapport ─────────── */
console.log(`\nContrôle éditorial — ${examines} fichier(s) réellement examiné(s).`);

for (const a of avertissements) {
  console.log(`${JAUNE}  ⚠ ${a.fichier} — règle ${a.regle}${RAZ}`);
  console.log(`     ${a.message}`);
  if (a.extrait) console.log(`     ${GRIS}« ${a.extrait} »${RAZ}`);
}
for (const e of erreurs) {
  console.log(`${ROUGE}  ✖ ${e.fichier} — règle ${e.regle}${RAZ}`);
  console.log(`     ${e.message}`);
  if (e.extrait) console.log(`     ${GRIS}« ${e.extrait} »${RAZ}`);
}

if (!examines) {
  console.log(`${JAUNE}Aucun fichier examiné — ce n'est pas un succès. Vérifier les chemins fournis.${RAZ}`);
  process.exit(2);
}
if (erreurs.length) {
  console.log(`\n${ROUGE}${erreurs.length} erreur(s) bloquante(s), ${avertissements.length} avertissement(s).${RAZ}\n`);
  process.exit(1);
}
console.log(`${VERT}Aucune erreur bloquante${RAZ}${avertissements.length ? ` — ${avertissements.length} avertissement(s).` : '.'}\n`);
