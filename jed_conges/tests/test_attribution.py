"""Attribution des types de congé par population (section 7, décision D2)."""

from datetime import date

from django.test import TestCase, override_settings

from jed_conges.tests.outils import Monde, commande, type_conge
from leave.models import AvailableLeave

JOUR = "2027-06-01"


def attribuer_tout(*options):
    return commande("jed_conges_attribution", "--date", JOUR, *options)


def codes(employe):
    from jed_conges.models import RegleTypeConge

    types = AvailableLeave.objects.filter(employee_id=employe).values_list("leave_type_id", flat=True)
    return set(RegleTypeConge.objects.filter(type_conge__in=types).values_list("code", flat=True))


TOUS = {"CA", "REL", "PF", "MAL", "AT", "SYN", "ABS", "CSS", "VEU", "REC"}


class AttributionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.monde = Monde()
        commande("jed_conges_parametrage")

    def test_un_permanent_recoit_tous_les_types_sauf_la_maternite(self):
        attribuer_tout()
        self.assertEqual(codes(self.monde.agent), TOUS)

    def test_une_permanente_recoit_aussi_la_maternite(self):
        agente = self.monde.employe("Agente", entree=date(2020, 1, 1), sexe="female")
        attribuer_tout()
        self.assertEqual(codes(agente), TOUS | {"MAT"})

    def test_le_solde_de_depart_est_le_droit_du_type_sauf_acquisition_en_fin_de_mois(self):
        attribuer_tout()
        soldes = {
            code: AvailableLeave.objects.get(employee_id=self.monde.agent, leave_type_id=type_conge(code))
            for code in ("CA", "PF", "REC")
        }
        # Congé annuel : crédité le dernier jour du mois, après le mois de service (section 8, cas 11).
        self.assertEqual(soldes["CA"].available_days, 0)
        self.assertEqual(soldes["CA"].assigned_date, date(2027, 6, 1))
        self.assertEqual(soldes["CA"].reset_date, date(2027, 6, 30))
        self.assertEqual(soldes["PF"].available_days, 15)
        self.assertEqual(soldes["REC"].available_days, 0)

    def test_pas_de_permission_familiale_avant_six_mois(self):
        recent = self.monde.employe("Recent", entree=date(2027, 2, 1))
        confirme = self.monde.employe("Confirme", entree=date(2026, 12, 1))
        attribuer_tout()
        self.assertEqual(codes(recent), TOUS - {"PF"})
        self.assertEqual(codes(confirme), TOUS)

    def test_sans_date_d_entree_le_conge_annuel_mais_ni_reliquat_ni_permission(self):
        # Section 8, point 6 : l'agent acquiert son congé annuel ; reliquat et majorations attendent la date.
        sans_date = self.monde.employe("Sansdate")
        rapport = attribuer_tout()
        self.assertEqual(codes(sans_date), TOUS - {"REL", "PF"})
        self.assertIn("sans date d'entrée : 1", rapport)

    def test_un_vacataire_ne_recoit_rien(self):
        vacataire = self.monde.employe("Vacataire", emploi="Vacataire", entree=date(2020, 1, 1))
        rapport = attribuer_tout()
        self.assertEqual(codes(vacataire), set())
        self.assertIn("Vacataire : 1", rapport)

    @override_settings(JED_CONGES_TYPES_EMPLOI=["Permanent", "Vacataire"])
    def test_la_decision_d2_est_un_reglage(self):
        vacataire = self.monde.employe("Vacataire", emploi="Vacataire", entree=date(2020, 1, 1))
        attribuer_tout()
        self.assertEqual(codes(vacataire), TOUS)

    def test_un_stagiaire_ne_recoit_que_l_absence_autorisee(self):
        stagiaire = self.monde.employe("Stagiaire", emploi="Stagiaire", entree=date(2027, 1, 1))
        attribuer_tout()
        self.assertEqual(codes(stagiaire), {"ABS"})

    def test_un_agent_inactif_ne_recoit_rien(self):
        parti = self.monde.employe("Parti", entree=date(2020, 1, 1))
        type(parti).objects.filter(pk=parti.pk).update(is_active=False)
        attribuer_tout()
        self.assertEqual(codes(parti), set())

    def test_un_second_passage_ne_double_rien_et_ne_touche_pas_aux_soldes(self):
        attribuer_tout()
        solde = AvailableLeave.objects.get(employee_id=self.monde.agent, leave_type_id=type_conge("CA"))
        solde.available_days = 7.5
        solde.save()
        nombre = AvailableLeave.objects.count()
        rapport = attribuer_tout()
        self.assertEqual(AvailableLeave.objects.count(), nombre)
        solde.refresh_from_db()
        self.assertEqual(solde.available_days, 7.5)
        self.assertIn("Attributions créées : 0", rapport)

    def test_l_essai_a_blanc_n_ecrit_rien(self):
        rapport = attribuer_tout("--dry-run")
        self.assertEqual(AvailableLeave.objects.count(), 0)
        self.assertIn("Essai à blanc", rapport)

    def test_le_rapport_ne_nomme_personne(self):
        rapport = attribuer_tout()
        self.assertNotIn("Fictif", rapport)
        self.assertNotIn("exemple.test", rapport)
        self.assertIn("JED_CONGES_TYPES_EMPLOI = Permanent", rapport)
