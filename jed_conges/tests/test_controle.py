"""Contrôle annuel : 6 jours obligatoires et plafond de report (section 9)."""

import tempfile
from datetime import date, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import CommandError
from django.test import TestCase

from jed_conges.tests.outils import Monde, attribuer, commande, type_conge
from leave.models import LeaveRequest


def controler(*options):
    return commande("jed_conges_controle", "--annee", "2027", *options)


def conge_pris(employe, debut, jours):
    """Un congé annuel approuvé, sans jour férié ni dimanche dans la période."""
    demande = LeaveRequest(
        employee_id=employe,
        leave_type_id=type_conge("CA"),
        start_date=debut,
        end_date=debut + timedelta(days=jours - 1),
        status="approved",
    )
    demande.save()
    return demande


class ControleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.monde = Monde()
        commande("jed_conges_parametrage")
        cls.peu = cls.monde.employe("Peu", entree=date(2020, 1, 1))
        cls.assez = cls.monde.employe("Assez", entree=date(2020, 1, 1))
        cls.plafonne = cls.monde.employe("Plafonne", entree=date(2020, 1, 1))
        for employe in (cls.peu, cls.assez):
            attribuer(employe, "CA", jours=10)
        solde = attribuer(cls.plafonne, "CA", jours=2)
        solde.carryforward_days = 72
        solde.save()
        conge_pris(cls.peu, date(2027, 3, 1), 3)  # lundi à mercredi
        conge_pris(cls.peu, date(2026, 3, 2), 6)  # une autre année
        conge_pris(cls.assez, date(2027, 3, 1), 6)  # lundi à samedi
        conge_pris(cls.plafonne, date(2027, 3, 1), 6)

    def test_les_agents_qui_n_ont_pas_pris_six_jours_sont_comptes(self):
        rapport = controler()
        self.assertIn("Agents avec un solde de congé annuel : 3", rapport)
        self.assertIn("Agents qui ont pris moins de 6 jours en 2027 : 1", rapport)

    def test_les_soldes_au_plafond_de_report_sont_comptes(self):
        rapport = controler()
        self.assertIn("Soldes au plafond de report (72 jours) : 1", rapport)

    def test_un_conge_refuse_ou_demande_ne_compte_pas(self):
        LeaveRequest.objects.filter(employee_id=self.assez).update(status="requested")
        self.assertIn("moins de 6 jours en 2027 : 2", controler())

    def test_le_rapport_ne_nomme_personne(self):
        rapport = controler()
        self.assertNotIn("Fictif", rapport)
        self.assertNotIn("Peu", rapport)

    def test_le_detail_s_ecrit_dans_un_fichier_hors_du_depot(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "controle-conges-2027.csv"
            rapport = controler("--export", str(chemin))
            contenu = chemin.read_text(encoding="utf-8")
        self.assertIn("Peu", contenu)
        self.assertIn("moins de 6 jours", contenu)
        self.assertIn("Plafonne", contenu)
        self.assertNotIn("Assez", contenu)
        self.assertNotIn("Peu", rapport)

    def test_l_export_dans_le_depot_est_refuse(self):
        with self.assertRaises(CommandError):
            controler("--export", str(Path(settings.BASE_DIR) / "docs" / "controle.csv"))
