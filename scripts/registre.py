#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Registre des publications et des validations, version CLOUD (23/12/2026).

Équivalent Python de planning.ps1 -Rafraichir, etendre-cahier.ps1 et validations.ps1, qui
exigent Windows. Mêmes règles. Lancé par la routine cloud perfeco-rappel-quotidien-cloud.

  python3 scripts/registre.py etat                      planning à 21 j, échéances à produire
  python3 scripts/registre.py rafraichir                recalcule les statuts depuis automation-queue/
  python3 scripts/registre.py etendre                   horizon de 6 mois, fériés calculés, arbitrages
  python3 scripts/registre.py validations               code 3 si un délai de 48 h est écoulé
  python3 scripts/registre.py appliquer-defauts [--id]  APRÈS avoir appliqué le défaut au contenu
  python3 scripts/registre.py relayer --id <id>         APRÈS avoir mis la question dans un brouillon
  python3 scripts/registre.py trancher --id <id> --decision "..." [--par "Jean-Michel"]
  python3 scripts/registre.py ouvrir --routine R --objet O --question Q --defaut D
                              [--options A --options B] [--impact I] [--publication P] [--avant ISO]

Les fichiers sont modifiés par remplacement ciblé : jamais de json.dump du registre entier (un
diff de 3 000 lignes cacherait les vrais changements). Le résultat est relu avant écriture.
"""
import argparse, datetime as dt, glob, json, os, sys

RACINE = os.environ.get("REGISTRE_RACINE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(RACINE, "automation-agent", "publications.json")
VAL = os.path.join(RACINE, "automation-agent", "validations.json")
NC = dt.timezone(dt.timedelta(hours=11))
MAINT = dt.datetime.now(NC).replace(microsecond=0)
AUJ = MAINT.date()
FORMATS = ("mardi", "jeudi", "vendredi")
TERMINAUX = ("annule", "non_publie", "suspendu")
DEC = json.JSONDecoder()


class Doc:
    """Texte JSON + objet : on modifie le texte, à l'endroit exact, et on relit."""

    def __init__(self, chemin, liste):
        self.chemin, self.liste, self.touche = chemin, liste, False
        with open(chemin, encoding="utf-8-sig", newline="") as f:
            brut = f.read()
        self.crlf = "\r\n" in brut
        self.t = brut.replace("\r\n", "\n")
        self.obj = json.loads(self.t)

    @staticmethod
    def _saute(t, i):
        while t[i] in " \t\r\n":
            i += 1
        return i

    def _champs(self, i):
        """Positions (début, fin) de chaque valeur de l'objet qui commence en i."""
        t, out = self.t, {}
        i = self._saute(t, i + 1)
        while t[i] != "}":
            cle, i = DEC.raw_decode(t, i)
            i = self._saute(t, self._saute(t, i) + 1)
            _, f = DEC.raw_decode(t, i)
            out[cle] = (i, f)
            i = self._saute(t, f)
            if t[i] == ",":
                i = self._saute(t, i + 1)
        return out

    def _elements(self):
        debut = self._champs(self._saute(self.t, 0))[self.liste][0]
        i = self._saute(self.t, debut + 1)
        out = []
        while self.t[i] != "]":
            _, f = DEC.raw_decode(self.t, i)
            out.append((i, f))
            i = self._saute(self.t, f)
            if self.t[i] == ",":
                i = self._saute(self.t, i + 1)
        return out

    def items(self):
        return self.obj[self.liste]

    def _relire(self):
        self.obj = json.loads(self.t)
        self.touche = True

    @staticmethod
    def _rendu(v, marge):
        return json.dumps(v, ensure_ascii=False, indent=4).replace("\n", "\n" + " " * marge)

    def _colonne(self, i):
        return i - (self.t.rfind("\n", 0, i) + 1)

    def fixer(self, id_, cle, valeur):
        n = [k for k, e in enumerate(self.items()) if e.get("id") == id_]
        if len(n) != 1:
            sys.exit(f"ERREUR : {len(n)} entrée(s) « {id_} » — rien n'est écrit.")
        debut = self._elements()[n[0]][0]
        champs, marge = self._champs(debut), self._colonne(debut) + 4
        if cle in champs:
            a, b = champs[cle]
            self.t = self.t[:a] + self._rendu(valeur, marge) + self.t[b:]
        else:
            b = max(f for _, f in champs.values())
            self.t = self.t[:b] + ",\n" + " " * marge + f'"{cle}":  ' + self._rendu(valeur, marge) + self.t[b:]
        self._relire()

    def racine(self, cle, valeur):
        a, b = self._champs(self._saute(self.t, 0))[cle]
        self.t = self.t[:a] + json.dumps(valeur, ensure_ascii=False) + self.t[b:]
        self._relire()

    def inserer(self, e, tri=None):
        """Avant le premier élément dont la clé de tri est plus grande, sinon à la fin."""
        elements = self._elements()
        colonne = self._colonne(elements[0][0])
        bloc = self._rendu(e, colonne)
        k = next((k for k, x in enumerate(self.items()) if tri and tri(x) > tri(e)), None)
        if k is None:
            f = elements[-1][1]
            self.t = self.t[:f] + ",\n" + " " * colonne + bloc + self.t[f:]
        else:
            a = elements[k][0]
            self.t = self.t[:a] + bloc + ",\n" + " " * colonne + self.t[a:]
        self._relire()

    def enregistrer(self):
        if not self.touche:
            return
        self.racine("derniere_maj", AUJ.isoformat())
        ids = [e.get("id") for e in self.items()]
        if len(ids) != len(set(ids)):
            sys.exit("ERREUR : identifiant en double — rien n'est écrit.")
        with open(self.chemin, "w", encoding="utf-8", newline="") as f:
            f.write(self.t.replace("\n", "\r\n") if self.crlf else self.t)


def jour(s):
    return dt.date.fromisoformat(s)


def file_prete(chemin, date_nc):
    try:
        with open(chemin, encoding="utf-8-sig") as f:
            q = json.load(f)
        return q.get("date_prevue") == date_nc and bool(((q.get("social_post") or {}).get("message") or "").strip())
    except (OSError, ValueError):
        return False


def rafraichir():
    d, n = Doc(PUB, "publications"), 0
    q = os.path.join(RACINE, "automation-queue")
    for e in list(d.items()):
        if e["statut"].startswith("publie") or e["statut"] in TERMINAUX:
            continue
        statut, source = e["statut"], None
        if jour(e["date_nc"]) < AUJ:
            statut = "echeance_depassee"
        elif e["format"] in FORMATS:
            statut = "prevu"
            if file_prete(os.path.join(q, e["format"] + ".json"), e["date_nc"]):
                statut, source = "en_file", f"automation-queue/{e['format']}.json"
            else:
                for c in sorted(glob.glob(os.path.join(q, e["format"] + "-*pret.json"))):
                    if file_prete(c, e["date_nc"]):
                        statut, source = "en_staging", "automation-queue/" + os.path.basename(c)
                        break
        if statut != e["statut"] or (source and source != e.get("source")):
            print(f"  {e['id']} : {e['statut']} -> {statut}")
            d.fixer(e["id"], "statut", statut)
            if source:
                d.fixer(e["id"], "source", source)
            n += 1
    d.enregistrer()
    print(f"RAFRAICHI: changements={n}")


def paques(a):
    g, c, r = a % 19, a // 100, a % 100
    h = (19 * g + c - c // 4 - (c - (c + 8) // 25 + 1) // 3 + 15) % 30
    l = (32 + 2 * (c % 4) + 2 * (r // 4) - h - r % 4) % 7
    m = (g + 11 * h + 22 * l) // 451
    x = h + l - 7 * m + 114
    return dt.date(a, x // 31, x % 31 + 1)


def feries(a):
    p, j = paques(a), dt.timedelta
    f = {dt.date(a, 1, 1): "Jour de l'An", p + j(1): "Lundi de Pâques", dt.date(a, 5, 1): "Fête du Travail",
         dt.date(a, 5, 8): "Victoire 1945", p + j(39): "Ascension", p + j(50): "Lundi de Pentecôte",
         dt.date(a, 7, 14): "Fête Nationale", dt.date(a, 8, 15): "Assomption",
         dt.date(a, 9, 24): "Fête de la Citoyenneté (NC)", dt.date(a, 11, 1): "Toussaint",
         dt.date(a, 11, 11): "Armistice", dt.date(a, 12, 25): "Noël"}
    return {k.isoformat(): v for k, v in f.items()}


def etendre(mois=6):
    m = AUJ.month - 1 + mois
    an, mo = AUJ.year + m // 12, m % 12 + 1
    dernier = (dt.date(an + mo // 12, mo % 12 + 1, 1) - dt.timedelta(1)).day
    cible = dt.date(an, mo, min(AUJ.day, dernier))
    fer = {k: v for a in range(AUJ.year, cible.year + 1) for k, v in feries(a).items()}
    d = Doc(PUB, "publications")
    ids, n = {e["id"] for e in d.items()}, 0
    regle = {"mardi": (0, -1, "lundi", "Post long / carrousel"), "jeudi": (2, -1, "mercredi", "Post court"),
             "vendredi": (3, 1, "samedi", "Veille économique NC")}
    tous = ["linkedin_company", "linkedin_perso", "facebook"]
    canaux = {"mardi": tous, "jeudi": ["linkedin_company", "facebook"], "vendredi": tous}

    def cle(e):
        return e["date_nc"], e.get("heure_nc") or ""

    def entree(date, fmt, libelle, sujet, can, note, statut="prevu", arb=None):
        return {"id": f"{date}-{fmt}", "date_nc": date, "heure_nc": "11:00", "format": fmt, "libelle": libelle,
                "sujet": sujet, "semaine": None, "canaux": can, "statut": statut, "source": None,
                "bascule": None, "preuve": None, "note": note, "arbitrage": arb}

    j = AUJ + dt.timedelta((1 - AUJ.weekday()) % 7)
    while j <= cible:
        for fmt, (dec, repli, vers, lib) in regle.items():
            normale = j + dt.timedelta(dec)
            iso, rep = normale.isoformat(), (normale + dt.timedelta(repli)).isoformat()
            if f"{iso}-{fmt}" in ids or f"{rep}-{fmt}" in ids:
                continue
            if iso in fer:
                fete = fer[iso]
                arb = {"statut": "ouvert",
                       "question": f"{fete} tombe le {iso}, un jour de {fmt}. Décaler au {vers} {rep}, ou sauter cette semaine ?",
                       "echeance": (normale - dt.timedelta(9)).isoformat(), "ouvert_le": AUJ.isoformat()}
                note = (f"Le {iso} est férié en Nouvelle-Calédonie ({fete}). Règle du 21/08/2026 : "
                        f"un {fmt} férié bascule vers le {vers}. Date proposée : {rep}.")
                nouvelles = [entree(rep, fmt, f"{lib} — ⚠️ décalé ({fete} le {iso})", "à définir", canaux[fmt], note, arb=arb),
                             entree(iso, "ferie", f"JOUR FÉRIÉ — {fete}", "aucune publication", [],
                                    f"Créneau {fmt} reporté au {rep}.", "annule")]
            else:
                nouvelles = [entree(iso, fmt, lib, "à définir", canaux[fmt], None)]
            for e in nouvelles:
                if e["id"] not in ids:
                    d.inserer(e, cle)
                    ids.add(e["id"])
                    n += 1
                    print(f"  + {e['id']}  {e['libelle']}")
        j += dt.timedelta(7)
    if n and cible.isoformat() > (d.obj.get("_horizon") or ""):
        d.racine("_horizon", cible.isoformat())
    d.enregistrer()
    print(f"CAHIER: ajouts={n} horizon={d.obj.get('_horizon')}")


def questions():
    """(id, auteur, question, défaut, limite ou None si jamais posée, jours avant l'échéance)"""
    out = []
    for e in Doc(VAL, "validations").items():
        if e["statut"] == "ouvert":
            try:
                lim = dt.datetime.fromisoformat(e["repondre_avant"])
            except (ValueError, TypeError):
                lim = MAINT  # échéance illisible : traitée comme échue, jamais de blocage silencieux
            out.append((e["id"], e["routine"], e["question"], e["defaut"], lim, None))
    for p in Doc(PUB, "publications").items():
        a = p.get("arbitrage")
        if a and a.get("statut") == "ouvert":
            jours = (jour(a["echeance"]) - AUJ).days if a.get("echeance") else None
            lim = dt.datetime.fromisoformat(a["relaye_le"] + "T09:00:00+11:00") + dt.timedelta(hours=48) if a.get("relaye_le") else None
            out.append((p["id"], "arbitrage du calendrier", a["question"], f"maintien de la date de repli {p['date_nc']}", lim, jours))
    return out


def validations():
    ouvertes = echues = a_poser = 0
    for id_, qui, q, defaut, lim, jours in questions():
        if lim is None:
            a_poser += 1
            proche = jours is not None and jours <= 21
            etat = f"PAS ENCORE POSÉE (échéance dans {jours} j, " + ("à mettre dans le prochain brouillon)" if proche else "dormante)")
        elif lim <= MAINT:
            echues += 1
            etat = f"DÉLAI ÉCOULÉ depuis le {lim:%d/%m %Hh%M}"
        else:
            ouvertes += 1
            etat = f"en attente jusqu'au {lim:%d/%m %Hh%M}"
        print(f"\n[{id_}] {qui} — {etat}\n   {q}\n   défaut : {defaut}")
    print(f"\nVALIDATIONS: ouvertes={ouvertes} echues={echues} a_poser={a_poser}")
    return 3 if echues else 0


def appliquer_defauts(id_=None):
    par = "systeme (48 h sans reponse - regle du 12/09/2026)"
    v, p, n = Doc(VAL, "validations"), Doc(PUB, "publications"), [0, 0]
    for i, _, _, defaut, lim, _ in questions():
        if lim is None or lim > MAINT or (id_ and i != id_):
            continue
        if any(e["id"] == i for e in v.items()):
            for k, x in (("statut", "tranche_par_defaut"), ("decision", defaut), ("tranche_a", MAINT.isoformat()), ("par", par)):
                v.fixer(i, k, x)
            n[0] += 1
        else:
            e = next(e for e in p.items() if e["id"] == i)
            decision = f"Defaut applique : la publication reste a la date de repli {e['date_nc']} (regles de decalage du 21/08/2026)."
            p.fixer(i, "arbitrage", {**e["arbitrage"], "statut": "pris", "decision": decision, "tranche_le": AUJ.isoformat(), "par": par})
            n[1] += 1
        print(f"  {i} -> {defaut}")
    v.enregistrer()
    p.enregistrer()
    print(f"DEFAUTS_APPLIQUES: validations={n[0]} arbitrages={n[1]}")


def arbitrage(p, id_):
    e = next((e for e in p.items() if e["id"] == id_ and e.get("arbitrage")), None)
    if not e:
        sys.exit(f"ERREUR : aucune question « {id_} ».")
    return e["arbitrage"]


def relayer(id_):
    v = Doc(VAL, "validations")
    for e in v.items():
        if e["id"] == id_:
            v.fixer(id_, "rappels", int(e.get("rappels") or 0) + 1)
            v.enregistrer()
            print(f"{id_} relayée ; échéance inchangée : {e['repondre_avant']}")
            return
    p = Doc(PUB, "publications")
    a = arbitrage(p, id_)
    if not a.get("relaye_le"):
        p.fixer(id_, "arbitrage", {**a, "relaye_le": AUJ.isoformat()})
        p.enregistrer()
    print(f"{id_} relayée ; délai de 48 h en cours.")


def trancher(a):
    v = Doc(VAL, "validations")
    if any(e["id"] == a.id for e in v.items()):
        for k, x in (("statut", "tranche"), ("decision", a.decision), ("par", a.par), ("tranche_a", MAINT.isoformat())):
            v.fixer(a.id, k, x)
        v.enregistrer()
    else:
        p = Doc(PUB, "publications")
        p.fixer(a.id, "arbitrage", {**arbitrage(p, a.id), "statut": "pris", "decision": a.decision,
                                    "tranche_le": AUJ.isoformat(), "par": a.par})
        p.enregistrer()
    print(f"{a.id} tranchée : {a.decision}")


def ouvrir(a):
    v = Doc(VAL, "validations")
    deja = next((e for e in v.items() if e["routine"] == a.routine and e["objet"] == a.objet and e["statut"] == "ouvert"), None)
    if deja:
        print(f"Déjà ouverte : {deja['id']} — échéance inchangée ({deja['repondre_avant']})")
        return
    lim, ecrete = MAINT + dt.timedelta(hours=48), False
    if a.avant and dt.datetime.fromisoformat(a.avant) < lim:
        lim, ecrete = dt.datetime.fromisoformat(a.avant), True
    base = f"v-{AUJ.isoformat()}-"
    nid = base + "%02d" % (1 + sum(e["id"].startswith(base) for e in v.items()))
    v.inserer({"id": nid, "routine": a.routine, "objet": a.objet, "question": a.question, "options": a.options or [],
               "defaut": a.defaut, "impact": a.impact, "publication": a.publication, "ouvert_a": MAINT.isoformat(),
               "repondre_avant": lim.isoformat(), "delai_heures": round((lim - MAINT).total_seconds() / 3600, 1),
               "ecrete": ecrete, "statut": "ouvert", "decision": None, "tranche_a": None, "par": None, "rappels": 0})
    v.enregistrer()
    print(f"Ouverte : {nid} — réponse avant le {lim:%d/%m/%Y %Hh%M} (NC)")


def etat():
    pubs = Doc(PUB, "publications").items()
    print(f"Aujourd'hui : {MAINT:%d/%m/%Y %Hh%M} (NC)")
    a_prod, dep = [], []
    for e in pubs:
        k = (jour(e["date_nc"]) - AUJ).days
        if e["statut"] == "echeance_depassee":
            dep.append(e["id"])
        if 0 <= k <= 21 or e["statut"] == "echeance_depassee":
            print(f"  {'J-%d' % k if k >= 0 else 'passée':<7} {e['date_nc']}  {e['format']:<9} {e['statut']:<18} {e['sujet']}")
        if e["format"] in FORMATS and e["statut"] in ("prevu", "en_production") and 0 <= k <= 7:
            a_prod.append((k, e))
    for k, e in a_prod:
        print(f"  A PRODUIRE  J-{k}  {e['id']}  {e['sujet']}")
    print(f"ETAT: a_produire={len(a_prod)} depassees={len(dep)} {' '.join(dep)}".rstrip())


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="c", required=True)
    for c in ("etat", "rafraichir", "etendre", "validations"):
        s.add_parser(c)
    s.add_parser("appliquer-defauts").add_argument("--id")
    s.add_parser("relayer").add_argument("--id", required=True)
    t = s.add_parser("trancher")
    t.add_argument("--id", required=True)
    t.add_argument("--decision", required=True)
    t.add_argument("--par", default="Jean-Michel")
    o = s.add_parser("ouvrir")
    for x in ("routine", "objet", "question", "defaut"):
        o.add_argument("--" + x, required=True)
    o.add_argument("--options", action="append")
    o.add_argument("--impact", default="")
    o.add_argument("--publication", default="")
    o.add_argument("--avant")
    a = p.parse_args()
    if a.c == "appliquer-defauts":
        return appliquer_defauts(a.id)
    if a.c == "relayer":
        return relayer(a.id)
    if a.c == "trancher":
        return trancher(a)
    if a.c == "ouvrir":
        return ouvrir(a)
    return {"etat": etat, "rafraichir": rafraichir, "etendre": etendre, "validations": validations}[a.c]()


if __name__ == "__main__":
    sys.exit(main())
