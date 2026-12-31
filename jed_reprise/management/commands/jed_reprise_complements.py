"""
Complète les dossiers des agents existants à partir du classeur rempli par les RH,
ou des dates de naissance du registre (--registre). Plan :
docs/lots/L2/plan-reprise-complements.md.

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
    CLE,
    RANG,
    References,
    age,
    designation,
    lire_classeur,
    lire_registre_naissances,
    normaliser,
    texte,
)
from jed_reprise.lecture import FichierRepriseInvalide
from jed_reprise.management.commands.jed_reprise_employes import contrats_existants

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
    return References(actifs=actifs, inactifs=inactifs - actifs, departement=departement, postes=postes)


def liste_de_champs(valeur):
    if not valeur:
        return []
    champs = [c.strip() for c in valeur.split(",") if c.strip()]
    inconnus = [c for c in champs if c not in CHAMPS]
    if inconnus:
        raise CommandError(f"Champs inconnus : {', '.join(inconnus)}. Champs admis : {', '.join(CHAMPS)}.")
    return champs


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
            anomalies.extend(defauts)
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

        if agent_modifie:
            agent.save()
        if info_modifiee:
            info.save()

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
