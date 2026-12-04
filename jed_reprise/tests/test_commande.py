import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from django.contrib.auth.hashers import identify_hasher

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from base.models import Company, Department, JobPosition, JobRole
from employee.models import Employee, EmployeeWorkInformation
from jed_reprise.tests.donnees_fictives import LIGNES, fichier
from payroll.models.models import Contract


class CommandeRepriseTests(TestCase):
    def setUp(self):
        Company.objects.create(company="Société Test", hq=True)
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.chemin = Path(dossier.name) / "reprise.md"
        self.chemin.write_text(fichier(), encoding="utf-8")

    def lancer(self, *options):
        sortie = StringIO()
        call_command(
            "jed_reprise_employes", str(self.chemin), "--societe", "Société Test",
            *options, stdout=sortie, stderr=StringIO(),
        )
        return sortie.getvalue()

    def fiche(self, badge):
        return EmployeeWorkInformation.objects.get(employee_id__badge_id=badge)

    def test_importe_les_employes_et_leur_organisation(self):
        sortie = self.lancer()
        self.assertEqual(Employee.objects.count(), 5)
        self.assertEqual(Department.objects.count(), 2)
        # 3 postes occupés + 2 postes sans titulaire
        self.assertEqual(JobPosition.objects.count(), 5)
        self.assertEqual(JobRole.objects.count(), 2)
        self.assertIn("Employés créés : 5", sortie)
        self.assertIn("Lignes refusées par l'import : 0", sortie)
        self.assertIn("Permanent : 3", sortie)
        self.assertIn("Atelier : 4", sortie)

    def test_rattache_chacun_a_son_responsable(self):
        self.lancer()
        self.assertIsNone(self.fiche("T-P-001").reporting_manager_id)
        self.assertEqual(self.fiche("T-P-002").reporting_manager_id.badge_id, "T-P-001")
        self.assertEqual(self.fiche("T-V-001").reporting_manager_id.badge_id, "T-P-002")
        self.assertEqual(
            EmployeeWorkInformation.objects.filter(reporting_manager_id__isnull=False).count(), 3
        )

    def test_poste_role_type_et_societe(self):
        self.lancer()
        fiche = self.fiche("T-P-003")
        self.assertEqual(fiche.department_id.department, "Atelier")
        self.assertEqual(fiche.job_position_id.job_position, "Formateur")
        self.assertEqual(fiche.job_role_id.job_role, "Soudure")
        self.assertEqual(fiche.employee_type_id.employee_type, "Permanent")
        self.assertEqual(fiche.company_id.company, "Société Test")
        self.assertIsNone(self.fiche("T-V-002").job_position_id)

    def test_date_d_entree_vide_reste_vide(self):
        self.lancer()
        self.assertEqual(str(self.fiche("T-P-002").date_joining), "2015-06-01")
        self.assertEqual(str(self.fiche("T-P-002").contract_end_date), "2028-12-31")
        self.assertIsNone(self.fiche("T-P-003").date_joining)
        self.assertIsNone(self.fiche("T-V-001").date_joining)

    def test_mot_de_passe_initial_inutilisable_par_le_telephone(self):
        self.lancer()
        for employe in Employee.objects.all():
            utilisateur = employe.employee_user_id
            # Lève ValueError si le mot de passe est stocké en clair.
            identify_hasher(utilisateur.password)
            self.assertFalse(utilisateur.check_password("+221000000000"))

    def test_mot_de_passe_reste_en_clair_import_annule(self):
        with mock.patch("employee.methods.methods.set_initial_password"):
            with self.assertRaises(CommandError):
                self.lancer()
        self.assertEqual(Employee.objects.count(), 0)

    def test_aucun_contrat_de_paie_n_est_garde(self):
        sortie = self.lancer()
        self.assertEqual(Contract.objects.count(), 0)
        self.assertIn("Contrats créés par Horilla puis supprimés : 5", sortie)

    def test_contrat_existant_conserve(self):
        self.lancer()
        employe = Employee.objects.get(badge_id="T-P-001")
        Contract.objects.create(
            contract_name="Contrat fictif", employee_id=employe,
            contract_start_date="2020-01-01", wage=1,
        )
        autre = LIGNES[0].replace("T-P-001", "T-P-009").replace("alpha.test", "golf.test").replace("Alpha", "Golf")
        self.chemin.write_text(fichier(lignes=[autre], postes=[]), encoding="utf-8")
        self.lancer()
        self.assertEqual(Contract.objects.count(), 1)

    def test_ne_supprime_que_les_contrats_crees_par_l_import(self):
        from jed_reprise.management.commands.jed_reprise_employes import (
            supprimer_contrats_crees,
        )

        self.lancer()
        employe = Employee.objects.get(badge_id="T-P-001")
        avant = Contract.objects.create(
            contract_name="Contrat fictif d'avant", employee_id=employe,
            contract_start_date="2020-01-01", wage=1, contract_status="active",
        )
        Contract.objects.create(
            contract_name="Contrat fictif créé par l'import", employee_id=employe,
            contract_start_date="2021-01-01", wage=0,
        )
        self.assertEqual(supprimer_contrats_crees(["T-P-001"], {avant.pk}), 1)
        self.assertEqual(list(Contract.objects.values_list("pk", flat=True)), [avant.pk])

    def test_responsable_rattache_a_un_homonyme_annule_l_import(self):
        # Horilla cherche le responsable par « prénom nom » dans toute la base.
        from employee.methods import methods as horilla

        homonyme = Employee.objects.create(
            badge_id="T-X-001", employee_first_name="Alpha", employee_last_name="TEST",
            email="homonyme@exemple.test", phone="+221000000001",
        )
        recherche = horilla.optimize_reporting_manager_lookup

        def recherche_qui_prend_l_homonyme():
            return {**recherche(), "Alpha TEST": homonyme}

        with mock.patch(
            "employee.methods.methods.optimize_reporting_manager_lookup",
            recherche_qui_prend_l_homonyme,
        ):
            with self.assertRaises(CommandError):
                self.lancer()
        self.assertEqual(list(Employee.objects.values_list("badge_id", flat=True)), ["T-X-001"])

    def test_ecart_sur_les_employes_sans_poste(self):
        from jed_reprise.management.commands.jed_reprise_employes import Command

        rapport = {
            "lignes": 5, "employes_du_fichier": 5,
            "avec_responsable": 3, "responsables_attendus": 3,
            "responsables_differents": 0,
            "avec_role": 2, "roles_attendus": 2,
            "sans_poste": 1, "sans_poste_attendus": 1,
            "mots_de_passe_en_clair": 0,
        }
        self.assertEqual(Command()._ecarts(rapport), [])
        ecarts = Command()._ecarts({**rapport, "sans_poste": 4})
        self.assertEqual(ecarts, ["employés sans poste : 4, attendu 1"])
        ecarts = Command()._ecarts({**rapport, "responsables_differents": 2})
        self.assertEqual(ecarts, ["responsables différents de ceux du fichier : 2, attendu 0"])

    def test_ecart_avec_l_attendu_annule_l_import(self):
        with mock.patch("employee.methods.methods.bulk_create_job_role_import"):
            with self.assertRaises(CommandError):
                self.lancer()
        self.assertEqual(Employee.objects.count(), 0)
        self.assertEqual(Department.objects.count(), 0)

    def test_simulation_ne_garde_rien(self):
        sortie = self.lancer("--simuler")
        self.assertIn("Employés créés : 5", sortie)
        self.assertEqual(Employee.objects.count(), 0)
        self.assertEqual(Department.objects.count(), 0)

    def test_societe_absente(self):
        Company.objects.all().delete()
        with self.assertRaises(CommandError):
            self.lancer()
        self.assertEqual(Employee.objects.count(), 0)

    def test_fichier_avec_anomalie_refuse_en_entier(self):
        self.chemin.write_text(fichier(lignes=[LIGNES[0], LIGNES[0]]), encoding="utf-8")
        with self.assertRaises(CommandError):
            self.lancer()
        self.assertEqual(Employee.objects.count(), 0)

    def test_second_passage_refuse_sans_rien_changer(self):
        self.lancer()
        with self.assertRaises(CommandError):
            self.lancer()
        self.assertEqual(Employee.objects.count(), 5)
