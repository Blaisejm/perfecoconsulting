// CAPTURES APRÈS DIFFUSION, PC ÉTEINT (23/12/2026 — Jean-Michel : « tout doit se traiter via le cloud
// et mon PC fermé »). Photographie les posts réellement en ligne, SANS compte et sans contourner de blocage :
//   - LinkedIn entreprise : page publique (identifiant du post) puis module d'intégration officiel ;
//   - Facebook : API de la Page (post du jour, image servie) puis module d'intégration officiel.
// Le profil personnel LinkedIn exige une connexion : il n'est PAS photographié (même image, même texte).
// Entrée : automation-agent/demandes-captures/<id du registre>.json. Sortie, relue par la routine cloud
// controle-visuel-cloud : automation-agent/captures-apres/<id>/{*.jpg, resultat.json}. Lecture seule.
// Un post est reconnu par sa DATE NC : celle de LinkedIn est contenue dans son identifiant (id >> 22 = ms).
import { readFileSync, writeFileSync, mkdirSync, readdirSync, rmSync, existsSync } from 'node:fs';
import puppeteer from 'puppeteer-core';

const DEM = 'automation-agent/demandes-captures', SOR = 'automation-agent/captures-apres';
const PAGE_LI = 'https://www.linkedin.com/company/perfeco-consulting-nc', PAGE_FB = '552866114572775';
const GARDE_JOURS = 45;
const jourNC = (ms) => new Date(ms + 11 * 3600e3).toISOString().slice(0, 10);
const pause = (ms) => new Promise((r) => setTimeout(r, ms));
const registre = JSON.parse(readFileSync('automation-agent/publications.json', 'utf8').replace(/^\uFEFF/, '')).publications;

async function page(nav, url, largeur) {
  const p = await nav.newPage();
  await p.setViewport({ width: largeur, height: 1400, deviceScaleFactor: 2 });
  const r = await p.goto(url, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await pause(6000);
  if (!r || r.status() !== 200) throw new Error(`HTTP ${r ? r.status() : 'sans réponse'} sur ${new URL(p.url()).pathname}`);
  return p;
}
async function photo(p, fichier) {
  await p.setViewport({ width: p.viewport().width, height: 300, deviceScaleFactor: 2 });
  const h = await p.evaluate(() => Math.ceil(Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)));
  await p.setViewport({ width: p.viewport().width, height: Math.min(Math.max(h, 400), 3000), deviceScaleFactor: 2 });
  await pause(2500);
  await p.screenshot({ path: fichier, type: 'jpeg', quality: 80 });
  return (await p.evaluate(() => document.body.innerText)).trim().slice(0, 4000);
}

// La page entreprise n'est ouverte qu'UNE fois par passage : le 23/12/2026, la 2e visite a reçu un refus
// (HTTP 999). Un refus n'est pas contourné ni retenté : le canal reste dû, le passage du lendemain le reprend.
let urnsVues;
async function listePosts(nav) {
  const p = await page(nav, PAGE_LI, 1100);
  const urns = await p.evaluate(() => [...document.querySelectorAll('[data-activity-urn]')]
    .map((e) => ({ activite: e.dataset.activityUrn, partage: e.dataset.attributedUrn })));
  await p.close();
  return urns;
}
async function linkedin(nav, date, dossier) {
  urnsVues ??= await listePosts(nav);
  const urns = urnsVues;
  const vus = urns.map((u) => ({ ...u, jour: jourNC(Number(BigInt(u.activite.split(':').pop()) >> 22n)) }));
  const posts = vus.filter((u) => u.jour === date);
  if (!posts.length) throw new Error(`aucun post du ${date} sur la page publique (vus : ${vus.map((u) => u.jour).join(', ') || 'aucun'})`);
  const urn = posts[0].partage || posts[0].activite;
  const e = await page(nav, `https://www.linkedin.com/embed/feed/update/${urn}`, 552);
  const texte = await photo(e, `${dossier}/linkedin_company.jpg`);
  // Le module d'intégration RECADRE l'image en hauteur ; la page LinkedIn la montre entière. L'image
  // servie est donc gardée à part : c'est elle qui fait foi pour le cadrage, le logo et les visages.
  const src = await e.evaluate(() => [...document.querySelectorAll('img')].filter((i) => i.naturalWidth >= 400)
    .sort((a, b) => b.naturalWidth * b.naturalHeight - a.naturalWidth * a.naturalHeight)[0]?.currentSrc);
  await e.close();
  let image_servie;
  if (src) {
    const i = await fetch(src, { signal: AbortSignal.timeout(20000) });
    if (i.ok) { image_servie = 'linkedin_company-image.jpg'; writeFileSync(`${dossier}/${image_servie}`, Buffer.from(await i.arrayBuffer())); }
  }
  return { image_servie, nombre_posts_du_jour: posts.length, lien: `https://www.linkedin.com/feed/update/${posts[0].activite}`, texte };
}

async function facebook(nav, date, dossier, nom) {
  if (!process.env.FB_PAGE_TOKEN) throw new Error('secret FB_PAGE_TOKEN absent');
  const r = await fetch(`https://graph.facebook.com/v19.0/${PAGE_FB}/posts?fields=created_time,message,permalink_url,full_picture&limit=30`,
    { headers: { Authorization: `Bearer ${process.env.FB_PAGE_TOKEN}` }, signal: AbortSignal.timeout(20000) });
  const d = await r.json();
  if (!r.ok) throw new Error(`API Facebook HTTP ${r.status} : ${d.error?.message ?? 'erreur inconnue'}`);
  const posts = d.data.filter((x) => jourNC(Date.parse(x.created_time)) === date);
  if (!posts.length) throw new Error(`aucun post du ${date} sur la Page`);
  const x = posts[0], res = { nombre_posts_du_jour: posts.length, lien: x.permalink_url, texte: x.message ?? '' };
  if (x.full_picture) {
    const i = await fetch(x.full_picture, { signal: AbortSignal.timeout(20000) });
    if (i.ok) { writeFileSync(`${dossier}/${nom}-image.jpg`, Buffer.from(await i.arrayBuffer())); res.image_servie = `${nom}-image.jpg`; }
  }
  try {
    const p = await page(nav, `https://www.facebook.com/plugins/post.php?href=${encodeURIComponent(x.permalink_url)}&show_text=true&width=500&locale=fr_FR`, 520);
    const vu = await photo(p, `${dossier}/${nom}.jpg`);
    // Le jeton de la Page voit TOUT ; un visiteur, non. Du 22/11 au 23/12/2026, les posts créés par notre
    // application Meta « Non publiée » étaient invisibles du public alors que tous les contrôles étaient verts.
    res.visible_du_public = !/n.est plus disponible|no longer available|n.est pas disponible|isn.t available/i.test(vu);
    await p.close();
  } catch (e) { res.capture_erreur = e.message; }
  if (!res.image_servie && res.capture_erreur) throw new Error(`ni image ni capture : ${res.capture_erreur}`);
  return res;
}

// Ménage : les captures servent au contrôle, pas d'archive.
if (existsSync(SOR)) for (const d of readdirSync(SOR)) {
  if (/^\d{4}-\d\d-\d\d-/.test(d) && Date.now() - Date.parse(d.slice(0, 10)) > GARDE_JOURS * 864e5) rmSync(`${SOR}/${d}`, { recursive: true });
}
const demandes = readdirSync(DEM).filter((f) => f.endsWith('.json'));
if (!demandes.length) { console.log('Aucune demande.'); process.exit(0); }
// Un navigateur PAR canal : deux onglets d'un même navigateur se bloquent à la capture (constaté le 23/12/2026).
async function avecNavigateur(f) {
  const nav = await puppeteer.launch({ headless: true, protocolTimeout: 40000, executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox', '--lang=fr-FR'] });
  let minuteur;
  try { return await Promise.race([f(nav), new Promise((_, non) => { minuteur = setTimeout(() => non(new Error('délai de 75 s dépassé')), 75000); })]); }
  finally { clearTimeout(minuteur); nav.process()?.kill('SIGKILL'); }
}
for (const f of demandes) {
  const id = f.replace(/\.json$/, ''), pub = registre.find((p) => p.id === id);
  if (!pub || !/^\d{4}-\d\d-\d\d-(mardi|jeudi|vendredi)$/.test(id)) { console.log(`::warning::demande ${id} : publication inconnue, ignorée`); rmSync(`${DEM}/${f}`); continue; }
  const dossier = `${SOR}/${id}`;
  mkdirSync(dossier, { recursive: true });
  const taches = { linkedin_company: () => avecNavigateur((nav) => linkedin(nav, pub.date_nc, dossier)) };
  if (pub.canaux.includes('facebook')) taches.facebook = () => avecNavigateur((nav) => facebook(nav, pub.date_nc, dossier, 'facebook'));
  if (pub.format === 'jeudi') {                       // Facebook reçoit le jeudi en reprise, le samedi
    const samedi = new Date(Date.parse(pub.date_nc) + 2 * 864e5).toISOString().slice(0, 10);
    delete taches.facebook;
    if (jourNC(Date.now()) >= samedi) taches.facebook_samedi = () => avecNavigateur((nav) => facebook(nav, samedi, dossier, 'facebook_samedi'));
  }
  const canaux = Object.fromEntries(await Promise.all(Object.entries(taches).map(async ([c, t]) => {
    for (let essai = 1; ; essai++) {
      try { return [c, { etat: 'photographie', ...(await t()) }]; }
      catch (e) { if (essai === 2 || /HTTP 999/.test(e.message)) return [c, { etat: 'inaccessible', erreur: String(e.message).slice(0, 300) }]; await pause(8000); }
    }
  })));
  writeFileSync(`${dossier}/resultat.json`, JSON.stringify({ publication: id, date_nc: pub.date_nc, pris_le: new Date().toISOString(), canaux }, null, 2) + '\n');
  rmSync(`${DEM}/${f}`);
  for (const [c, v] of Object.entries(canaux)) console.log(`::${v.visible_du_public === false ? 'error' : v.etat === 'photographie' ? 'notice' : 'warning'} title=${id} ${c}::${v.visible_du_public === false ? 'INVISIBLE DU PUBLIC' : v.etat}${v.erreur ? ' — ' + v.erreur : ' — ' + v.lien}`);
}
process.exit(0);
