"""
Complète les dossiers des agents existants à partir du classeur rempli par les RH,
ou des dates de naissance du registre (--registre). Plans :
docs/lots/L2/plan-reprise-complements.md, et docs/lots/L2/plan-reprise-socle.md pour
les champs du dossier JED (jed_socle).

    python manage.py jed_reprise_complements ../donnees-jed/completude.xlsx --simuler \
        --settings=jed_config.settings

Une case vide ne change rien ; une donnée absente est complétée ; une valeur
différente n'est pas écrasée (écart), sauf champ cité par --remplacer. Une
anomalie annule tout l'import réel. La sortie ne cite que des matricules,
des champs et des totaux : aucun nom, aucune valeur.
"""

import contextlib
from collections import Counter
from datetime import date
from pathlib import Path

from django.apps import apps
from django.core.exceptions import MultipleObjectsReturned, ObjectDoesNotExist, ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, transaction
from django.db.models.signals import post_save

from base.models import JobPosition
from employee.models import Employee, EmployeeBankDetails, EmployeeWorkInformation
from jed_fiches_poste.models import tout
from jed_reprise.complements import (
    CHAMPS,
    CHAMPS_SOCLE,
    CLE,
    RANG,
    CategorieRef,
    References,
    cle_liste,
    forme_numero,
    age,
    designation,
    lire_classeur,
    lire_registre_naissances,
    normaliser,
    texte,
)
from jed_reprise.lecture import FichierRepriseInvalide
from jed_reprise.management.commands.jed_reprise_employes import contrats_existants
from jed_socle import regles
from jed_socle.models import Categorie, DossierSocle, TypePiece

CHAMPS_BANQUE = ("bank_name", "branch", "account_number", "any_other_code1")
AGE_MIN_A_L_ENTREE = 14


@contextlib.contextmanager
def sans_contrat_automatique():
    """
    Horilla (payroll/signals.py) crée un contrat à salaire 0 quand on enregistre la
    situation d'un agent sans contrat ; Contract.save recopie alors ce salaire dans
    la situation et laisse des lignes d'historique. Pendant l'import, et dans ce seul
    processus, ce récepteur est débranché ; le cœur de Horilla n'est pas modifié.
    """
    if not apps.is_installed("payroll"):
        yield
        return
    from payroll.signals import employeeworkinformation_post_save as recepteur

    debranche = post_save.disconnect(recepteur, sender=EmployeeWorkInformation)
    try:
        yield
    finally:
        if debranche:
            post_save.connect(recepteur, sender=EmployeeWorkInformation)


def contrats_apparus(badges, contrats_avant):
    if not apps.is_installed("payroll"):
        return 0
    from payroll.models.models import Contract

    return (
        Contract.objects.entire().filter(employee_id__badge_id__in=badges).exclude(pk__in=contrats_avant).count()
    )


def forme(numero):
    """Numéro de compte comparé sans espaces ni casse."""
    return "".join((numero or "").split()).upper()


class RefusDossier(Exception):
    """Refus de DossierSocle.full_clean, distingué d'un refus des modèles de Horilla."""

    def __init__(self, erreur):
        super().__init__()
        self.erreur = erreur


class Annulation(Exception):
    """Lève pour annuler la transaction de l'essai à blanc."""


def references():
    agents = tout(Employee).select_related("employee_work_info__department_id")
    actifs, inactifs, departement = set(), set(), {}
    for agent in agents:
        (actifs if agent.is_active else inactifs).add(agent.badge_id)
        info = getattr(agent, "employee_work_info", None)
        dep = getattr(getattr(info, "department_id", None), "department", None)
        if dep:
            departement[agent.badge_id] = dep
    postes = {}
    for poste in tout(JobPosition).select_related("department_id"):
        if poste.department_id:
            postes.setdefault(poste.department_id.department, set()).add(poste.job_position)
    types_piece = {}
    for piece in TypePiece.objects.filter(actif=True):
        types_piece[cle_liste(piece.code)] = piece.code
        types_piece.setdefault(cle_liste(piece.libelle), piece.code)
    categories, categories_libelle = {}, {}
    for categorie in Categorie.objects.filter(actif=True).prefetch_related("echelons"):
        echelons = {}
        for echelon in categorie.echelons.all():
            if echelon.actif:
                echelons[cle_liste(echelon.code)] = echelon.pk
                echelons.setdefault(cle_liste(echelon.libelle), echelon.pk)
        ref = CategorieRef(pk=categorie.pk, cadre=categorie.cadre, echelons=echelons)
        categories.setdefault(cle_liste(categorie.code), []).append(ref)
        categories_libelle.setdefault(cle_liste(categorie.libelle), []).append(ref)
    return References(actifs=actifs, inactifs=inactifs - actifs, departement=departement, postes=postes,
                      types_piece=types_piece, categories=categories, categories_libelle=categories_libelle)


def liste_de_champs(valeur):
    if not valeur:
        return []
    champs = [c.strip() for c in valeur.split(",") if c.strip()]
    inconnus = [c for c in champs if c not in CHAMPS]
    if inconnus:
        raise CommandError(f"Champs inconnus : {', '.join(inconnus)}. Champs admis : {', '.join(CHAMPS)}.")
    return champs


# Une colonne qui alimente deux champs : son anomalie concerne l'un et l'autre.
CHAMPS_D_UNE_COLONNE = {"situation": {"situation", "situation_jed"}}


def concerne(champ, champs):
    if champ not in CHAMPS:
        return True
    return bool(CHAMPS_D_UNE_COLONNE.get(champ, {champ}) & set(champs))


class Command(BaseCommand):
    help = "Complète les dossiers du personnel à partir du classeur des RH (ou des naissances du registre)."

    def add_arguments(self, parser):
        parser.add_argument("source", help="Classeur .xlsx rempli, ou fichier de reprise .md avec --registre.")
        parser.add_argument("--registre", action="store_true",
                            help="La source est le fichier de reprise du registre : dates de naissance seulement.")
        parser.add_argument("--simuler", action="store_true", help="Essai à blanc : contrôles et totaux, rien n'est écrit.")
        parser.add_argument("--champs", help=f"Limiter à ces champs, séparés par des virgules ({', '.join(CHAMPS)}).")
        parser.add_argument("--remplacer", help="Champs dont les écarts sont écrasés (décision du chef de projet).")

    def handle(self, *args, **options):
        source = Path(options["source"])
        champs = liste_de_champs(options["champs"]) or list(CHAMPS)
        remplacer = set(liste_de_champs(options["remplacer"]))
        try:
            if options["registre"]:
                lignes = lire_registre_naissances(source.read_text(encoding="utf-8"))
                for rang, ligne in enumerate(lignes, start=1):
                    ligne[RANG] = rang
                champs = ["date_naissance"]
            else:
                lignes = lire_classeur(source)
        except (OSError, ValueError, FichierRepriseInvalide) as erreur:
            raise CommandError(f"Source illisible : {erreur}") from None

        refs = references()
        anomalies = []
        self.non_bloquantes = []
        a_traiter = self.controler(lignes, refs, champs, remplacer, anomalies)

        bilan = {c: Counter() for c in champs}
        ecarts = []
        self.ecrits = []
        contrats_avant = contrats_existants()
        try:
            with transaction.atomic(), sans_contrat_automatique():
                for badge, valeurs in a_traiter.items():
                    if valeurs:
                        self.appliquer(badge, valeurs, remplacer, bilan, ecarts, anomalies)
                # Filet de sécurité : aucun contrat ne doit être apparu. S'il y en a un, il vient
                # d'une saisie dans l'interface pendant l'import : on ne le supprime pas, on annule.
                if contrats_apparus(list(a_traiter), contrats_avant):
                    anomalies.append(("(import)", "contrats", "contrat de paie apparu pendant l'import"))
                self.relire()
                if options["simuler"] or anomalies:
                    raise Annulation
        except Annulation:
            pass

        self.rapport(options, len(lignes), champs, bilan, ecarts, anomalies)
        if anomalies and not options["simuler"]:
            raise CommandError(
                f"Import annulé : {len(anomalies)} anomalie(s), rien n'a été écrit. Premières : "
                + "; ".join(f"{b} {c} : {m}" for b, c, m in anomalies[:10])
            )

    # --- contrôles qui demandent la base ou tout le fichier ---------------------

    def controler(self, lignes, refs, champs, remplacer, anomalies):
        aujourd_hui = date.today()
        compte_badges = Counter(texte(l.get(CLE)) for l in lignes)
        a_traiter = {}
        for ligne in lignes:
            badge = texte(ligne.get(CLE))
            if compte_badges[badge] > 1:
                if badge not in a_traiter:
                    anomalies.append((designation(badge, refs, ligne.get(RANG)), "matricule", "en double"))
                    a_traiter[badge] = None
                continue
            valeurs, defauts = normaliser(ligne, refs, aujourd_hui)
            # Une anomalie sur un champ écarté par --champs ne bloque pas (décision du 1er janvier 2027 :
            # importer le reste sans la classification tant que la convention manque). Celles qui
            # portent sur la ligne elle-même (matricule) bloquent toujours.
            for defaut in defauts:
                (anomalies if concerne(defaut[1], champs) else self.non_bloquantes).append(defaut)
            a_traiter[badge] = {c: v for c, v in valeurs.items() if c in champs}

        infos = {
            i.employee_id.badge_id: i
            for i in tout(EmployeeWorkInformation).select_related("employee_id", "reporting_manager_id")
            if i.employee_id_id
        }
        naissances = dict(tout(Employee).values_list("badge_id", "dob"))

        def apres_import(champ, valeur_fichier, valeur_base):
            """La valeur qui sera en base après l'import : celle du fichier si elle s'écrit."""
            if valeur_fichier is not None and (valeur_base is None or champ in remplacer):
                return valeur_fichier
            return valeur_base

        # Naissance et entrée telles qu'elles seront en base après l'import.
        deja_signale = {(b, c) for b, c, _m in anomalies}
        for badge, valeurs in a_traiter.items():
            if not valeurs or not ({"date_naissance", "date_entree"} & set(valeurs)):
                continue
            naissance = apres_import("date_naissance", valeurs.get("date_naissance"), naissances.get(badge))
            entree = apres_import("date_entree", valeurs.get("date_entree"),
                                  getattr(infos.get(badge), "date_joining", None))
            if naissance and entree and age(naissance, entree) < AGE_MIN_A_L_ENTREE:
                naissance_change = naissance != naissances.get(badge)
                entree_change = entree != getattr(infos.get(badge), "date_joining", None)
                if naissance_change:
                    champ, motif = "date_naissance", "moins de 14 ans à la date d'entrée"
                elif entree_change:
                    champ, motif = "date_entree", "moins de 14 ans à la date d'entrée"
                else:
                    champ, motif = "date_entree", "naissance et entrée déjà incohérentes dans Horilla"
                if (badge, champ) not in deja_signale:
                    anomalies.append((badge, champ, motif))

        # Numéros de compte : uniques dans le fichier et dans Horilla.
        comptes = Counter(
            forme(v["banque"]["account_number"]) for v in a_traiter.values() if v and "banque" in v
        )
        deja = {
            forme(b.account_number): b.employee_id.badge_id
            for b in tout(EmployeeBankDetails).select_related("employee_id") if b.account_number and b.employee_id_id
        }
        vus = set()
        for badge, valeurs in a_traiter.items():
            if not valeurs or "banque" not in valeurs:
                continue
            numero = forme(valeurs["banque"]["account_number"])
            if deja.get(numero) not in (None, badge):
                anomalies.append((badge, "banque", "numéro de compte déjà enregistré pour un autre agent"))
            elif comptes[numero] > 1:
                if numero in vus:
                    anomalies.append((badge, "banque", "numéro de compte en double dans le fichier"))
                vus.add(numero)

        # Numéros du dossier JED : uniques dans le fichier et parmi les dossiers des autres agents.
        badge_de = dict(tout(Employee).values_list("pk", "badge_id"))
        for champ, attribut, normer in (("matricule_registre", "matricule_registre", str),
                                        ("ipres", "numero_ipres", forme_numero),
                                        ("css", "numero_css", forme_numero)):
            pris = {
                normer(valeur): badge_de.get(employe)
                for employe, valeur in DossierSocle.objects.exclude(**{f"{attribut}__isnull": True})
                .values_list("employe_id", attribut)
            }
            dans_fichier = Counter(v[champ] for v in a_traiter.values() if v and champ in v)
            for badge, valeurs in a_traiter.items():
                if not valeurs or champ not in valeurs:
                    continue
                if pris.get(valeurs[champ]) not in (None, badge):
                    anomalies.append((badge, champ, "déjà enregistré pour un autre agent"))
                elif dans_fichier[valeurs[champ]] > 1:
                    anomalies.append((badge, champ, "en double dans le fichier"))

        # Responsables : pas de cycle une fois le fichier appliqué.
        chef = {b: getattr(i.reporting_manager_id, "badge_id", None) for b, i in infos.items()}
        for badge, valeurs in a_traiter.items():
            if valeurs and "responsable" in valeurs and (not chef.get(badge) or "responsable" in remplacer):
                chef[badge] = valeurs["responsable"]
        for badge, valeurs in a_traiter.items():
            if not valeurs or "responsable" not in valeurs:
                continue
            courant, etapes = chef.get(badge), 0
            while courant and etapes <= len(chef):
                if courant == badge:
                    anomalies.append((badge, "responsable", "cycle de responsables"))
                    break
                courant, etapes = chef.get(courant), etapes + 1
        return a_traiter

    # --- écriture ---------------------------------------------------------------

    def appliquer(self, badge, valeurs, remplacer, bilan, ecarts, anomalies):
        # Le bilan et la liste des écritures ne valent que si l'enregistrement réussit.
        ecrits, nb_ecarts = len(self.ecrits), len(ecarts)
        avant = {champ: Counter(compte) for champ, compte in bilan.items()}
        try:
            with transaction.atomic():
                self._appliquer(badge, valeurs, remplacer, bilan, ecarts)
            return
        except RefusDossier as refus:
            champs = ", ".join(sorted(getattr(refus.erreur, "message_dict", {}) or ["?"]))
            anomalies.append((badge, "enregistrement", f"dossier JED refusé à l'enregistrement (champs : {champs})"))
        except ValidationError as erreur:
            champs = ", ".join(sorted(getattr(erreur, "message_dict", {}) or ["?"]))
            anomalies.append((badge, "enregistrement", f"refusé par Horilla (champs : {champs})"))
        except DatabaseError as erreur:
            anomalies.append((badge, "enregistrement", f"refusé par la base ({type(erreur).__name__})"))
        except (ObjectDoesNotExist, MultipleObjectsReturned) as erreur:
            anomalies.append((badge, "enregistrement", f"référence introuvable ou ambiguë ({type(erreur).__name__})"))
        del self.ecrits[ecrits:]
        del ecarts[nb_ecarts:]
        for champ, compte in avant.items():
            bilan[champ] = compte

    def _appliquer(self, badge, valeurs, remplacer, bilan, ecarts):
        agent = tout(Employee).get(badge_id=badge)
        info = tout(EmployeeWorkInformation).filter(employee_id=agent).first()
        agent_modifie = info_modifiee = False

        def decider(champ, actuelle, nouvelle, absente=None):
            """Rend vrai s'il faut écrire ; tient le bilan."""
            vide = actuelle in (None, "") if absente is None else absente
            if vide:
                bilan[champ]["complété(s)"] += 1
                self.ecrits.append((badge, champ, nouvelle))
                return True
            if actuelle == nouvelle:
                bilan[champ]["inchangé(s)"] += 1
                return False
            if champ in remplacer:
                bilan[champ]["remplacé(s)"] += 1
                self.ecrits.append((badge, champ, nouvelle))
                return True
            bilan[champ]["écart(s)"] += 1
            ecarts.append((badge, champ))
            return False

        besoin_info = {"date_entree", "responsable", "poste"} & set(valeurs)
        if besoin_info and info is None:
            info = EmployeeWorkInformation(employee_id=agent)

        if "date_entree" in valeurs and decider("date_entree", info.date_joining, valeurs["date_entree"]):
            info.date_joining = valeurs["date_entree"]
            info_modifiee = True
        if "responsable" in valeurs:
            actuel = info.reporting_manager_id.badge_id if info.reporting_manager_id_id else None
            if decider("responsable", actuel, valeurs["responsable"]):
                info.reporting_manager_id = tout(Employee).get(badge_id=valeurs["responsable"])
                info_modifiee = True
        if "poste" in valeurs:
            cible = tout(JobPosition).get(job_position=valeurs["poste"], department_id=info.department_id)
            # Comparé par identifiant : même intitulé dans un autre département = autre poste.
            if decider("poste", info.job_position_id_id, cible.pk):
                info.job_position_id = cible
                # Un rôle rattaché à un autre poste n'a plus de sens.
                if info.job_role_id_id and info.job_role_id.job_position_id_id != cible.pk:
                    info.job_role_id = None
                info_modifiee = True
        if "date_naissance" in valeurs and decider("date_naissance", agent.dob, valeurs["date_naissance"]):
            agent.dob = valeurs["date_naissance"]
            agent_modifie = True
        if "adresse" in valeurs and decider("adresse", agent.address, valeurs["adresse"]):
            agent.address = valeurs["adresse"]
            agent_modifie = True
        if "situation" in valeurs:
            # « single » vient de la valeur par défaut de Horilla : jamais saisi à la reprise, donc absent.
            absente = agent.marital_status in (None, "", "single") and valeurs["situation"] != agent.marital_status
            if decider("situation", agent.marital_status, valeurs["situation"], absente=absente):
                agent.marital_status = valeurs["situation"]
                agent_modifie = True
        if "enfants" in valeurs and decider("enfants", agent.children, valeurs["enfants"]):
            agent.children = valeurs["enfants"]
            agent_modifie = True
        if "banque" in valeurs:
            self.banque(badge, agent, valeurs["banque"], remplacer, bilan, ecarts)
        if set(CHAMPS_SOCLE) & set(valeurs):
            self.socle(badge, agent, valeurs, decider)

        if agent_modifie:
            agent.save()
        if info_modifiee:
            info.save()

    def socle(self, badge, agent, valeurs, decider):
        """Champs du dossier JED ; le dossier est créé s'il n'existe pas."""
        dossier = DossierSocle.objects.filter(employe_id=agent.pk).select_related("type_piece").first()
        nouveau = dossier is None
        if nouveau:
            dossier = DossierSocle(employe_id=agent.pk)
        modifie = False

        if "situation_jed" in valeurs:
            # « célibataire » est la valeur par défaut du modèle : traitée comme absente.
            absente = nouveau or (dossier.situation == regles.CELIBATAIRE
                                  and valeurs["situation_jed"] != regles.CELIBATAIRE)
            if decider("situation_jed", dossier.situation, valeurs["situation_jed"], absente=absente):
                dossier.situation = valeurs["situation_jed"]
                modifie = True
        if "matricule_registre" in valeurs and decider("matricule_registre", dossier.matricule_registre,
                                                        valeurs["matricule_registre"]):
            dossier.matricule_registre = valeurs["matricule_registre"]
            modifie = True
        for champ, attribut in (("ipres", "numero_ipres"), ("css", "numero_css")):
            if champ in valeurs:
                actuel = forme_numero(getattr(dossier, attribut)) or None
                if decider(champ, actuel, valeurs[champ]):
                    setattr(dossier, attribut, valeurs[champ])
                    modifie = True
        if "piece" in valeurs:
            nouvelle = valeurs["piece"]
            actuelle, absente = None, None
            code_actuel = getattr(dossier.type_piece, "code", None)
            if bool(dossier.type_piece_id) != bool(dossier.numero_piece) and (
                    (code_actuel or nouvelle["type_piece"]) == nouvelle["type_piece"]
                    and forme_numero(dossier.numero_piece or nouvelle["numero_piece"])
                    == forme_numero(nouvelle["numero_piece"])):
                absente = True  # pièce incomplète en base, et ce qui y est concorde : complétée
            elif dossier.type_piece_id or dossier.numero_piece:
                actuelle = {"type_piece": getattr(dossier.type_piece, "code", None),
                            "numero_piece": dossier.numero_piece}
                if (actuelle["type_piece"] == nouvelle["type_piece"]
                        and forme_numero(actuelle["numero_piece"]) == forme_numero(nouvelle["numero_piece"])):
                    actuelle = nouvelle  # même pièce écrite autrement : inchangée
            if decider("piece", actuelle, nouvelle, absente=absente):
                dossier.type_piece = TypePiece.objects.get(code=nouvelle["type_piece"])
                dossier.numero_piece = nouvelle["numero_piece"]
                modifie = True
        if "nationalite" in valeurs and decider("nationalite", dossier.nationalite, valeurs["nationalite"]):
            dossier.nationalite = valeurs["nationalite"]
            modifie = True
        if "classification" in valeurs:
            nouvelle = valeurs["classification"]
            if dossier.categorie_id is None:
                actuelle, absente = None, True
            elif dossier.categorie_id == nouvelle["categorie"] and nouvelle["echelon"] is None:
                actuelle, absente = nouvelle, False  # même catégorie, échelon non fourni : inchangée
            elif dossier.categorie_id == nouvelle["categorie"] and dossier.echelon_id is None:
                actuelle, absente = None, True  # échelon ajouté à la même catégorie : complétée
            else:
                actuelle = {"categorie": dossier.categorie_id, "echelon": dossier.echelon_id}
                absente = False
            if decider("classification", actuelle, nouvelle, absente=absente):
                dossier.categorie_id = nouvelle["categorie"]
                dossier.echelon_id = nouvelle["echelon"]
                modifie = True

        if modifie:
            try:
                dossier.save()  # full_clean : un refus remonte en anomalie par appliquer()
            except ValidationError as erreur:
                raise RefusDossier(erreur) from None

    def banque(self, badge, agent, nouvelle, remplacer, bilan, ecarts):
        """Décision sous-champ par sous-champ : un sous-champ vide est complété, un différent est un écart."""
        donnees = {k: v for k, v in nouvelle.items() if v}
        fiche = tout(EmployeeBankDetails).filter(employee_id=agent).first()
        if fiche is None:
            EmployeeBankDetails.objects.create(employee_id=agent, **{k: v or None for k, v in nouvelle.items()})
            bilan["banque"]["complété(s)"] += 1
            self.ecrits.append((badge, "banque", donnees))
            return
        actuelle = {k: getattr(fiche, k) or "" for k in CHAMPS_BANQUE}
        a_completer = {k: v for k, v in donnees.items() if not actuelle[k]}

        def meme(cle, valeur):
            # Un même numéro de compte peut être écrit avec ou sans espaces, en majuscules ou non.
            return forme(actuelle[cle]) == forme(valeur) if cle == "account_number" else actuelle[cle] == valeur

        differents = {k: v for k, v in donnees.items() if actuelle[k] and not meme(k, v)}
        if differents and "banque" not in remplacer:
            bilan["banque"]["écart(s)"] += 1
            ecarts.append((badge, "banque"))
            return
        if not a_completer and not differents:
            bilan["banque"]["inchangé(s)"] += 1
            return
        bilan["banque"]["remplacé(s)" if differents else "complété(s)"] += 1
        a_ecrire = {**a_completer, **differents}
        if {"bank_name", "account_number"} & set(differents):
            # Décision du chef de projet (31 décembre 2026) : banque ou compte changés, la fiche est
            # réécrite entièrement d'après le fichier ; un sous-champ non fourni redevient vide.
            a_ecrire = {k: nouvelle.get(k) or None for k in CHAMPS_BANQUE}
        for cle, valeur in a_ecrire.items():
            setattr(fiche, cle, valeur)
        fiche.save()
        self.ecrits.append((badge, "banque", a_ecrire))

    # --- contrôle ---------------------------------------------------------------

    def relire(self):
        """Relit dans la base chaque valeur complétée ou remplacée ; un écart annule tout."""
        for badge, champ, valeur in self.ecrits:
            agent = tout(Employee).get(badge_id=badge)
            info = tout(EmployeeWorkInformation).filter(employee_id=agent).first()
            if champ == "banque":
                fiche = tout(EmployeeBankDetails).filter(employee_id=agent).first()
                lue = {k: getattr(fiche, k) or None for k in valeur} if fiche else None
                valeur = {k: v or None for k, v in valeur.items()}
            elif champ == "poste":
                lue = info.job_position_id_id
            elif champ in CHAMPS_SOCLE:
                dossier = DossierSocle.objects.filter(employe_id=agent.pk).first()
                lue = {
                    "situation_jed": lambda: dossier.situation,
                    "matricule_registre": lambda: dossier.matricule_registre,
                    "ipres": lambda: dossier.numero_ipres,
                    "css": lambda: dossier.numero_css,
                    "piece": lambda: {"type_piece": getattr(dossier.type_piece, "code", None),
                                      "numero_piece": dossier.numero_piece},
                    "nationalite": lambda: dossier.nationalite,
                    "classification": lambda: {"categorie": dossier.categorie_id, "echelon": dossier.echelon_id},
                }[champ]() if dossier else None
            else:
                lue = {
                    "date_entree": lambda: info.date_joining,
                    "responsable": lambda: info.reporting_manager_id.badge_id,
                    "date_naissance": lambda: agent.dob,
                    "adresse": lambda: agent.address,
                    "situation": lambda: agent.marital_status,
                    "enfants": lambda: agent.children,
                }[champ]()
            if lue != valeur:
                raise CommandError(f"Relecture : {badge} {champ} n'a pas la valeur attendue. Import annulé.")

    # --- sortie -----------------------------------------------------------------

    def rapport(self, options, nb_lignes, champs, bilan, ecarts, anomalies):
        ecrire = self.stdout.write
        if options["simuler"]:
            ecrire("Essai à blanc : rien n'a été écrit.")
        elif anomalies:
            ecrire("Import annulé à cause des anomalies : rien n'a été écrit.")
        else:
            ecrire("Import réel : écrit dans la base.")
        ecrire(f"Lignes lues : {nb_lignes}")
        for champ in champs:
            c = bilan[champ]
            ligne = (f"  {champ} : {c['complété(s)']} complété(s), {c['inchangé(s)']} inchangé(s), "
                     f"{c['écart(s)']} écart(s)")
            if c["remplacé(s)"]:
                ligne += f", {c['remplacé(s)']} remplacé(s)"
            ecrire(ligne)
        ecrire(f"Écarts non écrasés : {len(ecarts)}")
        for badge, champ in ecarts:
            ecrire(f"  {badge} {champ}")
        ecrire(f"Anomalies : {len(anomalies)}")
        for badge, champ, motif in anomalies:
            ecrire(f"  {badge or '(sans matricule)'} {champ} : {motif}")
        if self.non_bloquantes:
            ecrire(f"Anomalies non bloquantes (champ non retenu) : {len(self.non_bloquantes)}")
            for badge, champ, motif in self.non_bloquantes:
                ecrire(f"  {badge or '(sans matricule)'} {champ} : {motif}")
