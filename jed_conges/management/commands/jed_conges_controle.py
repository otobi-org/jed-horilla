"""
Contrôle annuel des congés (section 9 du document de référence) : agents qui
n'ont pas pris les jours obligatoires de l'année, soldes au plafond de report.

    python manage.py jed_conges_controle --annee 2027
    python manage.py jed_conges_controle --annee 2027 --export ../donnees-jed/controle-conges-2027.csv

La commande ne modifie rien. Le rapport ne donne que des comptes ; le détail
par agent, destiné aux RH, s'écrit dans un fichier hors du dépôt (« --export »).
Un congé est compté dans l'année de son premier jour.
"""

import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Sum

from employee.models import Employee
from jed_conges.models import RegleTypeConge, SaisieReliquat
from jed_fiches_poste.models import tout
from leave.models import AvailableLeave, LeaveRequest

PRIS = ("approved", "cancel_requested")  # une annulation demandée n'est pas encore une annulation


class Command(BaseCommand):
    help = "Compte les agents sous le minimum annuel de congé et les soldes au plafond de report."

    def add_arguments(self, parser):
        parser.add_argument("--annee", required=True, type=int, help="Année civile contrôlée.")
        parser.add_argument("--export", help="Fichier CSV du détail par agent, hors du dépôt.")

    def handle(self, *args, **options):
        annee = options["annee"]
        export = Path(options["export"]).resolve() if options.get("export") else None
        if export is not None and export.is_relative_to(Path(settings.BASE_DIR).resolve()):
            raise CommandError("--export : le détail par agent ne s'écrit pas dans le dépôt (voir CLAUDE.md, règle 4).")
        regles = RegleTypeConge.objects.filter(minimum_annuel__isnull=False).select_related("type_conge")
        if not regles:
            raise CommandError("Aucun type de congé n'a de minimum annuel : lancer d'abord jed_conges_parametrage.")

        ecrire = self.stdout.write
        detail = []
        for regle in regles:
            conge = regle.type_conge
            soldes = list(
                tout(AvailableLeave).filter(leave_type_id=conge, employee_id__is_active=True).select_related("employee_id")
            )
            pris = dict(
                tout(LeaveRequest)
                .filter(leave_type_id=conge, status__in=PRIS, start_date__year=annee)
                .values_list("employee_id")
                .annotate(jours=Sum("requested_days"))
            )
            sous_le_minimum = [s for s in soldes if (pris.get(s.employee_id_id) or 0) < regle.minimum_annuel]
            plafond = conge.carryforward_max if conge.carryforward_type != "no carryforward" else None
            au_plafond = [s for s in soldes if plafond is not None and s.carryforward_days >= plafond]
            nom = conge.name.lower()
            ecrire(f"Agents avec un solde de {nom} : {len(soldes)}")
            ecrire(f"Agents qui ont pris moins de {regle.minimum_annuel:g} jours en {annee} : {len(sous_le_minimum)}")
            if plafond is not None:
                ecrire(f"Soldes au plafond de report ({plafond:g} jours) : {len(au_plafond)}")
            for solde in sous_le_minimum:
                detail.append(
                    self._ligne(solde, conge, f"moins de {regle.minimum_annuel:g} jours pris en {annee}", pris.get(solde.employee_id_id) or 0)
                )
            for solde in au_plafond:
                detail.append(self._ligne(solde, conge, "solde au plafond de report", solde.carryforward_days))
        detail += self._reliquats(ecrire)
        if export is not None:
            with export.open("w", encoding="utf-8", newline="") as fichier:
                sortie = csv.writer(fichier, delimiter=";")
                sortie.writerow(["matricule", "prenom", "nom", "type", "constat", "jours"])
                sortie.writerows(detail)
            ecrire(f"Détail par agent écrit hors du dépôt : {len(detail)} ligne(s).")
        else:
            ecrire("Détail par agent : relancer avec --export, vers un fichier hors du dépôt (pour les RH).")

    def _reliquats(self, ecrire):
        """
        Reliquat saisi par les RH : jours restants, plafond de report du type
        qu'il précède (contrôle sans extinction automatique), et soldes qui ne
        correspondent pas à la dernière saisie : plus hauts, supprimés, ou plus
        bas sans congé pris qui l'explique (écrits par un écran de Horilla, un
        import ou l'API). Les congés pris sont tous ceux de l'agent sur ce type,
        avant comme après la saisie : une baisse au plus égale aux congés pris
        avant la dernière saisie n'est pas vue. Une hausse est comparée à la
        valeur saisie : au plus égale aux congés pris depuis, elle n'est pas vue.
        """
        detail = []
        for regle in RegleTypeConge.objects.filter(saisie_rh=True).select_related("type_conge"):
            conge = regle.type_conge
            tous = list(
                tout(AvailableLeave).filter(leave_type_id=conge, employee_id__is_active=True).select_related("employee_id")
            )
            soldes = [solde for solde in tous if solde.total_leave_days > 0]
            ecrire(f"Agents avec un reliquat restant : {len(soldes)}")
            suivant = RegleTypeConge.objects.filter(code=regle.consomme_avant).select_related("type_conge").first()
            plafond = None
            if suivant is not None and suivant.type_conge.carryforward_type != "no carryforward":
                plafond = suivant.type_conge.carryforward_max
            if plafond is not None:
                au_dessus = [solde for solde in soldes if solde.total_leave_days > plafond]
                ecrire(f"Reliquats au-dessus du plafond de report ({plafond:g} jours) : {len(au_dessus)}")
                for solde in au_dessus:
                    detail.append(self._ligne(solde, conge, "reliquat au-dessus du plafond de report", solde.total_leave_days))
            dernieres = {}
            for saisie in SaisieReliquat.objects.filter(type_conge=conge).order_by("saisi_le", "pk"):
                dernieres[saisie.employe_id] = saisie.apres
            sans_saisie = [
                solde
                for solde in soldes
                if solde.employee_id_id not in dernieres or solde.total_leave_days > dernieres[solde.employee_id_id]
            ]
            ecrire(f"Reliquats qui ne correspondent à aucune saisie des RH : {len(sans_saisie)}")
            for solde in sans_saisie:
                detail.append(self._ligne(solde, conge, "reliquat sans saisie des RH", solde.total_leave_days))
            presents = {solde.employee_id_id for solde in tous}
            supprimes = list(
                tout(Employee).filter(pk__in=[agent for agent in dernieres if agent not in presents], is_active=True)
            )
            ecrire(f"Reliquats supprimés après une saisie des RH : {len(supprimes)}")
            for agent in supprimes:
                detail.append(
                    self._ligne_agent(agent, conge, "reliquat supprimé après une saisie des RH", dernieres[agent.pk])
                )
            pris = dict(
                tout(LeaveRequest)
                .filter(leave_type_id=conge, status__in=PRIS)
                .values_list("employee_id")
                .annotate(jours=Sum("requested_days"))
            )
            trop_bas = [
                solde
                for solde in tous
                if solde.employee_id_id in dernieres
                and solde.total_leave_days
                < round(dernieres[solde.employee_id_id] - (pris.get(solde.employee_id_id) or 0), 3)
            ]
            ecrire(f"Reliquats plus bas que la dernière saisie des RH, congés pris déduits : {len(trop_bas)}")
            for solde in trop_bas:
                detail.append(
                    self._ligne(solde, conge, "reliquat plus bas que la dernière saisie des RH", solde.total_leave_days)
                )
        return detail

    @classmethod
    def _ligne(cls, solde, conge, constat, jours):
        return cls._ligne_agent(solde.employee_id, conge, constat, jours)

    @staticmethod
    def _ligne_agent(agent, conge, constat, jours):
        return [agent.badge_id or "", agent.employee_first_name, agent.employee_last_name or "", conge.name, constat, f"{jours:g}"]
