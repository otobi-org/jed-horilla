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
from jed_reprise.complements import COLONNES, COLONNES_SOCLE
from jed_reprise.tests.donnees_fictives import fichier

NOMS_FICTIFS = ("Alpha", "Bravo", "Charlie", "Echo", "Foxtrot", "TEST", "ESSAI")


class PreparationComplements(TestCase):
    """Agents fictifs et outils communs ; aucun test ici, pour ne rien rejouer deux fois."""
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
                colonne = COLONNES_SOCLE.get(cle) or COLONNES[cle]
                feuille.cell(rang, entetes.index(colonne) + 1).value = valeur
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



class ComplementsTests(PreparationComplements):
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
        self.assertIn("T-V-001 enfants", str(erreur.exception))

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


class CorrectionsDeRelectureTests(PreparationComplements):
    """Points C1 à C9 et remarques de la relecture du 31 décembre 2026."""

    def test_c1_matricule_inconnu_sans_sa_valeur(self):
        self.modele()
        classeur = openpyxl.load_workbook(self.classeur)
        feuille = classeur["Agents"]
        feuille.cell(2, 1).value = "Golf HOTEL 770000000"
        classeur.save(self.classeur)
        sortie = self.importer("--simuler")
        self.assertIn("ligne 2 matricule : inconnu", sortie)
        self.assertNotIn("Golf", sortie)
        self.assertNotIn("770000000", sortie)

    def test_c2_agence_ajoutee_a_une_banque_existante(self):
        agent = self.agent("T-P-001")
        EmployeeBankDetails.objects.create(employee_id=agent, bank_name="Banque A", account_number="1",
                                           any_other_code1="")
        self.modele()
        self.remplir({"T-P-001": {"agence": "Agence Nord"}})
        sortie = self.importer()
        fiche = EmployeeBankDetails.objects.get(employee_id=agent)
        self.assertEqual((fiche.bank_name, fiche.account_number, fiche.branch), ("Banque A", "1", "Agence Nord"))
        self.assertIn("banque : 1 complété(s), 0 inchangé(s), 0 écart(s)", sortie)

    def test_c3_colonne_renommee_refusee(self):
        self.modele()
        classeur = openpyxl.load_workbook(self.classeur)
        feuille = classeur["Agents"]
        entetes = [c.value for c in feuille[1]]
        feuille.cell(1, entetes.index(COLONNES["date_entree"]) + 1).value = "Date d'entree"
        classeur.save(self.classeur)
        with self.assertRaises(CommandError) as erreur:
            self.importer("--simuler")
        self.assertIn("Date d'entrée", str(erreur.exception))

    def test_c3_colonne_en_double_refusee(self):
        self.modele()
        classeur = openpyxl.load_workbook(self.classeur)
        feuille = classeur["Agents"]
        feuille.cell(1, feuille.max_column + 1).value = COLONNES["adresse"]
        classeur.save(self.classeur)
        with self.assertRaises(CommandError):
            self.importer("--simuler")

    def test_c4_banque_trop_longue_et_rib_en_double_sont_des_anomalies(self):
        EmployeeBankDetails.objects.create(employee_id=self.agent("T-P-001"), bank_name="Banque A",
                                           account_number="RIB-1", any_other_code1="")
        self.modele()
        self.remplir({
            "T-P-002": {"banque": "B" * 60, "compte": "RIB-2"},
            "T-P-003": {"banque": "Banque A", "compte": "RIB-1"},
            "T-V-001": {"banque": "Banque A", "compte": "RIB-9"},
            "T-V-002": {"banque": "Banque A", "compte": "RIB-9"},
        })
        sortie = self.importer("--simuler")
        self.assertIn("T-P-002 banque : trop long (50 caractères au plus)", sortie)
        self.assertIn("T-P-003 banque : numéro de compte déjà enregistré pour un autre agent", sortie)
        self.assertIn("T-V-002 banque : numéro de compte en double dans le fichier", sortie)
        self.assertNotIn("RIB-", sortie)

    def test_c5_refuse_un_dossier_d_un_depot_git_et_ecrit_en_600(self):
        import stat
        import subprocess

        depot = self.dossier / "autre-depot"
        depot.mkdir()
        subprocess.run(["git", "init", "-q", str(depot)], check=True)
        with self.assertRaises(CommandError):
            call_command("jed_reprise_modele", "--sortie", str(depot / "x.xlsx"), stdout=StringIO())
        self.modele()
        self.assertEqual(stat.S_IMODE(self.classeur.stat().st_mode), 0o600)

    def test_c6_un_contrat_preexistant_est_garde(self):
        from payroll.models.models import Contract

        agent = self.agent("T-P-003")
        contrat = Contract.objects.create(contract_name="Contrat fictif", employee_id=agent,
                                          contract_start_date=date(2020, 1, 1), wage=1000,
                                          contract_status="active")
        self.modele()
        self.remplir({"T-P-003": {"date_entree": "2018-09-01"}, "T-V-002": {"responsable": "T-P-002"}})
        self.importer()
        self.assertTrue(Contract.objects.entire().filter(pk=contrat.pk).exists())
        self.assertEqual(Contract.objects.entire().count(), 1)

    def test_c7_aucun_historique_de_contrat_ni_salaire_modifie(self):
        from payroll.models.models import Contract

        EmployeeWorkInformation.objects.filter(employee_id__badge_id="T-P-003").update(basic_salary=None)
        historique = Contract.history.model.objects.count()
        self.modele()
        self.remplir({"T-P-003": {"date_entree": "2018-09-01"}})
        sortie = self.importer()
        self.assertIsNone(self.info("T-P-003").basic_salary)
        self.assertEqual(Contract.history.model.objects.count(), historique)
        self.assertNotIn("Contrats de paie créés", sortie)

    def test_c8_remplacer_le_poste_retire_un_role_d_un_autre_poste(self):
        self.assertEqual(self.info("T-P-003").job_role_id.job_role, "Soudure")
        self.modele()
        self.remplir({"T-P-003": {"poste": "Chef d'atelier"}})
        self.importer("--remplacer", "poste")
        info = self.info("T-P-003")
        self.assertEqual(info.job_position_id.job_position, "Chef d'atelier")
        self.assertIsNone(info.job_role_id)

    def test_c9_validation_de_liste_bien_formee_et_bloquante(self):
        self.modele()
        feuille = openpyxl.load_workbook(self.classeur)["Agents"]
        validations = feuille.data_validations.dataValidation
        self.assertEqual(len(validations), 1)
        self.assertFalse(validations[0].formula1.startswith("="))
        self.assertTrue(validations[0].showErrorMessage)

    def test_naissance_comparee_a_la_date_d_entree_deja_en_base(self):
        self.modele()  # T-P-002 est entré le 2015-06-01
        self.remplir({"T-P-002": {"date_naissance": "2005-01-01"}})
        sortie = self.importer("--simuler")
        self.assertIn("T-P-002 date_naissance : moins de 14 ans à la date d'entrée", sortie)

    def test_cycle_de_responsables(self):
        self.modele()  # T-P-002 a pour responsable T-P-001
        self.remplir({"T-P-001": {"responsable": "T-P-002"}})
        sortie = self.importer("--simuler")
        self.assertIn("T-P-001 responsable : cycle de responsables", sortie)

    def test_banque_creee_sans_agence_reste_vide(self):
        self.modele()
        self.remplir({"T-V-002": {"banque": "Banque Fictive", "compte": "SN-1"}})
        self.importer()
        fiche = EmployeeBankDetails.objects.get(employee_id__badge_id="T-V-002")
        self.assertIsNone(fiche.branch)

    def test_le_signal_de_paie_est_rebranche_apres_la_commande(self):
        from payroll.models.models import Contract

        self.modele()
        self.importer("--simuler")
        info = self.info("T-V-002")
        info.save()  # Horilla doit de nouveau créer le contrat automatique
        self.assertTrue(Contract.objects.entire().filter(employee_id__badge_id="T-V-002").exists())


class TroisiemeRelectureTests(PreparationComplements):
    """Points AC1 à AC3 et remarques de la relecture des corrections (31 décembre 2026)."""

    def test_ac1_refus_de_horilla_rapporte_comme_anomalie(self):
        from unittest import mock

        from django.core.exceptions import ValidationError

        self.modele()
        self.remplir({"T-P-003": {"enfants": 2}})
        with mock.patch.object(Employee, "save", side_effect=ValidationError({"children": ["refusé"]})):
            sortie = self.importer("--simuler")
        self.assertIn("T-P-003 enregistrement : refusé par Horilla (champs : children)", sortie)
        self.assertIn("enfants : 0 complété(s)", sortie)

    def test_ac2_remplacer_la_banque_efface_l_ancienne_agence_et_l_ancien_code(self):
        agent = self.agent("T-P-001")
        EmployeeBankDetails.objects.create(employee_id=agent, bank_name="Banque A", branch="Agence X",
                                           account_number="1", any_other_code1="CODE-X")
        self.modele()
        self.remplir({"T-P-001": {"banque": "Banque B", "agence": "", "compte": "2", "code_banque": ""}})
        self.importer("--remplacer", "banque")
        fiche = EmployeeBankDetails.objects.get(employee_id=agent)
        self.assertEqual((fiche.bank_name, fiche.account_number), ("Banque B", "2"))
        self.assertIn(fiche.branch, (None, ""))
        self.assertIn(fiche.any_other_code1, (None, ""))

    def test_ac3_naissance_comparee_a_l_entree_qui_restera_en_base(self):
        self.modele()  # T-P-002 est entré le 2015-06-01 ; une autre date dans le fichier est un écart
        self.remplir({"T-P-002": {"date_entree": "2025-01-01", "date_naissance": "2005-01-01"}})
        sortie = self.importer("--simuler")
        self.assertIn("T-P-002 date_naissance : moins de 14 ans à la date d'entrée", sortie)

    def test_rebranche_aussi_apres_une_annulation_pour_anomalie(self):
        from payroll.models.models import Contract

        self.modele()
        self.remplir({"T-V-001": {"enfants": "deux"}})
        with self.assertRaises(CommandError):
            self.importer()
        info = self.info("T-V-002")
        info.save()
        self.assertTrue(Contract.objects.entire().filter(employee_id__badge_id="T-V-002").exists())

    def test_filet_contrat_apparu_annule_sans_supprimer(self):
        from unittest import mock

        self.modele()
        self.remplir({"T-P-003": {"date_entree": "2018-09-01"}})
        with mock.patch(
            "jed_reprise.management.commands.jed_reprise_complements.contrats_apparus", return_value=1
        ), self.assertRaises(CommandError):
            self.importer()
        self.assertIsNone(self.info("T-P-003").date_joining)

    def test_numero_de_compte_compare_sans_espaces_ni_casse(self):
        EmployeeBankDetails.objects.create(employee_id=self.agent("T-P-001"), bank_name="Banque A",
                                           account_number="sn01 0001", any_other_code1="")
        self.modele()
        self.remplir({"T-P-002": {"banque": "Banque A", "compte": "SN010001"}})
        sortie = self.importer("--simuler")
        self.assertIn("T-P-002 banque : numéro de compte déjà enregistré pour un autre agent", sortie)


class QuatriemeRelectureTests(PreparationComplements):
    """Relecture du commit 2517765be (31 décembre 2026)."""

    def donner_naissance_en_base(self, badge, naissance):
        Employee.objects.filter(badge_id=badge).update(dob=naissance)

    def test_naissance_en_ecart_non_ecrite_ne_bloque_pas(self):
        self.donner_naissance_en_base("T-P-002", date(1980, 1, 1))  # entrée 2015-06-01
        self.modele()
        self.remplir({"T-P-002": {"date_naissance": "2005-01-01"}})
        sortie = self.importer("--simuler")
        self.assertIn("Anomalies : 0", sortie)
        self.assertIn("date_naissance : 0 complété(s), 0 inchangé(s), 1 écart(s)", sortie)

    def test_entree_et_naissance_nouvelles_incoherentes(self):
        self.modele()  # T-P-003 n'a ni entrée ni naissance
        self.remplir({"T-P-003": {"date_entree": "2012-01-01", "date_naissance": "2000-01-01"}})
        sortie = self.importer("--simuler")
        self.assertIn("T-P-003 date_naissance : moins de 14 ans à la date d'entrée", sortie)

    def test_incoherence_deja_en_base_dite_comme_telle(self):
        self.donner_naissance_en_base("T-P-002", date(2010, 1, 1))  # entrée 2015-06-01
        self.modele()
        self.remplir({"T-P-002": {"date_naissance": "1985-01-01"}})  # écart non écrit
        sortie = self.importer("--simuler")
        self.assertIn("T-P-002 date_entree : naissance et entrée déjà incohérentes dans Horilla", sortie)

    def test_meme_compte_ecrit_autrement_n_efface_rien(self):
        agent = self.agent("T-P-001")
        EmployeeBankDetails.objects.create(employee_id=agent, bank_name="Banque A", branch="Agence X",
                                           account_number="sn01 0001", any_other_code1="CODE-C")
        self.modele()
        self.remplir({"T-P-001": {"banque": "Banque A", "agence": "", "compte": "SN010001", "code_banque": ""}})
        sortie = self.importer("--remplacer", "banque")
        fiche = EmployeeBankDetails.objects.get(employee_id=agent)
        self.assertEqual((fiche.branch, fiche.any_other_code1, fiche.account_number),
                         ("Agence X", "CODE-C", "sn01 0001"))
        self.assertIn("banque : 0 complété(s), 1 inchangé(s), 0 écart(s)", sortie)
