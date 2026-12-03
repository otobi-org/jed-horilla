"""Majoration du congé annuel pour ancienneté (section 4 et section 9)."""

from datetime import date

from django.core.management.base import CommandError
from django.test import TestCase

from jed_conges.models import MajorationAppliquee
from jed_conges.tests.outils import Monde, attribuer, commande
from leave.models import AvailableLeave


def majorer(*options, au="2027-01-01"):
    return commande("jed_conges_majorations", "--au", au, *options)


class MajorationsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.monde = Monde()
        commande("jed_conges_parametrage")
        cls.soldes = {}
        # Ancienneté au 1er janvier 2027 → jours ajoutés.
        cls.attendus = {9: 0, 10: 1, 14: 1, 15: 2, 16: 2, 20: 3, 24: 3, 25: 7, 30: 7}
        for annees in cls.attendus:
            employe = cls.monde.employe(f"Anc{annees}", entree=date(2027 - annees, 1, 1))
            cls.soldes[annees] = attribuer(employe, "CA", jours=2)

    def jours(self, annees):
        self.soldes[annees].refresh_from_db()
        return self.soldes[annees].total_leave_days - 2

    def test_le_bareme_de_la_ccni(self):
        majorer()
        self.assertEqual({annees: self.jours(annees) for annees in self.attendus}, self.attendus)

    def test_la_veille_de_l_anniversaire_ne_compte_pas(self):
        majorer(au="2026-12-31")
        self.assertEqual(self.jours(10), 0)
        self.assertEqual(self.jours(16), 2)

    def test_une_seule_majoration_par_annee(self):
        majorer()
        rapport = majorer(au="2027-06-30")
        self.assertEqual(self.jours(16), 2)
        self.assertIn("Majorations appliquées : 0", rapport)
        self.assertEqual(MajorationAppliquee.objects.filter(annee=2027).count(), 8)

    def test_l_annee_suivante_ajoute_de_nouveau(self):
        majorer()
        majorer(au="2028-01-01")
        self.assertEqual(self.jours(16), 4)
        self.assertEqual(self.jours(9), 1)  # dix ans en 2028

    def test_l_essai_a_blanc_n_ecrit_rien(self):
        rapport = majorer("--dry-run")
        self.assertEqual(self.jours(16), 0)
        self.assertEqual(MajorationAppliquee.objects.count(), 0)
        self.assertIn("Essai à blanc", rapport)
        self.assertIn("Majorations appliquées : 8", rapport)

    def test_un_agent_sans_date_d_entree_est_compte_a_part(self):
        attribuer(self.monde.employe("Sansdate"), "CA", jours=2)
        rapport = majorer()
        self.assertIn("sans date d'entrée : 1", rapport)

    def test_la_date_d_appreciation_est_obligatoire(self):
        with self.assertRaises(CommandError):
            commande("jed_conges_majorations")

    def test_avant_l_entree_en_vigueur_du_bareme_rien_n_est_applique(self):
        with self.assertRaises(CommandError):
            majorer(au="2026-01-01")

    def test_le_rapport_ne_nomme_personne(self):
        rapport = majorer()
        self.assertNotIn("Fictif", rapport)
        self.assertNotIn("Anc16", rapport)
        self.assertIn("JED_CONGES_MAJORATION_MERES", rapport)
        self.assertEqual(AvailableLeave.objects.filter(pk=self.soldes[16].pk).count(), 1)
