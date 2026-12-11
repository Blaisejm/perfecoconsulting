#!/usr/bin/env python3
"""SURVEILLANCE DES WORKFLOWS (29/11/2026) — version cloud de la routine locale
perfeco-verif-github-actions (Jean-Michel : « Oui, lance-la »). Lancé par
.github/workflows/surveillance-workflows.yml, du lundi au vendredi vers 12h00 NC.

Règles de lecture reprises de la routine locale :
- la liste de référence est automation-agent/calendrier.json → workflows_surveilles ;
  elle est comparée à la liste RÉELLE des workflows du dépôt (un écart est signalé) ;
- un workflow est en anomalie si son DERNIER run terminé est en « failure », quel que
  soit le jour (un échec non corrigé continue d'alerter) ;
- check-preparation-contenu échoue VOLONTAIREMENT quand il trouve une anomalie de
  contenu : on relaie l'anomalie de contenu, pas une panne d'outillage ;
- check-syntaxe : un échec est BLOQUANT et prioritaire (le pipeline ne tournerait pas) ;
  pas de contrôle de fraîcheur (il ne tourne qu'au push) ;
- shadow-* : essai sans publication, un échec est une simple information ;
- controle_fraicheur_heures : au-delà, l'absence de run EST l'anomalie ;
- pour chaque échec, les annotations d'erreur du run donnent la cause.
Sorties : résumé Markdown (GITHUB_STEP_SUMMARY), /tmp/surveillance.json, et
/tmp/surveillance-issue.md si une alerte doit être ouverte. Ne publie rien.
"""
import json, os, sys, urllib.request, datetime

REPO = os.environ.get('GITHUB_REPOSITORY', 'Blaisejm/perfecoconsulting')
TOKEN = os.environ.get('GH_TOKEN', '')
API = f'https://api.github.com/repos/{REPO}'

def get(path):
    req = urllib.request.Request(path if path.startswith('http') else f'{API}/{path}',
        headers={'Authorization': f'Bearer {TOKEN}', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def annotations(run_id):
    msgs = []
    try:
        for job in get(f'actions/runs/{run_id}/jobs').get('jobs', []):
            if job.get('conclusion') != 'failure':
                continue
            cid = job['check_run_url'].rsplit('/', 1)[-1]
            for a in get(f'check-runs/{cid}/annotations'):
                m = a.get('message', '')
                # Issue PUBLIQUE (dépôt public) : erreurs seulement, jamais les avertissements, et jamais
                # rien qui touche à la comptabilité (routines Broussan) ; la ligne générique de sortie est inutile.
                if a.get('annotation_level') != 'failure' or m.startswith('Process completed with exit code'):
                    continue
                if any(s in (m + (a.get('title') or '')).lower() for s in ('broussan', 'bci', 'iban', 'rib ', 'facture')):
                    msgs.append('(une erreur concernant une routine interne est masquée ici : voir le run)')
                    continue
                msgs.append(f"{a.get('title') or ''} {m}".strip())
    except Exception as e:
        msgs.append(f'(annotations illisibles : {e})')
    return msgs[:8]

now = datetime.datetime.now(datetime.timezone.utc)
cal = json.load(open('automation-agent/calendrier.json', encoding='utf-8-sig'))
ref = {k: v for k, v in cal.get('workflows_surveilles', {}).items() if not k.startswith('_')}

try:
    reels = {w['path'].rsplit('/', 1)[-1]: w for w in get('actions/workflows?per_page=100')['workflows']
             if w['path'].startswith('.github/workflows/')}
except Exception as e:
    reels = None
    erreur_api = str(e)

anomalies, infos, lignes = [], [], []
if reels is None:
    anomalies.append(('bloquant', 'API GitHub', f"la surveillance n'a pas pu lire les workflows : {erreur_api}", None, []))
else:
    for f in sorted(set(reels) - set(ref)):
        if reels[f].get('state') == 'active':
            anomalies.append(('ecart', f, 'workflow actif ABSENT de calendrier.json → workflows_surveilles : à inscrire (cadence, publie).', None, []))
    for f in sorted(set(ref) - set(reels)):
        anomalies.append(('ecart', f, "inscrit dans calendrier.json mais ABSENT du dépôt : à retirer (l'API renverrait indéfiniment son dernier run).", None, []))
    for f, conf in ref.items():
        if f not in reels:
            continue
        try:
            runs = get(f'actions/workflows/{f}/runs?per_page=10').get('workflow_runs', [])
        except Exception as e:
            anomalies.append(('anomalie', f, f'runs illisibles : {e}', None, []))
            continue
        termines = [r for r in runs if r.get('status') == 'completed' and r.get('conclusion') not in ('cancelled', 'skipped')]
        dernier = termines[0] if termines else None
        etat = dernier['conclusion'] if dernier else 'aucun run'
        quand = dernier['created_at'] if dernier else '-'
        lignes.append(f"| `{f}` | {etat} | {quand} |")
        seuil = conf.get('controle_fraicheur_heures')
        if seuil and runs:
            age = (now - datetime.datetime.fromisoformat(runs[0]['created_at'].replace('Z', '+00:00'))).total_seconds() / 3600
            if age > seuil:
                anomalies.append(('anomalie', f, f"aucun run depuis {age:.0f} h (seuil {seuil} h) : le cron ne se déclenche plus (workflow désactivé pour inactivité ?).", runs[0]['html_url'], []))
        if not dernier or dernier['conclusion'] != 'failure':
            continue
        # 04/12/2026 : un échec déjà examiné et traité est inscrit dans calendrier.json
        # (acquitte_runs = ids de runs) : il passe en information au lieu de rouvrir une
        # issue chaque jour jusqu'au prochain run réussi (issues #25 et #27).
        if str(dernier['id']) in {str(x) for x in conf.get('acquitte_runs', [])}:
            infos.append(('info', f, f"dernier échec déjà traité : {conf.get('acquitte_note', 'acquitté')}", dernier['html_url'], []))
            continue
        notes = annotations(dernier['id'])
        if f.startswith('shadow-') or conf.get('essai'):
            infos.append(('info', f, 'essai sans publication en échec (information, rien de perdu).', dernier['html_url'], notes))
        elif f == 'check-syntaxe.yml':
            anomalies.append(('bloquant', f, 'BLOQUANT : le pipeline ne serait pas exécutable en l\'état (erreur de syntaxe au dernier push).', dernier['html_url'], notes))
        elif f == 'check-preparation-contenu.yml' and os.environ.get('CONTENU_ACTUEL') == 'ok':
            # 12/12/2026 : le contrôle refait à l'instant est vert → échec déjà corrigé.
            infos.append(('info', f, f"échec du {dernier['created_at'][:10]} déjà corrigé : contrôle de contenu refait à l'instant, vert.", dernier['html_url'], []))
        elif f == 'check-preparation-contenu.yml':
            anomalies.append(('contenu', f, 'le filet nocturne a trouvé une anomalie de CONTENU (échec volontaire) — voir ses erreurs.', dernier['html_url'], notes))
        elif conf.get('publie'):
            anomalies.append(('bloquant', f, 'workflow qui PUBLIE en échec : publication possiblement perdue — vérifier les canaux avant tout renvoi.', dernier['html_url'], notes))
        else:
            anomalies.append(('anomalie', f, 'contrôle en échec.', dernier['html_url'], notes))

ordre = {'bloquant': 0, 'contenu': 1, 'anomalie': 2, 'ecart': 3}
anomalies.sort(key=lambda a: ordre.get(a[0], 9))

def bloc(items):
    out = []
    for niveau, f, texte, lien, notes in items:
        out.append(f"- **{niveau.upper()}** `{f}` — {texte}" + (f" ([run]({lien}))" if lien else ''))
        out += [f"  - {n}" for n in notes]
    return out

resume = ['## Surveillance des workflows', '', f"{len(ref)} workflow(s) de référence, {len(anomalies)} anomalie(s), {len(infos)} information(s).", '']
resume += bloc(anomalies) + bloc(infos) + ['', '| Workflow | Dernier run terminé | Créé le (UTC) |', '|---|---|---|'] + lignes
open(os.environ.get('GITHUB_STEP_SUMMARY', '/dev/null'), 'a', encoding='utf-8').write('\n'.join(resume) + '\n')
print('\n'.join(resume))
if anomalies:
    corps = ['La surveillance quotidienne des workflows (remplace la routine locale `perfeco-verif-github-actions`) a relevé :', '']
    corps += bloc(anomalies)
    if infos:
        corps += ['', 'Pour information :'] + bloc(infos)
    corps += ['', 'Vérifier sur les canaux ce qui est réellement parti avant tout nouvel envoi.']
    open('/tmp/surveillance-issue.md', 'w', encoding='utf-8').write('\n'.join(corps))
json.dump({'anomalies': len(anomalies), 'infos': len(infos), 'surveilles': len(ref)},
          open('/tmp/surveillance.json', 'w', encoding='utf-8'))
