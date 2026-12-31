"""
Alertes de contrat du jour : totaux par genre et matricules seulement.

    manage.py jed_socle_alertes --settings=jed_config.settings [--date AAAA-MM-JJ]

Elle servira à la tâche planifiée quand les destinataires des alertes seront
fixés (question 5 de la fiche).
"""

from collections import Counter
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from jed_socle import regles
from jed_socle.services import alertes_du_jour


class Command(BaseCommand):
    help = "Affiche les alertes de contrat du jour (matricules et totaux seulement)."

    def add_arguments(self, parser):
        parser.add_argument("--date", help="Date du contrôle, AAAA-MM-JJ (aujourd'hui par défaut).")

    def handle(self, *args, **options):
        try:
            jour = date.fromisoformat(options["date"]) if options["date"] else date.today()
        except ValueError:
            raise CommandError("--date : format AAAA-MM-JJ attendu") from None
        try:
            resultat = alertes_du_jour(jour)
        except regles.AucunBaremeApplicable as erreur:
            raise CommandError(str(erreur)) from None
        totaux = Counter(alerte.genre for alerte in resultat.alertes)
        self.stdout.write(f"Alertes du {jour.isoformat()} : {len(resultat.alertes)}")
        for genre in regles.GENRES_ALERTE:
            if totaux[genre]:
                self.stdout.write(f"  {genre} : {totaux[genre]}")
        for alerte in resultat.alertes:
            echeance = alerte.echeance.isoformat() if alerte.echeance else "-"
            self.stdout.write(f"  {alerte.agent} {alerte.genre} {echeance}")
        self.stdout.write(f"Contrats actifs sans type, non contrôlés : {resultat.contrats_sans_type}")
