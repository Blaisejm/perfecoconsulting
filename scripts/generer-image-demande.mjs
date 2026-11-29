#!/usr/bin/env node
// ---------------------------------------------------------------------------
// GÉNÉRATION D'IMAGE À LA DEMANDE, PC ÉTEINT (30/11/2026 — Jean-Michel : « Oui, fais-le »).
//
// Pourquoi : l'outil generate_image (serveur perfeco-publisher) vit sur le PC ; les routines
// cloud claude.ai n'ont ni la clé OpenAI ni l'outil. Elles déposent donc une DEMANDE dans le
// dépôt, et le workflow generer-image.yml (qui détient le secret OPENAI_API_KEY) la traite ici.
//
// Entrée : automation-agent/demandes-images/<id>.json
//   {"id": "<a-z0-9-, 3 à 60 car.>", "prompt": "<20 à 4000 car.>",
//    "format": "square|portrait|landscape" (défaut square), "qualite": "low|medium|high" (défaut medium),
//    "demandeur": "<nom de la routine>"}
// Sortie : public/slides/generes/<id>.png (servi par le site → https://www.perfeco.nc/slides/generes/<id>.png)
//          automation-agent/demandes-images/<id>.resultat.json {statut, url, modele, format, qualite, fin_utc, erreur}
//
// Garde-fous : identifiant contrôlé (pas de chemin), une image par demande, une demande déjà
// traitée n'est jamais refaite, plafond de PLAFOND_JOUR images par jour UTC (coût OpenAI).
// La clé n'est jamais écrite nulle part : elle passe par l'environnement du workflow.
// Code de sortie : 0 = rien à faire ou tout réussi ; 1 = au moins une demande en échec.
// ---------------------------------------------------------------------------
import fs from "fs";
import path from "path";
import { execFileSync } from "child_process";

const DOSSIER = "automation-agent/demandes-images";
const SORTIE = "public/slides/generes";
const PLAFOND_JOUR = Number(process.env.PLAFOND_IMAGES_JOUR || 6);
const URL_BASE = "https://www.perfeco.nc/slides/generes";
const MODELE = process.env.OPENAI_IMAGE_MODEL || "gpt-image-2";

if (!fs.existsSync(DOSSIER)) { console.log("Aucune demande."); process.exit(0); }
fs.mkdirSync(SORTIE, { recursive: true });

const aujourdHui = new Date().toISOString().slice(0, 10);
const resultats = fs.readdirSync(DOSSIER).filter(f => f.endsWith(".resultat.json"));
let faitsAujourdHui = resultats.filter(f => {
  try { const r = JSON.parse(fs.readFileSync(path.join(DOSSIER, f), "utf8"));
        return r.statut === "ok" && (r.fin_utc || "").startsWith(aujourdHui); } catch { return false; }
}).length;

const demandes = fs.readdirSync(DOSSIER).filter(f => f.endsWith(".json") && !f.endsWith(".resultat.json")).sort();
let echecs = 0, traitees = 0;

function ecrire(id, obj) {
  fs.writeFileSync(path.join(DOSSIER, `${id}.resultat.json`),
    JSON.stringify({ id, ...obj, modele: MODELE, fin_utc: new Date().toISOString() }, null, 1) + "\n");
}

for (const f of demandes) {
  const base = f.replace(/\.json$/, "");
  if (fs.existsSync(path.join(DOSSIER, `${base}.resultat.json`))) continue;   // déjà traitée
  let d;
  try { d = JSON.parse(fs.readFileSync(path.join(DOSSIER, f), "utf8")); }
  catch (e) { ecrire(base, { statut: "refus", erreur: `JSON illisible : ${e.message}` }); echecs++; continue; }
  const id = String(d.id || "");
  const prompt = String(d.prompt || "");
  const format = ["square", "portrait", "landscape"].includes(d.format) ? d.format : "square";
  const qualite = ["low", "medium", "high"].includes(d.qualite) ? d.qualite : "medium";
  if (id !== base || !/^[a-z0-9-]{3,60}$/.test(id)) {
    ecrire(base, { statut: "refus", erreur: "id invalide : il doit être égal au nom du fichier, en a-z 0-9 et tirets (3 à 60)" }); echecs++; continue;
  }
  if (prompt.length < 20 || prompt.length > 4000) {
    ecrire(id, { statut: "refus", erreur: `prompt de ${prompt.length} caractères (20 à 4000 attendus)` }); echecs++; continue;
  }
  if (faitsAujourdHui >= PLAFOND_JOUR) {
    console.log(`::warning title=Images::plafond de ${PLAFOND_JOUR} images/jour atteint — ${id} attendra demain.`);
    continue;   // pas de résultat : la demande sera reprise au prochain passage
  }
  console.log(`Génération ${id} (${format}, ${qualite}) pour ${d.demandeur || "?"}…`);
  try {
    // execFileSync : arguments passés tels quels, sans shell (aucune interprétation du prompt).
    try {
      const out = execFileSync("node", ["production/outils/generate-image.mjs", prompt, id, "generes", format, qualite],
        { stdio: ["ignore", "pipe", "pipe"], encoding: "utf8", env: { ...process.env, IMAGES_LIBRARY_PATH: "public/slides", OPENAI_IMAGE_MODEL: MODELE } });
      process.stdout.write(out);
    } catch (e) {
      // On garde la RÉPONSE d'OpenAI (fin de stderr), jamais la ligne de commande qui recopie le prompt.
      const brut = [String(e.stderr || ""), String(e.stdout || "")].join("\n").split("\n")
        .filter(l => l.trim() && !l.includes(prompt.slice(0, 40)));
      throw new Error(brut.slice(-6).join(" | ") || `code ${e.status}`);
    }
    const png = path.join(SORTIE, `${id}.png`);
    const taille = fs.existsSync(png) ? fs.statSync(png).size : 0;
    if (taille < 10000) throw new Error(`PNG absent ou trop petit (${taille} octets)`);
    ecrire(id, { statut: "ok", url: `${URL_BASE}/${id}.png`, fichier: png, octets: taille, format, qualite, demandeur: d.demandeur || null });
    faitsAujourdHui++; traitees++;
    console.log(`::notice title=Image ${id}::générée (${taille} octets) → ${URL_BASE}/${id}.png (en ligne après le déploiement du site, 2 à 5 min)`);
  } catch (e) {
    ecrire(id, { statut: "echec", erreur: String(e.message || e).slice(0, 500), format, qualite, demandeur: d.demandeur || null });
    console.log(`::error title=Image ${id}::${String(e.message || e).slice(0, 300)}`);
    echecs++;
  }
}
console.log(`Bilan : ${traitees} image(s) générée(s), ${echecs} échec(s) ; ${faitsAujourdHui}/${PLAFOND_JOUR} aujourd'hui.`);
process.exit(echecs ? 1 : 0);
