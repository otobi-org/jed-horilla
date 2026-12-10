"""
Lecture des tables de paramètres de data/parametres/ et des réglages nommés
des décisions D1 à D7. Aucun nombre de jours n'est écrit dans le code.
"""

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from django.conf import settings

from jed_conges.models import RegleTypeConge

DOSSIER = Path(settings.BASE_DIR) / "data" / "parametres"
TYPES = DOSSIER / "conges-types.csv"
MAJORATIONS = DOSSIER / "conges-majorations-anciennete.csv"

OUVRABLES, OUVRES = "ouvrables", "ouvres"
LONGUEUR_NOM = 30  # leave.LeaveType.name
PERIODES = ("mois", "an", "evenement", "")
DEBUT_MOIS, FIN_MOIS = "debut_mois", "fin_mois"


class ParametresIncoherents(Exception):
    pass


@dataclass(frozen=True)
class TypeLu:
    code: str
    nom: str
    nom_document: str
    paye: bool
    droit_ouvrables: float | None
    droit_ouvres: float | None
    periode: str
    report_annees: float | None
    minimum_annuel: float | None
    hors_feries_repos: bool
    anciennete_mois: int
    circuit: str
    circuit_long: str
    delai_demande: bool
    sexe: str
    stagiaires: bool
    date_entree: bool
    jouissance_mois: int | None
    majorations: bool
    acquisition: str
    saisie_rh: bool
    consomme_avant: str

    def droit(self, unite):
        return self.droit_ouvrables if unite == OUVRABLES else self.droit_ouvres


def _lignes(chemin):
    try:
        texte = Path(chemin).read_text(encoding="utf-8")
    except OSError as erreur:
        raise ParametresIncoherents(f"table illisible : {erreur}")
    utiles = [ligne for ligne in texte.splitlines() if ligne.strip() and not ligne.lstrip().startswith("#")]
    return list(csv.DictReader(utiles, delimiter=";"))


def _oui(valeur, ligne):
    if valeur not in ("oui", "non"):
        raise ParametresIncoherents(f"« oui » ou « non » attendu, pas « {valeur} » : {ligne}")
    return valeur == "oui"


def _nombre(valeur, ligne, entier=False):
    if valeur in ("", None):
        return None
    try:
        return int(valeur) if entier else float(valeur.replace(",", "."))
    except ValueError:
        raise ParametresIncoherents(f"nombre illisible « {valeur} » : {ligne}")


def _circuit(valeur, ligne):
    niveaux = [niveau.strip() for niveau in valeur.split(",") if niveau.strip()]
    inconnus = [niveau for niveau in niveaux if niveau not in RegleTypeConge.NIVEAUX]
    if inconnus or len(set(niveaux)) != len(niveaux):
        raise ParametresIncoherents(f"circuit illisible « {valeur} » (niveaux : N1, RH, DE) : {ligne}")
    return ",".join(niveaux)


def lire_types(chemin=TYPES):
    types = []
    for brut in _lignes(chemin):
        ligne = {cle: (valeur or "").strip() for cle, valeur in brut.items()}
        resume = f"{ligne.get('code')} ({Path(chemin).name})"
        try:
            lu = TypeLu(
                code=ligne["code"],
                nom=ligne["nom"],
                nom_document=ligne["nom_document"],
                paye=_oui(ligne["paye"], resume),
                droit_ouvrables=_nombre(ligne["droit_ouvrables"], resume),
                droit_ouvres=_nombre(ligne["droit_ouvres"], resume),
                periode=ligne["periode"],
                report_annees=_nombre(ligne["report_annees"], resume),
                minimum_annuel=_nombre(ligne["minimum_annuel"], resume),
                hors_feries_repos=_oui(ligne["hors_feries_repos"], resume),
                anciennete_mois=_nombre(ligne["anciennete_mois"], resume, entier=True) or 0,
                circuit=_circuit(ligne["circuit"], resume),
                circuit_long=_circuit(ligne["circuit_long"], resume),
                delai_demande=_oui(ligne["delai_demande"], resume),
                sexe=ligne["sexe"],
                stagiaires=_oui(ligne["stagiaires"], resume),
                date_entree=_oui(ligne["date_entree"], resume),
                jouissance_mois=_nombre(ligne["jouissance_mois"], resume, entier=True),
                majorations=_oui(ligne["majorations"], resume),
                acquisition=ligne["acquisition"],
                saisie_rh=_oui(ligne["saisie_rh"], resume),
                consomme_avant=ligne["consomme_avant"],
            )
        except KeyError as erreur:
            raise ParametresIncoherents(f"colonne absente de {Path(chemin).name} : {erreur}")
        if not lu.code or not lu.nom:
            raise ParametresIncoherents(f"code et nom obligatoires : {resume}")
        if len(lu.nom) > LONGUEUR_NOM:
            raise ParametresIncoherents(f"nom de plus de {LONGUEUR_NOM} caractères : {lu.nom}")
        if lu.periode not in PERIODES or lu.sexe not in ("", "F"):
            raise ParametresIncoherents(f"période ou sexe inconnu : {resume}")
        if (lu.droit_ouvrables is None) != (lu.droit_ouvres is None):
            raise ParametresIncoherents(f"droit à donner dans les deux unités, ou dans aucune : {resume}")
        if (lu.droit_ouvrables is None) != (lu.periode == ""):
            raise ParametresIncoherents(f"un droit fixé demande une période, et inversement : {resume}")
        if lu.report_annees is not None and lu.periode != "mois":
            raise ParametresIncoherents(f"le report ne vaut que pour une acquisition mensuelle : {resume}")
        if (lu.acquisition in (DEBUT_MOIS, FIN_MOIS)) != (lu.periode == "mois") or (
            lu.acquisition not in ("", DEBUT_MOIS, FIN_MOIS)
        ):
            raise ParametresIncoherents(
                f"acquisition : « {DEBUT_MOIS} » ou « {FIN_MOIS} » pour une période « mois », vide sinon : {resume}"
            )
        if lu.saisie_rh and (lu.periode != "evenement" or lu.droit_ouvrables or lu.droit_ouvres):
            raise ParametresIncoherents(
                f"un type saisi par les RH n'a ni droit ni remise à zéro (période « evenement », droit 0) : {resume}"
            )
        types.append(lu)
    if not types:
        raise ParametresIncoherents(f"aucun type dans {Path(chemin).name}")
    for champ in ("code", "nom"):
        valeurs = [getattr(lu, champ) for lu in types]
        if len(set(valeurs)) != len(valeurs):
            raise ParametresIncoherents(f"{champ} présent deux fois dans {Path(chemin).name}")
    codes = {lu.code for lu in types}
    for lu in types:
        if lu.consomme_avant and (lu.consomme_avant not in codes or lu.consomme_avant == lu.code):
            raise ParametresIncoherents(f"consomme_avant : code inconnu « {lu.consomme_avant} » : {lu.code}")
    if sum(lu.saisie_rh for lu in types) > 1:
        raise ParametresIncoherents("un seul type peut être saisi par les RH (reliquat)")
    return types


def lire_majorations(chemin=MAJORATIONS):
    lignes = []
    for brut in _lignes(chemin):
        resume = f"{dict(brut)} ({Path(chemin).name})"
        try:
            en_vigueur = date.fromisoformat((brut["en_vigueur_le"] or "").strip())
            annees = _nombre((brut["annees"] or "").strip(), resume, entier=True)
            jours = _nombre((brut["jours"] or "").strip(), resume)
        except KeyError as erreur:
            raise ParametresIncoherents(f"colonne absente de {Path(chemin).name} : {erreur}")
        except ValueError:
            raise ParametresIncoherents(f"date illisible (attendu AAAA-MM-JJ) : {resume}")
        if annees is None or jours is None:
            raise ParametresIncoherents(f"années et jours obligatoires : {resume}")
        lignes.append((en_vigueur, annees, jours))
    return lignes


# --- Décisions D1 à D7 ---------------------------------------------------------

DECISIONS = (
    ("D1", "JED_CONGES_UNITE", (OUVRABLES, OUVRES), "unité de décompte des congés"),
    ("D2", "JED_CONGES_TYPES_EMPLOI", None, "types d'emploi qui ont droit aux congés"),
    ("D3", "JED_CONGES_PRISE_ANTICIPEE", ("oui", "non"), "prise par anticipation avant 12 mois de service"),
    ("D4", "JED_CONGES_DELAI_DEMANDE", None, "jours entre la demande et le départ en congé annuel"),
    ("D5", "JED_CONGES_SEUIL_DIRECTEUR", None, "jours au-delà desquels le Directeur exécutif valide"),
    ("D6", "JED_CONGES_MAJORATION_MERES", ("ccni", "code_du_travail"), "majoration pour les mères (non développée)"),
    ("D7", "JED_CONGES_JUSTIFICATIF_MALADIE", ("ccni", "48h", "72h"), "délai pour justifier une maladie (contrôle des RH)"),
)
PROVISOIRES = (
    ("JED_CONGES_DEMARRAGE", "date de démarrage des congés dans Horilla (décision du 9 décembre 2026)"),
    ("JED_CONGES_GROUPE_RH", "groupe dont les membres saisissent les reliquats"),
    ("JED_CONGES_PAS_RELIQUAT", "pas de saisie du reliquat, en jours (décision du 10 décembre 2026)"),
    ("JED_CONGES_PIECE_EXTENSIONS", "types de fichier admis pour la pièce d'un reliquat"),
    ("JED_CONGES_PIECE_TAILLE_MAX_MO", "taille maximale de la pièce d'un reliquat, en Mo"),
    ("JED_CONGES_POSTE_RH", "poste qui tient le niveau « RH » du circuit"),
    ("JED_CONGES_POSTE_DIRECTEUR", "poste qui tient le niveau « Directeur exécutif »"),
    ("JED_CONGES_TYPES_EMPLOI_STAGIAIRES", "types d'emploi des stagiaires"),
    ("JED_FERIES_DATES_FIXES", "fêtes à date fixe : une ligne par année, ou une ligne récurrente"),
)


def _texte(valeur):
    if isinstance(valeur, date):
        return f"{valeur:%d/%m/%Y}"
    return ", ".join(valeur) if isinstance(valeur, (list, tuple)) else str(valeur)


def verifier_les_reglages():
    for _numero, nom, permises, _sens in DECISIONS:
        valeur = getattr(settings, nom, None)
        if valeur is None or (permises and valeur not in permises):
            attendu = f" (attendu : {', '.join(permises)})" if permises else ""
            raise ParametresIncoherents(f"réglage {nom} absent ou inconnu : « {valeur} »{attendu}")
    if settings.JED_CONGES_PAS_RELIQUAT <= 0:
        raise ParametresIncoherents("réglage JED_CONGES_PAS_RELIQUAT : attendu un nombre de jours positif (0.5, 1)")
    if not settings.JED_CONGES_PIECE_EXTENSIONS or settings.JED_CONGES_PIECE_TAILLE_MAX_MO <= 0:
        raise ParametresIncoherents(
            "réglages JED_CONGES_PIECE_EXTENSIONS et JED_CONGES_PIECE_TAILLE_MAX_MO : "
            "attendu au moins un type de fichier et une taille positive"
        )


def rapport_des_decisions():
    lignes = ["Décisions D1 à D7 : réglages provisoires (recommandation du document), à changer dans .env"]
    for numero, nom, _permises, sens in DECISIONS:
        lignes.append(f"  {numero} — {nom} = {_texte(getattr(settings, nom))}  ({sens})")
    lignes.append("Autres réglages provisoires, à confirmer :")
    for nom, sens in PROVISOIRES:
        lignes.append(f"  {nom} = {_texte(getattr(settings, nom))}  ({sens})")
    return lignes


def unite():
    return settings.JED_CONGES_UNITE


def demarrage():
    """La date de démarrage des congés dans Horilla : aucun droit ne court avant."""
    return settings.JED_CONGES_DEMARRAGE
