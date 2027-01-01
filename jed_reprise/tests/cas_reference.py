"""Lecture des cas de référence fictifs (tests/cas_reference/personnel/) et construction du classeur."""

import csv
import re
from datetime import date, timedelta
from pathlib import Path

from django.conf import settings

DOSSIER = Path(settings.BASE_DIR) / "tests" / "cas_reference" / "personnel"
FICHIERS = {"Agents": "agents.csv", "Dossier JED": "dossier.csv", "Contrats": "contrats.csv"}
JOUR_RELATIF = re.compile(r"^J([+-]\d+)$")


def resoudre(valeur, aujourd_hui):
    """« J-540 » devient la date 540 jours avant aujourd'hui, au format AAAA-MM-JJ."""
    trouve = JOUR_RELATIF.match(valeur or "")
    if trouve:
        return (aujourd_hui + timedelta(days=int(trouve.group(1)))).isoformat()
    return valeur


def feuilles(aujourd_hui=None):
    """Les trois feuilles : {nom: (en-têtes, [lignes sous forme de dictionnaires])}."""
    aujourd_hui = aujourd_hui or date.today()
    resultat = {}
    for feuille, nom in FICHIERS.items():
        with open(DOSSIER / nom, encoding="utf-8", newline="") as flux:
            lecteur = csv.DictReader(flux, delimiter=";")
            lignes = [{k: resoudre(v, aujourd_hui) for k, v in ligne.items()} for ligne in lecteur]
            resultat[feuille] = (list(lecteur.fieldnames), lignes)
    return resultat


def ecrire_classeur(chemin, contenu):
    """Écrit un classeur .xlsx à partir de {feuille: (en-têtes, lignes)}."""
    import openpyxl

    classeur = openpyxl.Workbook()
    classeur.remove(classeur.active)
    for feuille, (entetes, lignes) in contenu.items():
        onglet = classeur.create_sheet(feuille)
        onglet.append(entetes)
        for ligne in lignes:
            onglet.append([ligne.get(e, "") for e in entetes])
    classeur.save(chemin)
    return chemin
