"""Recalcul des droits à congé après un changement de population (import du personnel, question 3)."""

from datetime import date

from django.test import TestCase

from employee.models import EmployeeWorkInformation
from jed_conges.attribution import recalculer
from jed_conges.tests.outils import Monde, commande, demander
from jed_conges.tests.test_attribution import TOUS, attribuer_tout, codes

JOUR = date(2027, 6, 1)


class RecalculTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.monde = Monde()
        commande("jed_conges_parametrage")

    def changer_emploi(self, agent, emploi):
        info = EmployeeWorkInformation.objects.get(employee_id=agent)
        info.employee_type_id = self.monde.types_emploi[emploi]
        info.save()

    def test_vacataire_devenu_permanent_recoit_les_droits(self):
        agent = self.monde.employe("Mike", emploi="Vacataire", entree=date(2020, 1, 1))
        attribuer_tout()
        self.assertEqual(codes(agent), set())
        self.changer_emploi(agent, "Permanent")
        bilan = recalculer([agent], JOUR)
        self.assertEqual(codes(agent), TOUS)
        self.assertEqual(bilan["attribués"], len(TOUS))
        self.assertEqual(bilan["retirés"], 0)

    def test_permanent_devenu_vacataire_perd_les_droits(self):
        agent = self.monde.employe("Victor", entree=date(2020, 1, 1))
        attribuer_tout()
        self.changer_emploi(agent, "Vacataire")
        bilan = recalculer([agent], JOUR)
        self.assertEqual(codes(agent), set())
        self.assertEqual(bilan["retirés"], len(TOUS))

    def test_changement_de_genre_retire_la_maternite(self):
        agente = self.monde.employe("Agente", entree=date(2020, 1, 1), sexe="female")
        attribuer_tout()
        agente.gender = "male"
        agente.save()
        recalculer([agente], JOUR)
        self.assertEqual(codes(agente), TOUS)

    def test_droit_avec_une_demande_garde(self):
        agente = self.monde.employe("Agente", entree=date(2020, 1, 1), sexe="female")
        attribuer_tout()
        demander(agente, "MAT", date(2027, 7, 1), date(2027, 7, 2), controler=False)
        agente.gender = "male"
        agente.save()
        bilan = recalculer([agente], JOUR)
        self.assertIn("MAT", codes(agente))
        self.assertEqual(bilan["gardés (demande existante)"], 1)

    def test_agent_inchange_rien_ne_bouge(self):
        attribuer_tout()
        avant = codes(self.monde.agent)
        bilan = recalculer([self.monde.agent], JOUR)
        self.assertEqual(codes(self.monde.agent), avant)
        self.assertEqual((bilan["attribués"], bilan["retirés"]), (0, 0))

    def test_la_commande_d_attribution_garde_son_comportement(self):
        # Garde-fou : la commande ne retire jamais un droit.
        agent = self.monde.employe("Victor", entree=date(2020, 1, 1))
        attribuer_tout()
        self.changer_emploi(agent, "Vacataire")
        attribuer_tout()
        self.assertEqual(codes(agent), TOUS)
