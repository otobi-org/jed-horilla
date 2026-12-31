"""
Lecture et contrôle du fichier de reprise (Markdown avec blocs CSV).

Aucune dépendance à Django : ces fonctions se testent seules.
"""

import csv
import io
import re
from collections import Counter
from datetime import datetime

LONGUEUR_MAX = 50
GENRES = {"male", "female", "other"}
MOTIF_EMAIL = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
MOTIF_TELEPHONE = re.compile(r"^\+?\d{10,15}$")
FORMATS_DATE = ("%Y-%m-%d", "%d/%m/%Y")


def date_lisible(valeur):
    """Vrai pour une date vide ou écrite AAAA-MM-JJ ou JJ/MM/AAAA."""
    if not valeur:
        return True
    for format_date in FORMATS_DATE:
        try:
            datetime.strptime(valeur, format_date)
            return True
        except ValueError:
            continue
    return False


def est_numerique(valeur):
    """Horilla réécrit un matricule numérique (« 0012 » devient « 12 »)."""
    try:
        float(valeur)
        return True
    except ValueError:
        return False


class FichierRepriseInvalide(Exception):
    pass


def lire_section(texte, numero):
    """Lignes du premier bloc CSV de la section « ## <numero>. » du fichier."""
    debut = re.search(rf"^## {re.escape(numero)}\. .*$", texte, flags=re.M)
    if not debut:
        raise FichierRepriseInvalide(f"Section {numero} absente du fichier.")
    reste = texte[debut.end() :]
    suivante = re.search(r"^## ", reste, flags=re.M)
    section = reste[: suivante.start()] if suivante else reste
    bloc = re.search(r"^```csv\n(.*?)^```", section, flags=re.M | re.S)
    if not bloc:
        raise FichierRepriseInvalide(f"Section {numero} sans bloc CSV.")
    lignes = list(csv.DictReader(io.StringIO(bloc.group(1))))
    for ligne in lignes:
        if None in ligne or None in ligne.values():
            raise FichierRepriseInvalide(
                f"Section {numero} : une ligne n'a pas le bon nombre de colonnes."
            )
    return [{cle: valeur.strip() for cle, valeur in l.items()} for l in lignes]


def nom_complet(ligne):
    return f"{ligne['First Name']} {ligne['Last Name']}"


def controler_employes(lignes, societe):
    """
    Contrôles avant import. Rend une liste de couples (anomalie, matricule),
    sans aucun nom.
    """
    anomalies = []
    badges = Counter(l["Badge ID"] for l in lignes)
    emails = Counter(l["Email"].lower() for l in lignes)
    noms = Counter(nom_complet(l) for l in lignes)

    for l in lignes:
        badge = l["Badge ID"] or "(sans matricule)"

        def signaler(anomalie):
            anomalies.append((anomalie, badge))

        if not l["Badge ID"]:
            signaler("Matricule vide")
        elif badges[l["Badge ID"]] > 1:
            signaler("Matricule en double")
        elif est_numerique(l["Badge ID"]):
            signaler("Matricule numérique, réécrit par Horilla")
        # Horilla remplace une date illisible par la date du jour (entrée) ou
        # par rien (fin de contrat), sans refuser la ligne.
        if not date_lisible(l["Date Joining"]):
            signaler("Date d'entrée illisible")
        if not date_lisible(l["Contract End Date"]):
            signaler("Fin de contrat illisible")
        if not MOTIF_EMAIL.match(l["Email"]):
            signaler("Adresse électronique invalide")
        elif emails[l["Email"].lower()] > 1:
            signaler("Adresse électronique en double")
        if not MOTIF_TELEPHONE.match(l["Phone"]):
            signaler("Téléphone invalide")
        if not l["First Name"]:
            signaler("Prénom vide")
        if l["Gender"] and l["Gender"] not in GENRES:
            signaler("Genre inconnu")
        if l["Company"] != societe:
            signaler("Société différente de la société attendue")
        if l["Job Role"] and not l["Job Position"]:
            signaler("Rôle sans poste")
        for colonne in ("Department", "Job Position", "Job Role"):
            if len(l[colonne]) > LONGUEUR_MAX:
                signaler(f"{colonne} de plus de {LONGUEUR_MAX} caractères")
        responsable = l["Reporting Manager"]
        if responsable:
            if noms[responsable] == 0:
                signaler("Responsable absent du fichier")
            elif noms[responsable] > 1:
                signaler("Responsable homonyme de plusieurs agents")
            elif responsable == nom_complet(l):
                signaler("Agent responsable de lui-même")
    return anomalies


def controler_roles(lignes):
    """
    Horilla retrouve le poste d'un rôle par son nom seul : un rôle porté par un
    poste qui existe dans plusieurs départements serait mal rattaché.
    """
    departements_par_poste = {}
    for l in lignes:
        if l["Job Position"]:
            departements_par_poste.setdefault(l["Job Position"], set()).add(
                l["Department"]
            )
    return sorted(
        {
            l["Job Position"]
            for l in lignes
            if l["Job Role"] and len(departements_par_poste[l["Job Position"]]) > 1
        }
    )
