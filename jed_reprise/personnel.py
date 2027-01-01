"""
Contrôles purs de l'import complet du personnel (procédure : docs/procedures/import-du-personnel.md ;
plan : docs/lots/L2/plan-import-personnel.md).

Aucune dépendance à la base : ces fonctions se testent seules. Le fichier fait foi :
une case vide donne une valeur vide (qui effacera la valeur de Horilla), pas une
absence. Anomalies et signalements sont des triplets (désignation, champ, motif) :
jamais de nom, jamais de valeur.
"""

import re
from collections import Counter
from dataclasses import dataclass, field

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from jed_reprise.complements import (
    AGE_MAX,
    AGE_MIN,
    COLONNES_SOCLE,
    ENFANTS_MAX,
    ENTREE_AU_PLUS_TOT,
    LONGUEUR_ADRESSE,
    LONGUEUR_BANQUE,
    OUI_NON,
    RANG,
    SITUATIONS,
    SITUATIONS_JED,
    age,
    cle_liste,
    forme_numero,
    lire_date,
    normaliser_socle,
    texte,
)

CLE = "Matricule"

FEUILLES = {
    "Agents": [
        "Matricule", "Prénom", "Nom", "Genre", "Courriel professionnel", "Téléphone", "Date de naissance",
        "Adresse", "Situation matrimoniale", "Nombre d'enfants", "Département", "Poste",
        "Responsable (matricule)", "Type d'emploi", "Site", "Date d'entrée", "Banque", "Agence",
        "Numéro de compte (RIB)", "Code banque", "Remarques des RH",
    ],
    "Dossier JED": [
        "Matricule", *COLONNES_SOCLE.values(), "Enfants à charge", "Conjoint sans revenu (oui/non)",
        "Résident fiscal (oui/non)", "Justificatifs reçus le", "Remarques des RH",
    ],
    "Contrats": [
        "Matricule", "Type de contrat", "Début", "Fin", "Fin de la période d'essai", "Déposé à l'inspection le",
        "Remarques des RH",
    ],
}

GENRES = {"femme": "female", "homme": "male", "autre": "other"}
# Types de contrat dont le statut attend la réponse des RH (décision du 1er janvier 2027) :
# lus et contrôlés, jamais importés. Ils l'emportent sur la liste des types.
EN_ATTENTE = {"prestation": "Prestation", "vacation": "Vacation"}
CODE_CDI = "CDI"  # code de la liste des types (data/parametres/socle-types-contrat.csv)
MATRICULE_LISIBLE = re.compile(r"^[A-Za-z0-9_.-]{1,30}$")
LONGUEUR_NOM = 200
LONGUEUR_SITE = 50


@dataclass
class ReferencesPersonnel:
    postes: dict = field(default_factory=dict)  # département -> intitulés des postes
    types_emploi: set = field(default_factory=set)
    types_contrat: dict = field(default_factory=dict)  # code ou libellé en minuscules -> (code, durée limitée)
    types_piece: dict = field(default_factory=dict)  # code ou libellé en minuscules -> code
    categories: dict = field(default_factory=dict)  # code en minuscules -> [CategorieRef]
    categories_libelle: dict = field(default_factory=dict)  # libellé en minuscules -> [CategorieRef]


@dataclass
class AgentDuFichier:
    agent: dict
    dossier: dict | None = None
    contrats: list = field(default_factory=list)  # contrats importables, triés par date de début
    en_attente: int = 0  # lignes Prestation / Vacation


def designation(badge, feuille, rang):
    """Le matricule s'il a une forme de matricule ; sinon la ligne (la case peut contenir un nom)."""
    if badge and MATRICULE_LISIBLE.match(badge):
        return badge
    return f"{feuille} ligne {rang}"


# --- lecture ------------------------------------------------------------------


def lire_classeur_personnel(chemin):
    """{feuille: [lignes]} ; chaque ligne est un dictionnaire en-tête -> valeur brute, avec son rang."""
    import openpyxl

    classeur = openpyxl.load_workbook(chemin, read_only=True, data_only=True)
    try:
        absentes = [f for f in FEUILLES if f not in classeur.sheetnames]
        if absentes:
            raise ValueError("feuille(s) absente(s) du classeur : " + ", ".join(absentes))
        resultat = {}
        for feuille, attendues in FEUILLES.items():
            lignes = classeur[feuille].iter_rows(values_only=True)
            entetes = [texte(v) for v in next(lignes, [])]
            remplis = [e for e in entetes if e]
            doubles = sorted({e for e in remplis if remplis.count(e) > 1})
            if doubles:
                raise ValueError(f"colonnes en double dans la feuille « {feuille} » : " + ", ".join(doubles))
            manquantes = [c for c in attendues if c not in entetes]
            if manquantes:
                raise ValueError(f"colonnes absentes ou renommées dans la feuille « {feuille} » : "
                                 + ", ".join(manquantes))
            resultat[feuille] = []
            for rang, valeurs in enumerate(lignes, start=2):
                if not any(texte(v) for v in valeurs):
                    continue
                ligne = dict(zip(entetes, valeurs))
                ligne[RANG] = rang
                resultat[feuille].append(ligne)
        return resultat
    finally:
        classeur.close()


# --- normalisation d'une ligne ------------------------------------------------


def _date(cases, colonne, champ, anomalie, obligatoire=False):
    valeur = texte(cases.get(colonne))
    if not valeur:
        if obligatoire:
            anomalie(champ, "obligatoire")
        return None
    lue = lire_date(cases.get(colonne))
    if lue is None:
        anomalie(champ, "date illisible")
    return lue


def normaliser_agent(ligne, refs, aujourd_hui, anomalie, signalement):
    """Valeurs de la feuille « Agents » ; toutes les clés sont présentes (case vide = valeur vide)."""
    v = {}

    def obligatoire(colonne, champ):
        valeur = texte(ligne.get(colonne))
        if not valeur:
            anomalie(champ, "obligatoire")
        return valeur

    for colonne, champ in (("Prénom", "prenom"), ("Nom", "nom")):
        valeur = obligatoire(colonne, champ)
        if len(valeur) > LONGUEUR_NOM:
            anomalie(champ, f"trop long ({LONGUEUR_NOM} caractères au plus)")
        v[champ] = valeur

    genre = obligatoire("Genre", "genre")
    v["genre"] = GENRES.get(cle_liste(genre))
    if genre and v["genre"] is None:
        anomalie("genre", "valeur hors liste (Femme, Homme, Autre)")

    courriel = obligatoire("Courriel professionnel", "courriel")
    if courriel:
        try:
            validate_email(courriel)
        except ValidationError:
            anomalie("courriel", "adresse invalide")
    v["courriel"] = courriel
    v["telephone"] = obligatoire("Téléphone", "telephone")

    naissance = _date(ligne, "Date de naissance", "date_naissance", anomalie, obligatoire=True)
    if naissance and not AGE_MIN <= age(naissance, aujourd_hui) <= AGE_MAX:
        anomalie("date_naissance", f"âge hors de {AGE_MIN} à {AGE_MAX} ans")
    v["date_naissance"] = naissance

    adresse = texte(ligne.get("Adresse"))
    if len(adresse) > LONGUEUR_ADRESSE:
        anomalie("adresse", f"trop long ({LONGUEUR_ADRESSE} caractères au plus)")
    v["adresse"] = adresse

    situation = obligatoire("Situation matrimoniale", "situation")
    v["situation"] = SITUATIONS.get(situation)
    v["situation_jed"] = SITUATIONS_JED.get(situation)
    if situation and v["situation"] is None:
        anomalie("situation", "valeur hors liste")

    enfants = texte(ligne.get("Nombre d'enfants"))
    v["enfants"] = None
    if enfants:
        if not (enfants.isascii() and enfants.isdecimal()) or int(enfants) > ENFANTS_MAX:
            anomalie("enfants", f"nombre entier de 0 à {ENFANTS_MAX} attendu")
        else:
            v["enfants"] = int(enfants)

    departement = obligatoire("Département", "departement")
    poste = obligatoire("Poste", "poste")
    if departement and departement not in refs.postes:
        anomalie("departement", "département inconnu")
    elif poste and poste not in refs.postes.get(departement, set()):
        anomalie("poste", "poste inconnu dans ce département")
    v["departement"], v["poste"] = departement, poste

    responsable = texte(ligne.get("Responsable (matricule)"))
    v["responsable"] = responsable or None
    if not responsable:
        signalement("responsable", "sans responsable")

    type_emploi = obligatoire("Type d'emploi", "type_emploi")
    if type_emploi and type_emploi not in refs.types_emploi:
        anomalie("type_emploi", "type d'emploi inconnu")
    v["type_emploi"] = type_emploi

    site = texte(ligne.get("Site"))
    if len(site) > LONGUEUR_SITE:
        anomalie("site", f"trop long ({LONGUEUR_SITE} caractères au plus)")
    v["site"] = site

    entree = _date(ligne, "Date d'entrée", "date_entree", anomalie, obligatoire=True)
    if entree and entree > aujourd_hui:
        anomalie("date_entree", "date dans le futur")
    elif entree and entree < ENTREE_AU_PLUS_TOT:
        anomalie("date_entree", "date avant 1960")
    elif entree and naissance and age(naissance, entree) < AGE_MIN:
        anomalie("date_entree", f"moins de {AGE_MIN} ans à la date d'entrée")
    v["date_entree"] = entree

    banque = {
        "bank_name": texte(ligne.get("Banque")),
        "branch": texte(ligne.get("Agence")),
        "account_number": texte(ligne.get("Numéro de compte (RIB)")),
        "any_other_code1": texte(ligne.get("Code banque")),
    }
    v["banque"] = None
    if any(len(x) > LONGUEUR_BANQUE for x in banque.values()):
        anomalie("banque", f"trop long ({LONGUEUR_BANQUE} caractères au plus)")
    elif any(banque.values()):
        if not banque["bank_name"] or not banque["account_number"]:
            anomalie("banque", "nom de banque et numéro de compte attendus ensemble")
        else:
            v["banque"] = banque
    return v


def normaliser_dossier(ligne, refs, aujourd_hui, anomalie, signalement):
    """Valeurs de la feuille « Dossier JED » ; toutes les clés importées sont présentes."""
    v = {}
    normaliser_socle({cle: ligne.get(colonne) for cle, colonne in COLONNES_SOCLE.items()}, refs, v, anomalie)
    v.setdefault("matricule_registre", None)
    v.setdefault("ipres", None)
    v.setdefault("css", None)
    v.setdefault("piece", None)
    v.setdefault("nationalite", "")
    v.setdefault("classification", None)

    enfants = texte(ligne.get("Enfants à charge"))
    if enfants:
        if not (enfants.isascii() and enfants.isdecimal()) or int(enfants) > ENFANTS_MAX:
            anomalie("enfants_a_charge", f"nombre entier de 0 à {ENFANTS_MAX} attendu")
        else:
            # Décision du 1er janvier 2027 : lue et contrôlée, pas importée tant que la définition manque.
            signalement("enfants_a_charge", "colonne lue, non importée (définition de l'enfant à charge en attente)")

    for colonne, champ, defaut in (("Conjoint sans revenu (oui/non)", "conjoint_sans_revenu", False),
                                   ("Résident fiscal (oui/non)", "resident", True)):
        valeur = cle_liste(ligne.get(colonne))
        if not valeur:
            v[champ] = defaut  # case vide : valeur par défaut du dossier
        elif valeur in OUI_NON:
            v[champ] = OUI_NON[valeur]
        else:
            anomalie(champ, "oui ou non attendu")

    recus = _date(ligne, "Justificatifs reçus le", "justificatifs_le", anomalie)
    if recus and recus > aujourd_hui:
        anomalie("justificatifs_le", "date dans le futur")
    v["justificatifs_le"] = recus
    return v


def normaliser_contrat(ligne, refs, aujourd_hui, anomalie):
    """Un contrat : dict, ou None si la ligne est refusée. Les anomalies portent sur le champ « contrats »."""
    def refus(motif):
        anomalie("contrats", f"ligne {ligne.get(RANG)} : {motif}")

    saisi = cle_liste(ligne.get("Type de contrat"))
    c = {"rang": ligne.get(RANG), "en_attente": EN_ATTENTE.get(saisi), "type": None, "duree_limitee": False}
    if not saisi:
        refus("type de contrat obligatoire")
        return None
    if c["en_attente"] is None:
        if saisi not in refs.types_contrat:
            refus("type de contrat hors liste")
            return None
        c["type"], c["duree_limitee"] = refs.types_contrat[saisi]

    erreurs = []
    dates = {}
    # Début exigé pour un contrat importé ; une ligne en attente (non importée) peut ne pas l'avoir encore.
    for colonne, cle, exigee in (("Début", "debut", c["en_attente"] is None), ("Fin", "fin", False),
                                 ("Fin de la période d'essai", "fin_essai", False),
                                 ("Déposé à l'inspection le", "depose_le", False)):
        valeur = texte(ligne.get(colonne))
        if not valeur:
            if exigee:
                erreurs.append("début obligatoire")
            dates[cle] = None
            continue
        dates[cle] = lire_date(ligne.get(colonne))
        if dates[cle] is None:
            erreurs.append(f"{colonne.lower()} : date illisible")
    c.update(dates)
    debut, fin = c["debut"], c["fin"]
    if debut and fin and fin < debut:
        erreurs.append("fin avant le début")
    if c["duree_limitee"] and not fin and not erreurs:
        erreurs.append("contrat à durée déterminée sans fin")
    if c["type"] == CODE_CDI and fin:
        erreurs.append("CDI avec une date de fin")
    if c["fin_essai"] and debut and (c["fin_essai"] < debut or (fin and c["fin_essai"] > fin)):
        erreurs.append("fin de la période d'essai hors du contrat")
    if c["depose_le"] and c["depose_le"] > aujourd_hui:
        erreurs.append("dépôt à l'inspection dans le futur")
    for motif in erreurs:
        refus(motif)
    return None if erreurs else c


# --- contrôles de tout le fichier ---------------------------------------------


def controler_fichier(feuilles, refs, aujourd_hui):
    """Rend (plan, anomalies, signalements). plan : {matricule: AgentDuFichier}."""
    anomalies, signalements = [], []

    def par_matricule(feuille):
        lignes = feuilles.get(feuille, [])
        compte = Counter(texte(l.get(CLE)) for l in lignes)
        groupes, signales = {}, set()
        for ligne in lignes:
            badge = texte(ligne.get(CLE))
            if not badge:
                anomalies.append((designation("", feuille, ligne.get(RANG)), "matricule", "vide"))
                continue
            if not MATRICULE_LISIBLE.match(badge):
                # La case peut contenir un nom (colonne décalée) : la ligne est écartée et désignée par son rang.
                anomalies.append((designation("", feuille, ligne.get(RANG)), "matricule",
                                  "forme invalide (lettres, chiffres, « - », « _ », « . » ; 30 caractères au plus)"))
                continue
            if feuille != "Contrats" and compte[badge] > 1:
                # Signalé une fois ; la première ligne est contrôlée, les suivantes écartées.
                if badge in signales:
                    continue
                anomalies.append((designation(badge, feuille, ligne.get(RANG)), "matricule",
                                  f"en double dans la feuille « {feuille} »"))
                signales.add(badge)
            groupes.setdefault(badge, []).append(ligne)
        return groupes, signales

    agents, _doubles = par_matricule("Agents")
    dossiers, _d = par_matricule("Dossier JED")
    contrats, _c = par_matricule("Contrats")
    connus = set(agents)
    for feuille, groupes in (("Dossier JED", dossiers), ("Contrats", contrats)):
        for badge, lignes in groupes.items():
            if badge not in connus:
                anomalies.append((designation(badge, feuille, lignes[0].get(RANG)), "matricule",
                                  "absent de la feuille « Agents »"))

    plan = {}
    for badge, (ligne,) in agents.items():
        nom = designation(badge, "Agents", ligne.get(RANG))

        def anomalie(champ, motif, nom=nom):
            anomalies.append((nom, champ, motif))

        def signalement(champ, motif, nom=nom):
            signalements.append((nom, champ, motif))

        entree = AgentDuFichier(agent=normaliser_agent(ligne, refs, aujourd_hui, anomalie, signalement))
        if badge in dossiers:
            entree.dossier = normaliser_dossier(dossiers[badge][0], refs, aujourd_hui, anomalie, signalement)
        else:
            anomalie("dossier", "ligne absente de la feuille « Dossier JED »")

        lus = [normaliser_contrat(l, refs, aujourd_hui, anomalie) for l in contrats.get(badge, [])]
        entree.en_attente = sum(1 for c in lus if c and c["en_attente"])
        importables = sorted((c for c in lus if c and not c["en_attente"]), key=lambda c: c["debut"])
        entree.contrats = importables
        if not contrats.get(badge):
            anomalie("contrats", "aucun contrat")
        elif not importables and entree.en_attente and None not in lus:
            signalement("contrats", "contrat en attente de décision des RH (Prestation ou Vacation) : non importé")
        for precedent, suivant in zip(importables, importables[1:]):
            if precedent["fin"] is None:
                anomalie("contrats", f"ligne {precedent['rang']} : contrat antérieur sans fin")
            elif suivant["debut"] <= precedent["fin"]:
                anomalie("contrats", f"lignes {precedent['rang']} et {suivant['rang']} : contrats qui se chevauchent")
            if precedent["debut"] > aujourd_hui:
                anomalie("contrats", f"ligne {precedent['rang']} : contrat antérieur qui commence dans le futur")
        if importables and importables[-1]["debut"] > aujourd_hui:
            # Décision du 1er janvier 2027 : enregistré en brouillon, le contrat en cours le reste.
            signalement("contrats", f"ligne {importables[-1]['rang']} : contrat qui commence dans le futur, "
                                    "enregistré en brouillon")
        if importables:
            date_entree = entree.agent["date_entree"]
            if date_entree and importables[0]["debut"] != date_entree:
                signalement("date_entree", "début du premier contrat différent de la date d'entrée")
            dernier = importables[-1]
            if dernier["fin"] and dernier["fin"] < aujourd_hui:
                signalement("contrats", "dernier contrat échu")
        plan[badge] = entree

    # Doublons entre agents du fichier : le second est signalé.
    for champ, lire in (
        ("courriel", lambda e: e.agent["courriel"].lower() or None),
        ("banque", lambda e: forme_numero(e.agent["banque"]["account_number"]) if e.agent["banque"] else None),
        ("matricule_registre", lambda e: e.dossier and e.dossier["matricule_registre"]),
        ("ipres", lambda e: e.dossier and e.dossier["ipres"]),
        ("css", lambda e: e.dossier and e.dossier["css"]),
    ):
        vus = set()
        for badge, entree in plan.items():
            valeur = lire(entree)
            if not valeur:
                continue
            if valeur in vus:
                anomalies.append((badge, champ, "en double dans le fichier"))
            vus.add(valeur)

    # Responsables : dans le fichier (un agent absent sera désactivé), pas soi-même, pas de cycle.
    chef = {b: e.agent["responsable"] for b, e in plan.items()}
    for badge, responsable in chef.items():
        if responsable is None:
            continue
        if responsable == badge:
            anomalies.append((badge, "responsable", "l'agent lui-même"))
        elif responsable not in plan:
            anomalies.append((badge, "responsable", "absent de la feuille « Agents »"))
        else:
            courant, etapes = chef.get(responsable), 0
            while courant and etapes <= len(chef):
                if courant == badge:
                    anomalies.append((badge, "responsable", "cycle de responsables"))
                    break
                courant, etapes = chef.get(courant), etapes + 1
    return plan, anomalies, signalements
