#!/usr/bin/env python3
"""Total des opérations Make d'une journée NC : `ops-make-du-jour.py <journal.json> <AAAA-MM-JJ>` → « <opérations> <pire statut> ».
Sert à check-apres-publication quand la voie Facebook directe est suspendue : deux envois Make le même jour
(LinkedIn, puis Facebook avec l'image carrée). Les appels vides arrêtés par le filtre d'entrée (1 opération) ne comptent pas."""
import datetime as d
import json
import sys

jour = sys.argv[2]
ex = [e for e in json.load(open(sys.argv[1], encoding="utf-8"))["scenarioLogs"]
      if e.get("eventType") == "EXECUTION_END" and (e.get("operations") or 0) >= 2
      and (d.datetime.fromisoformat(e["timestamp"][:19]) + d.timedelta(hours=11)).strftime("%Y-%m-%d") == jour]
if ex:
    print(sum(e["operations"] for e in ex), max(e["status"] for e in ex))
