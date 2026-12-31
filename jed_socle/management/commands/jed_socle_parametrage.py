"""
Charge les listes et les tables datées de jed_socle depuis data/parametres/.

Une ligne absente est créée. Une ligne présente et identique est laissée.
Une ligne présente et différente (modifiée depuis l'interface) n'est jamais
écrasée : l'écart est signalé. Une valeur illisible arrête tout, rien n'est écrit.

    manage.py jed_socle_parametrage --settings=jed_config.settings [--simuler]
"""

import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from jed_socle.models import (
    BaremeParts,
    Categorie,
    Convention,
    Echelon,
    LimitesContrat,
    TypeContrat,
    TypePiece,
)

OUI_NON = {"oui": True, "non": False}


class Simulation(Exception):
    pass


def lire(chemin, colonnes):
    if not chemin.exists():
        raise CommandError(f"{chemin.name} : fichier absent")
    # Numéros de ligne du fichier, commentaires compris, pour des messages justes.
    numerotees = [(numero, ligne) for numero, ligne in enumerate(chemin.read_text(encoding="utf-8-sig").splitlines(), start=1)
                  if ligne.strip() and not ligne.startswith("#")]
    if not numerotees:
        raise CommandError(f"{chemin.name} : aucune ligne d'en-tête")
    numeros = [numero for numero, _ligne in numerotees[1:]]
    lecteur = csv.DictReader([ligne for _numero, ligne in numerotees], delimiter=";")
    manquantes = [c for c in colonnes if c not in (lecteur.fieldnames or [])]
    if manquantes:
        raise CommandError(f"{chemin.name} : colonne(s) absente(s) : {', '.join(manquantes)}")
    resultat = []
    for numero, ligne in zip(numeros, lecteur):
        if None in ligne:
            raise CommandError(f"{chemin.name}, ligne {numero} : plus de colonnes que l'en-tête "
                               "(point-virgule dans un texte ?)")
        resultat.append((numero, {k: (v or "").strip() for k, v in ligne.items()}))
    return resultat


class Lecteur:
    def __init__(self, nom, numero):
        self.ou = f"{nom}, ligne {numero}"

    def erreur(self, colonne, valeur):
        return CommandError(f"{self.ou} : {colonne} illisible ({valeur!r})")

    def date(self, ligne, colonne):
        try:
            return date.fromisoformat(ligne[colonne])
        except ValueError:
            raise self.erreur(colonne, ligne[colonne]) from None

    def decimal(self, ligne, colonne):
        try:
            valeur = Decimal(ligne[colonne])
        except InvalidOperation:
            raise self.erreur(colonne, ligne[colonne]) from None
        if not valeur.is_finite() or valeur < 0:
            raise self.erreur(colonne, ligne[colonne])
        return valeur

    def entier(self, ligne, colonne, vide=False):
        if vide and ligne[colonne] == "":
            return None
        if not ligne[colonne].isdecimal():
            raise self.erreur(colonne, ligne[colonne])
        return int(ligne[colonne])

    def booleen(self, ligne, colonne):
        if ligne[colonne].lower() not in OUI_NON:
            raise self.erreur(colonne, ligne[colonne])
        return OUI_NON[ligne[colonne].lower()]

    def texte(self, ligne, colonne):
        if not ligne[colonne]:
            raise self.erreur(colonne, "")
        return ligne[colonne]


class Command(BaseCommand):
    help = "Charge les listes et les tables datées de jed_socle depuis data/parametres/."

    def add_arguments(self, parser):
        parser.add_argument("--dossier", default=str(Path(settings.BASE_DIR) / "data" / "parametres"))
        parser.add_argument("--simuler", action="store_true", help="Essai à blanc : rien n'est écrit.")

    def handle(self, *args, dossier, simuler, **options):
        self.dossier = Path(dossier)
        self.bilan = {}
        self.ecarts = []
        lots = self.preparer()
        try:
            with transaction.atomic():
                for table, modele, cle, valeurs in lots:
                    try:
                        self.ecrire(table, modele, cle, valeurs)
                    except ValidationError as erreur:
                        lisible = " / ".join(str(v[1] if isinstance(v, tuple) else v) for v in cle.values())
                        raise CommandError(f"{table}, {lisible} : valeur refusée ({'; '.join(erreur.messages)})") from None
                if simuler:
                    raise Simulation
        except Simulation:
            pass
        self.rendre(simuler)

    # --- lecture : tout est lu et vérifié avant la moindre écriture ------------

    def preparer(self):
        lots = []
        nom = "parts-fiscales.csv"
        # Chaque lot porte son origine, pour situer une erreur de validation en base.
        champs = ["base_seul", "base_marie_ou_veuf_avec_enfant", "conjoint_sans_revenu", "par_enfant",
                  "maximum", "non_resident", "trimf_marie_conjoint_sans_revenu", "trimf_autres"]
        for numero, ligne in lire(self.dossier / nom, ["en_vigueur_le", *champs, "source", "confirme"]):
            lu = Lecteur(nom, numero)
            valeurs = {c: lu.decimal(ligne, c) for c in champs}
            valeurs.update(source=ligne["source"], confirme=lu.booleen(ligne, "confirme"))
            lots.append(("Barème des parts", BaremeParts, {"en_vigueur_le": lu.date(ligne, "en_vigueur_le")}, valeurs))

        nom = "limites-contrats.csv"
        champs = ["cdd_duree_max_mois", "cdd_cumul_max_mois", "cdd_renouvellements_max", "alerte_echeance_jours"]
        for numero, ligne in lire(self.dossier / nom, ["en_vigueur_le", *champs, "alerte_essai_jours", "source", "confirme"]):
            lu = Lecteur(nom, numero)
            valeurs = {c: lu.entier(ligne, c) for c in champs}
            valeurs.update(alerte_essai_jours=lu.entier(ligne, "alerte_essai_jours", vide=True),
                           source=ligne["source"], confirme=lu.booleen(ligne, "confirme"))
            lots.append(("Limites des contrats", LimitesContrat, {"en_vigueur_le": lu.date(ligne, "en_vigueur_le")}, valeurs))

        nom = "socle-types-contrat.csv"
        for numero, ligne in lire(self.dossier / nom, ["code", "libelle", "duree_limitee", "avec_bulletin"]):
            lu = Lecteur(nom, numero)
            lots.append(("Types de contrat", TypeContrat, {"code": lu.texte(ligne, "code")},
                         {"libelle": lu.texte(ligne, "libelle"), "duree_limitee": lu.booleen(ligne, "duree_limitee"),
                          "avec_bulletin": lu.booleen(ligne, "avec_bulletin")}))

        nom = "socle-types-piece.csv"
        for numero, ligne in lire(self.dossier / nom, ["code", "libelle"]):
            lu = Lecteur(nom, numero)
            lots.append(("Types de pièce", TypePiece, {"code": lu.texte(ligne, "code")},
                         {"libelle": lu.texte(ligne, "libelle")}))

        lots.extend(self.preparer_classification())
        self.refuser_les_doublons(lots)
        return lots

    @staticmethod
    def refuser_les_doublons(lots):
        """Deux lignes de même clé dans les fichiers : erreur, jamais un « écart » avec la base."""
        vues = set()
        for table, _modele, cle, valeurs in lots:
            if table in ("Conventions", "Catégories"):
                continue  # regroupées et contrôlées par preparer_classification
            repere = (table, tuple(sorted((k, str(v)) for k, v in cle.items())))
            if repere in vues:
                lisible = " / ".join(str(v[1] if isinstance(v, tuple) else v) for v in cle.values())
                raise CommandError(f"{table} : la clé {lisible} figure deux fois dans les fichiers")
            vues.add(repere)

    def preparer_classification(self):
        nom = "socle-classification.csv"
        colonnes = ["convention", "convention_libelle", "categorie", "categorie_libelle", "cadre",
                    "ordre_categorie", "echelon", "echelon_libelle", "ordre_echelon"]
        conventions, categories, echelons = {}, {}, []
        for numero, ligne in lire(self.dossier / nom, colonnes):
            lu = Lecteur(nom, numero)
            conv = lu.texte(ligne, "convention")
            cat = (conv, lu.texte(ligne, "categorie"))
            valeurs_conv = {"libelle": lu.texte(ligne, "convention_libelle")}
            valeurs_cat = {"libelle": lu.texte(ligne, "categorie_libelle"), "cadre": lu.booleen(ligne, "cadre"),
                           "ordre": lu.entier(ligne, "ordre_categorie")}
            for dico, cle, valeurs in ((conventions, conv, valeurs_conv), (categories, cat, valeurs_cat)):
                if cle in dico and dico[cle] != valeurs:
                    differences = [c for c in valeurs if dico[cle][c] != valeurs[c]]
                    raise CommandError(f"{lu.ou} : {', '.join(differences)} diffère d'une ligne précédente "
                                       f"pour {cle if isinstance(cle, str) else ' / '.join(cle)}")
                dico[cle] = valeurs
            echelons.append((cat, lu.texte(ligne, "echelon"),
                             {"libelle": lu.texte(ligne, "echelon_libelle"), "ordre": lu.entier(ligne, "ordre_echelon")}))
        lots = [("Conventions", Convention, {"code": code}, v) for code, v in conventions.items()]
        lots += [("Catégories", Categorie, {"convention": ("conv", c), "code": code}, v)
                 for (c, code), v in categories.items()]
        lots += [("Échelons", Echelon, {"categorie": ("cat", cat), "code": code}, v) for cat, code, v in echelons]
        return lots

    # --- écriture ----------------------------------------------------------------

    def resoudre(self, cle):
        resolue = {}
        for champ, valeur in cle.items():
            if isinstance(valeur, tuple) and valeur[0] == "conv":
                valeur = Convention.objects.get(code=valeur[1])
            elif isinstance(valeur, tuple) and valeur[0] == "cat":
                conv, code = valeur[1]
                valeur = Categorie.objects.get(convention__code=conv, code=code)
            resolue[champ] = valeur
        return resolue

    def ecrire(self, table, modele, cle, valeurs):
        bilan = self.bilan.setdefault(table, {"créée(s)": 0, "inchangée(s)": 0, "écart(s)": 0})
        cle = self.resoudre(cle)
        existante = modele.objects.filter(**cle).first()
        if existante is None:
            modele.objects.create(**cle, **valeurs)
            bilan["créée(s)"] += 1
            return
        differences = [c for c, v in valeurs.items() if getattr(existante, c) != v]
        if not differences:
            bilan["inchangée(s)"] += 1
            return
        bilan["écart(s)"] += 1
        repere = " / ".join(str(getattr(v, "code", v)) if not isinstance(v, date) else v.isoformat()
                            for v in cle.values())
        for champ in differences:
            self.ecarts.append(f"{table} : {repere} {champ}")

    def rendre(self, simuler):
        if simuler:
            self.stdout.write("Essai à blanc : rien n'est écrit.")
        for table, bilan in self.bilan.items():
            self.stdout.write(f"{table} : " + ", ".join(f"{n} {libelle}" for libelle, n in bilan.items()))
        if not self.bilan:
            self.stdout.write("Aucune ligne à charger.")
        if self.ecarts:
            self.stdout.write("Écarts non écrasés (valeur de la base gardée) :")
            for ecart in self.ecarts:
                self.stdout.write(f"  {ecart}")
