"""
Remise à zéro anticipée (« Reset Now & Approve ») de Horilla 2.5.0, refusée pour
les types de congé de JED. Décision du chef de projet du 30 décembre 2026 :
docs/decisions/2026-12-30-remise-a-zero-anticipee.md.

Le défaut, sans le correctif : le bouton verse tout de suite le crédit du mois
et recalcule la date du prochain crédit à partir du jour même ; pour un crédit
en fin de mois, cette date reste la fin du mois en cours et la tâche planifiée
verse le même mois une seconde fois.
"""

import json
from datetime import date, timedelta
from unittest import mock

from django.test import RequestFactory, TestCase
from django.urls import reverse

from horilla.testkit import make_employee, make_user
from jed_conges import correctif_coeur
from jed_conges.tests.outils import Monde, attribuer, commande, demander, en_tant_que, type_conge
from leave import forecast
from leave import views as vues_conges
from leave.models import AvailableLeave, LeaveType

AUJOURD_HUI = date.today()
# Le prochain crédit est placé loin : aucun crédit à venir ne couvre la demande, seule une
# remise à zéro anticipée le pourrait. Les tests ne dépendent pas du jour où ils tournent.
LOIN = AUJOURD_HUI + timedelta(days=90)
RAISON = "Leave reset early to approve a request"
# Un mardi et un mercredi, trois semaines plus tard : 2 jours ouvrables, ni dimanche ni
# (sauf hasard vérifié par le test) jour férié.
DEBUT = AUJOURD_HUI + timedelta(days=21 + (1 - (AUJOURD_HUI + timedelta(days=21)).weekday()) % 7)
FIN = DEBUT + timedelta(days=1)


class RemiseAnticipeeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.monde = Monde()
        commande("jed_conges_parametrage")

    def solde_ca(self, jours=1):
        solde = attribuer(self.monde.agent, "CA", jours=jours)
        AvailableLeave.objects.filter(pk=solde.pk).update(
            available_days=jours, carryforward_days=0, total_leave_days=jours, reset_date=LOIN
        )
        return AvailableLeave.objects.get(pk=solde.pk)

    def test_le_correctif_est_en_place(self):
        self.assertIs(forecast.reset_now_covers, correctif_coeur.remise_anticipee_si_hors_jed)
        self.assertTrue(getattr(vues_conges._reset_to_approve, "jed_correctif", False))

    def test_sans_le_correctif_horilla_proposerait_la_remise(self):
        # Le cas des tests suivants est bien un cas où Horilla propose le bouton : 1 jour en
        # solde, 3 demandés ; la remise donnerait 2 jours de droit et 1 de report.
        solde = self.solde_ca(jours=1)
        self.assertTrue(correctif_coeur._remise_anticipee_d_origine(solde, 3))

    def test_pas_de_remise_anticipee_pour_un_type_jed(self):
        resultat = forecast.check(self.solde_ca(jours=1), AUJOURD_HUI + timedelta(days=2), 3)
        self.assertEqual(resultat.kind, forecast.SHORT)
        self.assertFalse(resultat.can_reset_now)

    def test_pas_de_remise_anticipee_pour_la_permission_familiale(self):
        # Remise annuelle : le bouton reverserait les 15 jours de l'année en cours de route.
        solde = attribuer(self.monde.agent, "PF", jours=1)
        AvailableLeave.objects.filter(pk=solde.pk).update(reset_date=LOIN)
        solde.refresh_from_db()
        self.assertTrue(correctif_coeur._remise_anticipee_d_origine(solde, 5))  # témoin : Horilla le proposerait
        resultat = forecast.check(solde, AUJOURD_HUI + timedelta(days=2), 5)
        self.assertEqual(resultat.kind, forecast.SHORT)
        self.assertFalse(resultat.can_reset_now)

    def test_un_type_hors_jed_garde_le_comportement_de_horilla(self):
        hors_jed = LeaveType.objects.create(
            name="Type hors JED",
            total_days=10,
            reset=True,
            reset_based="monthly",
            reset_day="1",
            carryforward_type="no carryforward",
        )
        solde = AvailableLeave.objects.create(
            employee_id=self.monde.agent,
            leave_type_id=hors_jed,
            available_days=1,
            total_leave_days=1,
            reset_date=LOIN,
        )
        resultat = forecast.check(solde, AUJOURD_HUI + timedelta(days=2), 4)
        self.assertEqual(resultat.kind, forecast.SHORT)
        self.assertTrue(resultat.can_reset_now)

    def demande_de_deux_jours(self):
        demande = demander(
            self.monde.agent, "CA", DEBUT, FIN, controler=False, par=en_tant_que(superutilisateur=True)
        )
        # Préalable : 2 jours demandés, 1 en solde ; une remise à zéro (2 de droit, 1 reporté)
        # couvrirait la demande, donc Horilla proposerait le bouton sans le correctif.
        self.assertEqual(demande.requested_days, 2)
        return demande

    def approuver_avec_remise(self, demande):
        admin = make_user("admin_fictif", password="secret123", is_superuser=True)
        make_employee(company=self.monde.societe, email="admin_fictif@exemple.test", user=admin)
        self.client.force_login(admin)
        url = reverse("request-approve", args=[demande.pk])
        return self.client.post(url, {"reset_now": "1"}, HTTP_HX_REQUEST="true")

    def raisons(self, solde):
        return [ligne.history_change_reason for ligne in solde.history.all()]

    def test_temoin_sans_le_correctif_la_vue_remet_a_zero(self):
        # Témoin : avec les fonctions d'origine de Horilla, ce même cas fait bien la remise.
        # Sans ce témoin, le test suivant pourrait passer pour une autre raison.
        solde = self.solde_ca(jours=1)
        demande = self.demande_de_deux_jours()
        with (
            mock.patch.object(forecast, "reset_now_covers", correctif_coeur._remise_anticipee_d_origine),
            mock.patch.object(vues_conges, "_reset_to_approve", correctif_coeur._remise_pour_approuver_d_origine),
        ):
            self.approuver_avec_remise(demande)
        solde.refresh_from_db()
        self.assertIn(RAISON, self.raisons(solde))
        self.assertNotEqual(solde.reset_date, LOIN)

    def test_la_vue_d_approbation_ne_remet_pas_a_zero_un_solde_jed(self):
        solde = self.solde_ca(jours=1)
        demande = self.demande_de_deux_jours()
        reponse = self.approuver_avec_remise(demande)
        self.assertLess(reponse.status_code, 500)
        alerte = json.loads(reponse["HX-Trigger"])["leaveBalanceShort"]
        self.assertFalse(alerte["can_reset"])  # ce que voient les RH : l'alerte, sans bouton de remise
        solde.refresh_from_db()
        demande.refresh_from_db()
        self.assertEqual((solde.available_days, solde.carryforward_days, solde.reset_date), (1, 0, LOIN))
        self.assertNotEqual(demande.status, "approved")
        self.assertNotIn(RAISON, self.raisons(solde))

    def test_l_appel_direct_de_la_remise_est_refuse_pour_un_type_jed(self):
        # Second rempart : même si le bouton était proposé, la remise n'est pas faite.
        solde = self.solde_ca(jours=1)
        demande = self.demande_de_deux_jours()
        requete = RequestFactory().post("/")
        requete.user = make_user("admin_direct", password="secret123", is_superuser=True)
        self.assertIsNone(vues_conges._reset_to_approve(requete, solde, demande))
        solde.refresh_from_db()
        self.assertEqual((solde.available_days, solde.reset_date), (1, LOIN))
        self.assertNotIn(RAISON, self.raisons(solde))

    def test_le_type_jed_est_reconnu_par_sa_regle(self):
        self.assertTrue(correctif_coeur.type_jed(type_conge("CA")))
        self.assertFalse(correctif_coeur.type_jed(LeaveType.objects.create(name="Autre", total_days=1)))
