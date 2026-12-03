"""Contrôles de JED à la demande : délai de demande (D4), prise par anticipation (D3)."""

from datetime import date, timedelta

from dateutil.relativedelta import relativedelta
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings

from jed_conges.tests.outils import Monde, attribuer, commande, en_tant_que, type_conge
from jed_conges.tests.test_recette import codes_de_refus
from leave.models import LeaveRequest


def demande(employe, code, dans, jours=1):
    debut = date.today() + timedelta(days=dans)
    return LeaveRequest(
        employee_id=employe, leave_type_id=type_conge(code), start_date=debut, end_date=debut + timedelta(days=jours - 1)
    )


class ControlesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.monde = Monde()
        commande("jed_conges_parametrage")
        for code in ("CA", "MAL", "CSS"):
            attribuer(cls.monde.agent, code, jours=24 if code == "CA" else None)

    def refus(self, a_controler, par=None):
        with en_tant_que(par or self.monde.agent):
            try:
                a_controler.full_clean()
            except ValidationError as erreur:
                return codes_de_refus(erreur)
        return set()

    def test_d4_un_conge_annuel_demande_moins_de_quinze_jours_avant_est_refuse(self):
        self.assertIn("jed_delai", self.refus(demande(self.monde.agent, "CA", dans=14, jours=3)))  # 3 jours : jamais un dimanche seul

    def test_d4_a_quinze_jours_le_conge_annuel_est_accepte(self):
        self.assertEqual(self.refus(demande(self.monde.agent, "CA", dans=15, jours=3)), set())

    def test_d4_le_delai_ne_vaut_que_pour_le_conge_annuel(self):
        self.assertEqual(self.refus(demande(self.monde.agent, "MAL", dans=0, jours=3)), set())
        self.assertEqual(self.refus(demande(self.monde.agent, "CSS", dans=1, jours=3)), set())

    def test_d4_les_rh_peuvent_saisir_un_conge_hors_delai(self):
        self.assertEqual(self.refus(demande(self.monde.agent, "CA", dans=2, jours=3), par=self.monde.rh), set())

    @override_settings(JED_CONGES_DELAI_DEMANDE=3)
    def test_d4_le_delai_est_un_reglage(self):
        self.assertEqual(self.refus(demande(self.monde.agent, "CA", dans=3, jours=2)), set())
        self.assertIn("jed_delai", self.refus(demande(self.monde.agent, "CA", dans=2, jours=2)))

    def test_d4_une_demande_deja_deposee_n_est_pas_recontrolee(self):
        deposee = demande(self.monde.agent, "CA", dans=20, jours=2)
        with en_tant_que(self.monde.agent):
            deposee.full_clean()
            deposee.save()
        deposee.start_date = deposee.end_date = date.today() + timedelta(days=5)
        self.assertNotIn("jed_delai", self.refus(deposee))

    def test_d3_la_prise_par_anticipation_est_permise_par_defaut(self):
        nouveau = self.monde.employe("Nouveau", entree=date.today() - relativedelta(months=3))
        attribuer(nouveau, "CA", jours=6)
        self.assertEqual(self.refus(demande(nouveau, "CA", dans=20, jours=2), par=nouveau), set())

    @override_settings(JED_CONGES_PRISE_ANTICIPEE="non")
    def test_d3_sans_anticipation_il_faut_douze_mois_de_service(self):
        nouveau = self.monde.employe("Nouveau", entree=date.today() - relativedelta(months=3))
        attribuer(nouveau, "CA", jours=6)
        self.assertIn("jed_prise_anticipee", self.refus(demande(nouveau, "CA", dans=20, jours=2), par=nouveau))
        self.assertEqual(self.refus(demande(self.monde.agent, "CA", dans=20, jours=2)), set())
