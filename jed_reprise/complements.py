"""
Contrôle du fichier de complétude des dossiers (plans : docs/lots/L2/plan-reprise-complements.md
et docs/lots/L2/plan-reprise-socle.md pour les colonnes du dossier JED).

Aucune dépendance à la base : ces fonctions se testent seules. Les anomalies
sont des triplets (matricule, champ, motif) : jamais de nom, jamais de valeur.
"""

from dataclasses import dataclass, field
from datetime import date, datetime

from dateutil.relativedelta import relativedelta

from jed_reprise.lecture import lire_section
from jed_socle import regles

CLE = "Matricule"

# Clé interne -> en-tête de colonne du classeur. Les clés servent aussi aux
# options --champs et --remplacer (banque regroupe les quatre colonnes bancaires).
COLONNES = {
    "date_entree": "Date d'entrée",
    "responsable": "Responsable (matricule)",
    "poste": "Poste",
    "date_naissance": "Date de naissance",
    "adresse": "Adresse",
    "situation": "Situation matrimoniale",
    "enfants": "Nombre d'enfants",
    "banque": "Banque",
    "agence": "Agence",
    "compte": "Numéro de compte (RIB)",
    "code_banque": "Code banque",
}

CHAMPS_HORILLA = ["date_entree", "responsable", "poste", "date_naissance", "adresse", "situation", "enfants",
                  "banque"]

# Colonnes du dossier JED (jed_socle), dans l'ordre du classeur remis le 31 décembre 2026.
COLONNES_SOCLE = {
    "matricule_registre": "Matricule du registre",
    "ipres": "N° IPRES",
    "css": "N° CSS",
    "type_piece": "Type de pièce d'identité",
    "numero_piece": "N° de pièce d'identité",
    "nationalite": "Nationalité",
    "categorie": "Catégorie",
    "echelon": "Échelon",
    "cadre": "Cadre (oui/non)",
}

# Champs du dossier JED pour --champs et --remplacer. situation_jed lit la colonne « Situation
# matrimoniale » (décision du 1er janvier 2027) ; piece regroupe type et numéro, classification
# regroupe catégorie et échelon (la colonne « Cadre » ne sert qu'au contrôle).
CHAMPS_SOCLE = ["situation_jed", "matricule_registre", "ipres", "css", "piece", "nationalite", "classification"]

CHAMPS = CHAMPS_HORILLA + CHAMPS_SOCLE

# Jamais importée.
COLONNES_NON_IMPORTEES = ["Remarques des RH"]

SITUATIONS = {"Célibataire": "single", "Marié(e)": "married", "Divorcé(e)": "divorced"}
SITUATIONS_JED = {"Célibataire": regles.CELIBATAIRE, "Marié(e)": regles.MARIE, "Divorcé(e)": regles.DIVORCE}
OUI_NON = {"oui": True, "non": False}

FORMATS_DATE = ("%Y-%m-%d", "%d/%m/%Y")
ENTREE_AU_PLUS_TOT = date(1960, 1, 1)
AGE_MIN, AGE_MAX = 14, 80
ENFANTS_MAX = 30
# Longueurs des champs de Horilla (employee/models.py) : au-delà, l'enregistrement est refusé.
LONGUEUR_BANQUE = 50
LONGUEUR_ADRESSE = 200
# Longueurs des champs du dossier JED (jed_socle/models.py).
LONGUEUR_NUMERO = 30  # matricule du registre, IPRES, CSS
LONGUEUR_PIECE = 50
LONGUEUR_NATIONALITE = 50
RANG = "_rang"  # numéro de ligne du classeur, ajouté à la lecture


@dataclass
class CategorieRef:
    pk: int
    cadre: bool
    echelons: dict = field(default_factory=dict)  # code ou libellé en minuscules -> identifiant


@dataclass
class References:
    actifs: set
    inactifs: set = field(default_factory=set)
    departement: dict = field(default_factory=dict)  # matricule -> département
    postes: dict = field(default_factory=dict)  # département -> intitulés des postes
    types_piece: dict = field(default_factory=dict)  # code ou libellé en minuscules -> code
    categories: dict = field(default_factory=dict)  # code en minuscules -> [CategorieRef]
    categories_libelle: dict = field(default_factory=dict)  # libellé en minuscules -> [CategorieRef]


def forme_numero(numero):
    """Numéro comparé sans espaces ni casse (même règle que jed_socle.models.forme)."""
    return "".join(texte(numero).split()).upper()


def cle_liste(valeur):
    return " ".join(texte(valeur).split()).lower()


def texte(valeur):
    if valeur is None:
        return ""
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)
    if isinstance(valeur, datetime):
        valeur = valeur.date()
    if isinstance(valeur, date):
        return valeur.isoformat()
    return str(valeur).strip()


def lire_date(valeur):
    if isinstance(valeur, datetime):
        return valeur.date()
    if isinstance(valeur, date):
        return valeur
    for format_date in FORMATS_DATE:
        try:
            return datetime.strptime(texte(valeur), format_date).date()
        except ValueError:
            continue
    return None


def age(naissance, au):
    return relativedelta(au, naissance).years


def designation(badge, refs, rang):
    """Le matricule s'il existe dans Horilla ; sinon le numéro de ligne (la case peut contenir un nom)."""
    if badge in refs.actifs or badge in refs.inactifs:
        return badge
    return f"ligne {rang}" if rang is not None else "(matricule inconnu)"


def normaliser(ligne, refs, aujourd_hui, rang=None):
    """
    Rend (valeurs, anomalies) pour une ligne du classeur. Seules les cases
    remplies et correctes donnent une valeur.
    """
    badge = texte(ligne.get(CLE))
    rang = ligne.get(RANG, rang)
    anomalies = []

    def anomalie(champ, motif):
        anomalies.append((designation(badge, refs, rang), champ, motif))

    if badge in refs.inactifs:
        anomalie("matricule", "agent inactif")
        return {}, anomalies
    if badge not in refs.actifs:
        anomalie("matricule", "inconnu")
        return {}, anomalies

    cases = {cle: ligne.get(colonne) for cle, colonne in COLONNES.items()}
    valeurs = {}

    for cle in ("date_entree", "date_naissance"):
        if texte(cases[cle]):
            lue = lire_date(cases[cle])
            if lue is None:
                anomalie(cle, "date illisible")
            else:
                valeurs[cle] = lue

    entree = valeurs.get("date_entree")
    if entree:
        if entree > aujourd_hui:
            anomalie("date_entree", "date dans le futur")
            del valeurs["date_entree"]
        elif entree < ENTREE_AU_PLUS_TOT:
            anomalie("date_entree", "date avant 1960")
            del valeurs["date_entree"]

    naissance = valeurs.get("date_naissance")
    if naissance and not AGE_MIN <= age(naissance, aujourd_hui) <= AGE_MAX:
        anomalie("date_naissance", "âge hors de 14 à 80 ans")
        del valeurs["date_naissance"]
    # L'âge à la date d'entrée se contrôle dans la commande, avec les valeurs qui seront en base.

    responsable = texte(cases["responsable"])
    if responsable:
        if responsable == badge:
            anomalie("responsable", "l'agent lui-même")
        elif responsable in refs.inactifs:
            anomalie("responsable", "agent inactif")
        elif responsable not in refs.actifs:
            anomalie("responsable", "matricule inconnu")
        else:
            valeurs["responsable"] = responsable

    poste = texte(cases["poste"])
    if poste:
        if poste in refs.postes.get(refs.departement.get(badge), set()):
            valeurs["poste"] = poste
        else:
            anomalie("poste", "poste inconnu dans le département de l'agent")

    adresse = texte(cases["adresse"])
    if len(adresse) > LONGUEUR_ADRESSE:
        anomalie("adresse", f"trop long ({LONGUEUR_ADRESSE} caractères au plus)")
    elif adresse:
        valeurs["adresse"] = adresse

    situation = texte(cases["situation"])
    if situation:
        if situation in SITUATIONS:
            valeurs["situation"] = SITUATIONS[situation]
            valeurs["situation_jed"] = SITUATIONS_JED[situation]
        else:
            anomalie("situation", "valeur hors liste")

    enfants = texte(cases["enfants"])
    if enfants:
        if not (enfants.isascii() and enfants.isdecimal()):
            anomalie("enfants", "nombre entier attendu")
        elif int(enfants) > ENFANTS_MAX:
            anomalie("enfants", "hors de 0 à 30")
        else:
            valeurs["enfants"] = int(enfants)

    banque = {
        "bank_name": texte(cases["banque"]),
        "branch": texte(cases["agence"]),
        "account_number": texte(cases["compte"]),
        "any_other_code1": texte(cases["code_banque"]),
    }
    if any(len(v) > LONGUEUR_BANQUE for v in banque.values()):
        anomalie("banque", f"trop long ({LONGUEUR_BANQUE} caractères au plus)")
    elif any(banque.values()):
        if not banque["bank_name"] and banque["account_number"]:
            anomalie("banque", "numéro de compte sans nom de banque")
        elif banque["bank_name"] and not banque["account_number"]:
            anomalie("banque", "nom de banque sans numéro de compte")
        elif not banque["bank_name"]:
            anomalie("banque", "agence ou code sans banque ni numéro de compte")
        else:
            valeurs["banque"] = banque

    normaliser_socle({cle: ligne.get(colonne) for cle, colonne in COLONNES_SOCLE.items()}, refs, valeurs,
                     anomalie)
    return valeurs, anomalies


def normaliser_socle(cases, refs, valeurs, anomalie):
    """Colonnes du dossier JED : complète valeurs, signale par anomalie(champ, motif)."""
    matricule = texte(cases["matricule_registre"])
    if len(matricule) > LONGUEUR_NUMERO:
        anomalie("matricule_registre", f"trop long ({LONGUEUR_NUMERO} caractères au plus)")
    elif matricule:
        valeurs["matricule_registre"] = matricule

    for cle in ("ipres", "css"):
        numero = forme_numero(cases[cle])
        if len(numero) > LONGUEUR_NUMERO:
            anomalie(cle, f"trop long ({LONGUEUR_NUMERO} caractères au plus, espaces retirés)")
        elif numero:
            valeurs[cle] = numero

    type_piece, numero_piece = texte(cases["type_piece"]), texte(cases["numero_piece"])
    if type_piece or numero_piece:
        if not type_piece:
            anomalie("piece", "numéro sans type de pièce")
        elif not numero_piece:
            anomalie("piece", "type de pièce sans numéro")
        elif cle_liste(type_piece) not in refs.types_piece:
            anomalie("piece", "type de pièce hors liste")
        elif len(numero_piece) > LONGUEUR_PIECE:
            anomalie("piece", f"numéro trop long ({LONGUEUR_PIECE} caractères au plus)")
        else:
            valeurs["piece"] = {"type_piece": refs.types_piece[cle_liste(type_piece)], "numero_piece": numero_piece}

    nationalite = texte(cases["nationalite"])
    if len(nationalite) > LONGUEUR_NATIONALITE:
        anomalie("nationalite", f"trop long ({LONGUEUR_NATIONALITE} caractères au plus)")
    elif nationalite:
        valeurs["nationalite"] = nationalite

    categorie, echelon, cadre = texte(cases["categorie"]), texte(cases["echelon"]), texte(cases["cadre"])
    if not categorie:
        if echelon:
            anomalie("classification", "échelon sans catégorie")
        # « Cadre » seul n'est pas contrôlé : il n'y a pas de catégorie à comparer.
        return
    # Le code l'emporte sur le libellé, comme pour les échelons et les types de pièce.
    trouvees, par = refs.categories.get(cle_liste(categorie), []), "code"
    if not trouvees:
        trouvees, par = refs.categories_libelle.get(cle_liste(categorie), []), "libellé"
    if not trouvees:
        anomalie("classification", "catégorie absente de la table des catégories")
        return
    if len(trouvees) > 1:
        anomalie("classification", f"catégorie ambiguë (même {par} pour plusieurs catégories)")
        return
    ref = trouvees[0]
    if echelon and cle_liste(echelon) not in ref.echelons:
        anomalie("classification", "échelon absent de la catégorie")
        return
    if cadre:
        if cle_liste(cadre) not in OUI_NON:
            anomalie("classification", "« Cadre » : oui ou non attendu")
            return
        if OUI_NON[cle_liste(cadre)] != ref.cadre:
            anomalie("classification", "« Cadre » contraire au statut de la catégorie")
            return
    valeurs["classification"] = {"categorie": ref.pk, "echelon": ref.echelons.get(cle_liste(echelon))
                                 if echelon else None}


def lire_classeur(chemin):
    """Lignes de la feuille « Agents » : dictionnaires en-tête -> valeur brute."""
    import openpyxl

    classeur = openpyxl.load_workbook(chemin, read_only=True, data_only=True)
    if "Agents" not in classeur.sheetnames:
        raise ValueError("feuille « Agents » absente du classeur")
    lignes = classeur["Agents"].iter_rows(values_only=True)
    entetes = [texte(valeur) for valeur in next(lignes, [])]
    remplis = [e for e in entetes if e]
    doubles = sorted({e for e in remplis if remplis.count(e) > 1})
    if doubles:
        raise ValueError("colonnes en double dans la feuille « Agents » : " + ", ".join(doubles))
    absentes = [c for c in [CLE, *COLONNES.values(), *COLONNES_SOCLE.values()] if c not in entetes]
    if absentes:
        raise ValueError("colonnes absentes ou renommées dans la feuille « Agents » : " + ", ".join(absentes))
    resultat = []
    for rang, valeurs in enumerate(lignes, start=2):
        if not any(texte(v) for v in valeurs):
            continue
        ligne = dict(zip(entetes, valeurs))
        ligne[RANG] = rang
        resultat.append(ligne)
    classeur.close()
    return resultat


def lire_registre_naissances(texte_registre):
    """Dates de naissance de la section 7 du fichier de reprise du registre."""
    lignes = lire_section(texte_registre, "7")
    if lignes and not {"Badge ID", "Date de naissance"} <= set(lignes[0]):
        raise ValueError("section 7 du registre sans colonne « Badge ID » ou « Date de naissance »")
    return [
        {CLE: ligne["Badge ID"], COLONNES["date_naissance"]: ligne["Date de naissance"]}
        for ligne in lignes
    ]
