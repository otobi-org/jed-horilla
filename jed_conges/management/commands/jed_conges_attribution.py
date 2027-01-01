"""
Attribution des types de congé aux agents, par population (section 7 du
document de référence, décision D2).

    python manage.py jed_conges_attribution --dry-run
    python manage.py jed_conges_attribution

Rejouable, à relancer après une embauche ou chaque mois (la permission
familiale s'ouvre après 6 mois). La commande ne retire jamais une attribution
et ne touche pas à un solde existant. Le rapport ne donne que des comptes.

Aucune attribution n'est datée d'avant le démarrage des congés (réglage
JED_CONGES_DEMARRAGE) : lancée plus tôt, la commande date tout du démarrage.
Un type acquis en fin de mois part de zéro ; son premier crédit tombe le
dernier jour du mois de l'attribution. Lancée ce jour-là, la commande donne
elle-même ce crédit : Horilla ne crédite qu'un solde attribué avant la date du
crédit, et le mois serait perdu.
"""

from collections import Counter
from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from employee.models import Employee
from jed_conges import parametres
from jed_conges.attribution import attribuer, types_dus
from jed_conges.models import RegleTypeConge
from jed_fiches_poste.models import tout
from leave.models import AvailableLeave


class Command(BaseCommand):
    help = "Attribue aux agents les types de congé auxquels leur population a droit."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Essai à blanc : rien n'est écrit.")
        parser.add_argument("--date", help="Date d'attribution, AAAA-MM-JJ (par défaut : aujourd'hui).")

    def handle(self, *args, **options):
        try:
            parametres.verifier_les_reglages()
            jour = date.fromisoformat(options["date"]) if options.get("date") else date.today()
        except parametres.ParametresIncoherents as erreur:
            raise CommandError(f"Paramètres incohérents : {erreur}")
        except ValueError:
            raise CommandError("--date : date illisible (attendu AAAA-MM-JJ).")
        demande = jour
        jour = max(jour, parametres.demarrage())
        regles = list(RegleTypeConge.objects.select_related("type_conge").order_by("code"))
        if not regles:
            raise CommandError("Aucun type de congé paramétré : lancer d'abord jed_conges_parametrage.")

        creees, en_place, hors_champ = Counter(), Counter(), Counter()
        sans_date = trop_recents = actifs = 0

        with transaction.atomic():
            agents = tout(Employee).filter(is_active=True).select_related("employee_work_info__employee_type_id")
            for agent in agents:
                actifs += 1
                droits = types_dus(agent, regles, jour)
                if droits.hors_champ:
                    hors_champ[droits.hors_champ] += 1
                    continue
                for regle in droits.dus:
                    conge = regle.type_conge
                    if tout(AvailableLeave).filter(employee_id=agent, leave_type_id=conge).exists():
                        en_place[conge.name] += 1
                        continue
                    attribuer(agent, conge, jour)
                    creees[conge.name] += 1
                sans_date += droits.date_manquante
                trop_recents += droits.trop_recent
            if options["dry_run"]:
                transaction.set_rollback(True)

        ecrire = self.stdout.write
        if options["dry_run"]:
            ecrire("Essai à blanc : rien n'a été écrit dans la base.")
        ecrire(f"Date d'attribution : {jour:%d/%m/%Y}")
        if jour != demande:
            ecrire(
                f"  (demandée : {demande:%d/%m/%Y} ; les congés démarrent le {jour:%d/%m/%Y}, "
                "réglage JED_CONGES_DEMARRAGE)"
            )
        ecrire(f"D2 — JED_CONGES_TYPES_EMPLOI = {', '.join(settings.JED_CONGES_TYPES_EMPLOI)}")
        ecrire(f"Agents actifs : {actifs}")
        ecrire(f"Attributions créées : {sum(creees.values())}")
        ecrire(f"Attributions déjà en place : {sum(en_place.values())}")
        for regle in regles:
            nom = regle.type_conge.name
            ecrire(f"  {nom} : {creees[nom]} créée(s), {en_place[nom]} déjà en place")
        ecrire(f"Agents hors du champ des congés, par type d'emploi : {sum(hors_champ.values())}")
        for emploi, nombre in sorted(hors_champ.items()):
            ecrire(f"  {emploi} : {nombre}")
        ecrire(
            f"Ayants droit sans date d'entrée : {sans_date} "
            "(types qui l'exigent non attribués ; pas de majoration pour ancienneté)"
        )
        ecrire(f"Ayants droit sans l'ancienneté exigée par un type : {trop_recents}")
