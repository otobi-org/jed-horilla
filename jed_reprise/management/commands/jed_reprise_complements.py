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

from collections import Counter
from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from base.models import JobPosition
from employee.models import Employee, EmployeeBankDetails, EmployeeWorkInformation
from jed_fiches_poste.models import tout
from jed_reprise.complements import (
    CHAMPS,
    CLE,
    References,
    lire_classeur,
    lire_registre_naissances,
    normaliser,
    texte,
)
from jed_reprise.management.commands.jed_reprise_employes import (
    contrats_existants,
    supprimer_contrats_crees,
)

CHAMPS_BANQUE = ("bank_name", "branch", "account_number", "any_other_code1")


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
                champs = ["date_naissance"]
            else:
                lignes = lire_classeur(source)
        except (OSError, ValueError) as erreur:
            raise CommandError(f"Source illisible : {erreur}") from None

        refs = references()
        aujourd_hui = date.today()
        anomalies = []
        compte_badges = Counter(texte(l.get(CLE)) for l in lignes)
        a_traiter = {}
        for ligne in lignes:
            badge = texte(ligne.get(CLE))
            if compte_badges[badge] > 1:
                if badge not in a_traiter:
                    anomalies.append((badge, "matricule", "en double"))
                    a_traiter[badge] = None
                continue
            valeurs, defauts = normaliser(ligne, refs, aujourd_hui)
            anomalies.extend(defauts)
            a_traiter[badge] = {c: v for c, v in valeurs.items() if c in champs}

        bilan = {c: Counter() for c in champs}
        ecarts = []
        self.ecrits = []
        contrats_avant = contrats_existants()
        try:
            with transaction.atomic():
                for badge, valeurs in a_traiter.items():
                    if valeurs:
                        self.appliquer(badge, valeurs, remplacer, bilan, ecarts)
                supprimes = supprimer_contrats_crees(list(a_traiter), contrats_avant)
                self.relire()
                if options["simuler"] or anomalies:
                    raise Annulation
        except Annulation:
            pass

        self.rapport(options, len(lignes), champs, bilan, ecarts, anomalies, supprimes)
        if anomalies and not options["simuler"]:
            raise CommandError(
                f"Import annulé : {len(anomalies)} anomalie(s), rien n'a été écrit. Premières : "
                + "; ".join(f"{b} {c} : {m}" for b, c, m in anomalies[:10])
            )

    # --- écriture ---------------------------------------------------------------

    def appliquer(self, badge, valeurs, remplacer, bilan, ecarts):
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
            actuel = info.job_position_id.job_position if info.job_position_id_id else None
            if decider("poste", actuel, valeurs["poste"]):
                info.job_position_id = tout(JobPosition).get(
                    job_position=valeurs["poste"], department_id=info.department_id)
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
            self.banque(agent, valeurs["banque"], decider)

        if agent_modifie:
            agent.save()
        if info_modifiee:
            info.save()

    def banque(self, agent, nouvelle, decider):
        fiche = tout(EmployeeBankDetails).filter(employee_id=agent).first()
        donnees = {k: v for k, v in nouvelle.items() if v}
        if fiche is None:
            decider("banque", None, donnees)
            EmployeeBankDetails.objects.create(employee_id=agent, **nouvelle)
            return
        actuelle = {k: getattr(fiche, k) or "" for k in CHAMPS_BANQUE}
        absente = not actuelle["bank_name"] and not actuelle["account_number"]
        identique = all(actuelle[k] == v for k, v in donnees.items())
        if decider("banque", donnees if identique else actuelle, donnees, absente=absente):
            for cle, valeur in donnees.items():
                setattr(fiche, cle, valeur)
            fiche.save()

    # --- contrôle ---------------------------------------------------------------

    def relire(self):
        """Relit dans la base chaque valeur complétée ou remplacée ; un écart annule tout."""
        for badge, champ, valeur in self.ecrits:
            agent = tout(Employee).get(badge_id=badge)
            info = tout(EmployeeWorkInformation).filter(employee_id=agent).first()
            if champ == "banque":
                fiche = tout(EmployeeBankDetails).filter(employee_id=agent).first()
                lue = {k: getattr(fiche, k) for k in valeur} if fiche else None
            else:
                lue = {
                    "date_entree": lambda: info.date_joining,
                    "responsable": lambda: info.reporting_manager_id.badge_id,
                    "poste": lambda: info.job_position_id.job_position,
                    "date_naissance": lambda: agent.dob,
                    "adresse": lambda: agent.address,
                    "situation": lambda: agent.marital_status,
                    "enfants": lambda: agent.children,
                }[champ]()
            if lue != valeur:
                raise CommandError(f"Relecture : {badge} {champ} n'a pas la valeur attendue. Import annulé.")

    # --- sortie -----------------------------------------------------------------

    def rapport(self, options, nb_lignes, champs, bilan, ecarts, anomalies, supprimes):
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
        if supprimes:
            ecrire(f"Contrats de paie créés par Horilla puis supprimés : {supprimes}")
        ecrire(f"Écarts non écrasés : {len(ecarts)}")
        for badge, champ in ecarts:
            ecrire(f"  {badge} {champ}")
        ecrire(f"Anomalies : {len(anomalies)}")
        for badge, champ, motif in anomalies:
            ecrire(f"  {badge or '(sans matricule)'} {champ} : {motif}")
