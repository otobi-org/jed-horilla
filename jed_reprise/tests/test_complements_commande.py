"""Commandes jed_reprise_modele et jed_reprise_complements, sur des agents fictifs."""

import tempfile
from datetime import date
from io import StringIO
from pathlib import Path

import openpyxl
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from base.models import Company
from employee.models import Employee, EmployeeBankDetails, EmployeeWorkInformation
from jed_reprise.complements import COLONNES
from jed_reprise.tests.donnees_fictives import fichier

NOMS_FICTIFS = ("Alpha", "Bravo", "Charlie", "Echo", "Foxtrot", "TEST", "ESSAI")


class ComplementsTests(TestCase):
    def setUp(self):
        Company.objects.create(company="Société Test", hq=True)
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.dossier = Path(dossier.name)
        reprise = self.dossier / "reprise.md"
        reprise.write_text(fichier(), encoding="utf-8")
        call_command("jed_reprise_employes", str(reprise), "--societe", "Société Test",
                     stdout=StringIO(), stderr=StringIO())
        self.classeur = self.dossier / "complements.xlsx"

    # --- outils ---------------------------------------------------------------

    def modele(self, *options):
        sortie = StringIO()
        call_command("jed_reprise_modele", "--sortie", str(self.classeur), *options, stdout=sortie)
        return sortie.getvalue()

    def remplir(self, valeurs_par_badge):
        """Écrit des valeurs dans le modèle, par matricule et clé de colonne."""
        classeur = openpyxl.load_workbook(self.classeur)
        feuille = classeur["Agents"]
        entetes = [cellule.value for cellule in feuille[1]]
        for rang in range(2, feuille.max_row + 1):
            badge = feuille.cell(rang, entetes.index("Matricule") + 1).value
            for cle, valeur in valeurs_par_badge.get(badge, {}).items():
                feuille.cell(rang, entetes.index(COLONNES[cle]) + 1).value = valeur
        classeur.save(self.classeur)

    def importer(self, *options, source=None):
        sortie = StringIO()
        call_command("jed_reprise_complements", str(source or self.classeur), *options, stdout=sortie,
                     stderr=StringIO())
        return sortie.getvalue()

    def info(self, badge):
        return EmployeeWorkInformation.objects.get(employee_id__badge_id=badge)

    def agent(self, badge):
        return Employee.objects.get(badge_id=badge)

    def sans_nom(self, texte):
        for nom in NOMS_FICTIFS:
            self.assertNotIn(nom, texte)

    # --- modèle ---------------------------------------------------------------

    def test_modele_une_ligne_par_agent_actif_et_valeurs_pre_remplies(self):
        sortie = self.modele()
        feuille = openpyxl.load_workbook(self.classeur)["Agents"]
        entetes = [cellule.value for cellule in feuille[1]]
        for colonne in COLONNES.values():
            self.assertIn(colonne, entetes)
        for futur in ("N° IPRES", "N° CSS", "Matricule du registre", "Catégorie"):
            self.assertIn(futur, entetes)
        lignes = {feuille.cell(r, 1).value: r for r in range(2, feuille.max_row + 1)}
        self.assertEqual(set(lignes), {"T-P-001", "T-P-002", "T-P-003", "T-V-001", "T-V-002"})
        rang = lignes["T-P-002"]
        self.assertEqual(feuille.cell(rang, entetes.index(COLONNES["date_entree"]) + 1).value, "2015-06-01")
        self.assertEqual(feuille.cell(rang, entetes.index(COLONNES["responsable"]) + 1).value, "T-P-001")
        # « célibataire » par défaut de Horilla : pas une donnée, pas pré-remplie.
        self.assertIn(feuille.cell(rang, entetes.index(COLONNES["situation"]) + 1).value, (None, ""))
        self.assertIn("Listes", openpyxl.load_workbook(self.classeur).sheetnames)
        self.assertIn("Agents : 5", sortie)
        self.sans_nom(sortie)

    def test_modele_refuse_un_chemin_dans_le_depot(self):
        from django.conf import settings

        with self.assertRaises(CommandError):
            call_command("jed_reprise_modele", "--sortie", str(Path(settings.BASE_DIR) / "x.xlsx"),
                         stdout=StringIO())

    def test_modele_pre_remplit_les_naissances_du_registre(self):
        registre = self.dossier / "registre.md"
        registre.write_text(
            "## 7. Compléments JED\n\n```csv\nBadge ID,Date de naissance\nT-P-003,1985-02-03\n```\n",
            encoding="utf-8")
        self.modele("--registre", str(registre))
        feuille = openpyxl.load_workbook(self.classeur)["Agents"]
        entetes = [cellule.value for cellule in feuille[1]]
        valeurs = {feuille.cell(r, 1).value: feuille.cell(r, entetes.index(COLONNES["date_naissance"]) + 1).value
                   for r in range(2, feuille.max_row + 1)}
        self.assertEqual(valeurs["T-P-003"], "1985-02-03")
        self.assertIn(valeurs["T-P-001"], (None, ""))

    # --- import ---------------------------------------------------------------

    def test_complete_les_donnees_absentes(self):
        self.modele()
        self.remplir({
            "T-P-003": {"date_entree": "2018-09-01", "date_naissance": "1985-02-03", "situation": "Marié(e)",
                        "enfants": 2, "adresse": "Quartier C"},
            "T-V-002": {"responsable": "T-P-002", "poste": "Formateur",
                        "banque": "Banque Fictive", "compte": "SN000 0001", "agence": "Agence A"},
        })
        sortie = self.importer()
        self.assertEqual(self.info("T-P-003").date_joining, date(2018, 9, 1))
        agent = self.agent("T-P-003")
        self.assertEqual((agent.dob, agent.marital_status, agent.children, agent.address),
                         (date(1985, 2, 3), "married", 2, "Quartier C"))
        self.assertEqual(self.info("T-V-002").reporting_manager_id.badge_id, "T-P-002")
        self.assertEqual(self.info("T-V-002").job_position_id.job_position, "Formateur")
        banque = EmployeeBankDetails.objects.get(employee_id__badge_id="T-V-002")
        self.assertEqual((banque.bank_name, banque.account_number, banque.branch),
                         ("Banque Fictive", "SN000 0001", "Agence A"))
        self.assertIn("Anomalies : 0", sortie)
        self.assertIn("date_entree : 1 complété(s)", sortie)
        self.sans_nom(sortie)
        self.assertNotIn("SN000", sortie)

    def test_valeur_deja_identique_inchangee(self):
        self.modele()  # pré-remplit la date d'entrée de T-P-002
        sortie = self.importer()
        self.assertIn("date_entree : 0 complété(s), 2 inchangé(s), 0 écart(s)", sortie)

    def test_ecart_compte_sans_ecraser_puis_remplacer(self):
        self.modele()
        self.remplir({"T-P-002": {"date_entree": "2016-01-01"}})
        sortie = self.importer()
        self.assertEqual(self.info("T-P-002").date_joining, date(2015, 6, 1))
        self.assertIn("1 écart(s)", sortie)
        self.assertIn("T-P-002 date_entree", sortie)
        self.assertNotIn("2016-01-01", sortie)
        self.assertNotIn("2015-06-01", sortie)
        self.importer("--remplacer", "date_entree")
        self.assertEqual(self.info("T-P-002").date_joining, date(2016, 1, 1))

    def test_celibataire_par_defaut_remplace(self):
        self.assertEqual(self.agent("T-P-001").marital_status, "single")
        self.modele()
        self.remplir({"T-P-001": {"situation": "Divorcé(e)"}})
        self.importer()
        self.assertEqual(self.agent("T-P-001").marital_status, "divorced")

    def test_essai_a_blanc_n_ecrit_rien(self):
        self.modele()
        self.remplir({"T-P-003": {"date_entree": "2018-09-01", "enfants": 1}})
        sortie = self.importer("--simuler")
        self.assertIsNone(self.info("T-P-003").date_joining)
        self.assertIsNone(self.agent("T-P-003").children)
        self.assertIn("Essai à blanc", sortie)
        self.assertIn("date_entree : 1 complété(s)", sortie)

    def test_une_anomalie_annule_tout(self):
        self.modele()
        self.remplir({"T-P-003": {"date_entree": "2018-09-01"}, "T-V-001": {"enfants": "deux"}})
        with self.assertRaises(CommandError) as erreur:
            self.importer()
        self.assertIsNone(self.info("T-P-003").date_joining)
        self.assertIn("T-V-001 enfants", str(erreur.exception) + "")

    def test_essai_a_blanc_liste_les_anomalies_sans_valeur(self):
        self.modele()
        self.remplir({"T-V-001": {"enfants": "deux", "responsable": "T-V-001"}})
        sortie = self.importer("--simuler")
        self.assertIn("Anomalies : 2", sortie)
        self.assertIn("T-V-001 enfants : nombre entier attendu", sortie)
        self.assertNotIn("deux", sortie)

    def test_matricule_en_double(self):
        self.modele()
        classeur = openpyxl.load_workbook(self.classeur)
        feuille = classeur["Agents"]
        feuille.append([cellule.value for cellule in feuille[2]])
        classeur.save(self.classeur)
        sortie = self.importer("--simuler")
        self.assertIn("matricule : en double", sortie)

    def test_champs_limite_l_import(self):
        self.modele()
        self.remplir({"T-P-003": {"date_entree": "2018-09-01", "date_naissance": "1985-02-03"}})
        self.importer("--champs", "date_naissance")
        self.assertEqual(self.agent("T-P-003").dob, date(1985, 2, 3))
        self.assertIsNone(self.info("T-P-003").date_joining)

    def test_naissances_depuis_le_registre(self):
        registre = self.dossier / "registre.md"
        registre.write_text(
            "## 7. Compléments JED\n\n```csv\nBadge ID,Date de naissance\nT-P-003,1985-02-03\nT-P-001,\n```\n",
            encoding="utf-8")
        sortie = self.importer("--registre", source=registre)
        self.assertEqual(self.agent("T-P-003").dob, date(1985, 2, 3))
        self.assertIsNone(self.agent("T-P-001").dob)
        self.assertIn("date_naissance : 1 complété(s)", sortie)

    def test_banque_existante_differente_est_un_ecart(self):
        agent = self.agent("T-P-001")
        EmployeeBankDetails.objects.create(employee_id=agent, bank_name="Banque A", account_number="1",
                                           any_other_code1="")
        self.modele()
        self.remplir({"T-P-001": {"banque": "Banque B", "compte": "2"}})
        sortie = self.importer()
        self.assertEqual(EmployeeBankDetails.objects.get(employee_id=agent).bank_name, "Banque A")
        self.assertIn("T-P-001 banque", sortie)

    def test_aucun_contrat_de_paie_cree(self):
        # Horilla crée un contrat à salaire 0 quand on enregistre la situation d'un agent sans contrat.
        from payroll.models.models import Contract

        avant = Contract.objects.entire().count()
        self.modele()
        self.remplir({"T-P-003": {"date_entree": "2018-09-01"}, "T-V-002": {"responsable": "T-P-002"}})
        self.importer()
        self.assertEqual(self.info("T-P-003").date_joining, date(2018, 9, 1))
        self.assertEqual(Contract.objects.entire().count(), avant)
