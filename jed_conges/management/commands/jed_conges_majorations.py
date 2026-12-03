"""
Majoration annuelle du congé annuel pour ancienneté (CCNI, art. 70 ; section 9
du document de référence).

    python manage.py jed_conges_majorations --au 2027-01-01 --dry-run
    python manage.py jed_conges_majorations --au 2027-01-01

« --au » est la date à laquelle l'ancienneté est appréciée. Le document ne la
fixe pas : la commande ne la devine pas. Le barème vient de la table datée
(MajorationAnciennete). Une seule majoration par agent et par année civile de
« --au » : la commande se rejoue sans doubler. Le rapport ne donne que des comptes.

La majoration pour les mères (décision D6) n'est pas développée : le dossier
de Horilla n'a pas la date de naissance des enfants.
"""

from collections import Counter
from datetime import date

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from jed_conges.controles import date_d_entree
from jed_conges.models import MajorationAnciennete, MajorationAppliquee, RegleTypeConge
from jed_fiches_poste.models import tout
from leave.models import AvailableLeave


def jours_de_majoration(bareme, annees):
    acquis = [ligne.jours for ligne in bareme if ligne.annees <= annees]
    return max(acquis) if acquis else 0


class Command(BaseCommand):
    help = "Ajoute aux soldes de congé annuel les jours de majoration pour ancienneté."

    def add_arguments(self, parser):
        parser.add_argument("--au", required=True, help="Date d'appréciation de l'ancienneté, AAAA-MM-JJ.")
        parser.add_argument("--dry-run", action="store_true", help="Essai à blanc : rien n'est écrit.")

    def handle(self, *args, **options):
        try:
            au = date.fromisoformat(options["au"])
        except ValueError:
            raise CommandError("--au : date illisible (attendu AAAA-MM-JJ).")
        bareme = MajorationAnciennete.bareme(au)
        if not bareme:
            raise CommandError(
                f"Aucun barème d'ancienneté en vigueur au {au:%d/%m/%Y} : lancer jed_conges_parametrage "
                "ou compléter le barème dans l'administration."
            )
        regles = RegleTypeConge.objects.filter(majorations=True).select_related("type_conge")
        if not regles:
            raise CommandError("Aucun type de congé ne reçoit de majoration : lancer d'abord jed_conges_parametrage.")

        par_jours = Counter()
        soldes_vus = sans_date = deja = sans_majoration = 0
        with transaction.atomic():
            for regle in regles:
                soldes = tout(AvailableLeave).filter(leave_type_id=regle.type_conge, employee_id__is_active=True)
                for solde in soldes.select_related("employee_id__employee_work_info"):
                    soldes_vus += 1
                    entree = date_d_entree(solde.employee_id)
                    if entree is None:
                        sans_date += 1
                        continue
                    jours = jours_de_majoration(bareme, relativedelta(au, entree).years)
                    if not jours:
                        sans_majoration += 1
                        continue
                    _trace, creee = MajorationAppliquee.objects.get_or_create(
                        employe=solde.employee_id,
                        annee=au.year,
                        nature=MajorationAppliquee.ANCIENNETE,
                        defaults={"jours": jours, "appreciee_au": au},
                    )
                    if not creee:
                        deja += 1
                        continue
                    solde.available_days += jours
                    solde._change_reason = f"Majoration pour ancienneté {au.year}"
                    solde.save()
                    par_jours[jours] += 1
            if options["dry_run"]:
                transaction.set_rollback(True)

        ecrire = self.stdout.write
        if options["dry_run"]:
            ecrire("Essai à blanc : rien n'a été écrit dans la base.")
        ecrire(f"Ancienneté appréciée au {au:%d/%m/%Y} ; barème du {bareme[0].en_vigueur_le:%d/%m/%Y}.")
        ecrire(f"Soldes de congé annuel examinés : {soldes_vus}")
        ecrire(f"Majorations appliquées : {sum(par_jours.values())}")
        for jours, nombre in sorted(par_jours.items()):
            ecrire(f"  + {jours:g} jour(s) : {nombre}")
        ecrire(f"Déjà majorés pour {au.year} : {deja}")
        ecrire(f"Sans majoration (ancienneté insuffisante) : {sans_majoration}")
        ecrire(f"Agents sans date d'entrée : {sans_date} (majoration impossible à calculer)")
        ecrire(
            f"D6 — JED_CONGES_MAJORATION_MERES = {settings.JED_CONGES_MAJORATION_MERES} : majoration pour les mères "
            "non développée (pas de date de naissance des enfants dans le dossier)."
        )
