"""
Import complet du personnel, de bout en bout, sur les cas de référence fictifs
(tests/cas_reference/personnel/attendus.md).
"""

import copy
import tempfile
from datetime import date, timedelta
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from base.models import Company, Department, EmployeeType, JobPosition, JobRole
from employee.models import Employee, EmployeeBankDetails, EmployeeWorkInformation
from jed_reprise.tests import cas_reference
from jed_socle import regles
from jed_socle.models import Categorie, ContratSocle, Convention, DossierSocle, Echelon, TypeContrat, TypePiece
from leave.models import AvailableLeave
from payroll.models.models import Contract

AUJOURD_HUI = date.today()
VALEURS_DU_FICHIER = ("Alpha", "Charlie", "exemple.test", "IP-S01", "PIECE-S", "SN-TEST", "Fictive")


def jour(n):
    return AUJOURD_HUI + timedelta(days=n)


def contrats(badge):
    return list(Contract.objects.entire().filter(employee_id__badge_id=badge).order_by("contract_start_date"))


@override_settings(JED_CONGES_TYPES_EMPLOI=["Permanent"], JED_CONGES_TYPES_EMPLOI_STAGIAIRES=["Stagiaire"])
class ImportPersonnelTests(TestCase):
    def setUp(self):
        sortie = StringIO()
        self.societe = Company.objects.create(company="Société Test", hq=True)
        self.postes = {}
        for departement, postes in (("Direction", ("Directrice", "Assistante de direction")),
                                    ("Programmes", ("Chargé de programme", "Animateur"))):
            dep = Department.objects.create(department=departement)
            dep.company_id.add(self.societe)
            for poste in postes:
                self.postes[poste] = JobPosition.objects.create(job_position=poste, department_id=dep)
        self.role = JobRole.objects.create(job_role="Animation", job_position_id=self.postes["Animateur"])
        self.emplois = {}
        for nom in ("Permanent", "Vacataire", "Stagiaire"):
            self.emplois[nom] = EmployeeType.objects.create(employee_type=nom)
        call_command("jed_socle_parametrage", stdout=sortie)
        call_command("jed_conges_parametrage", stdout=sortie)
        convention = Convention.objects.create(code="CF", libelle="Convention fictive")
        c1 = Categorie.objects.create(convention=convention, code="C1", libelle="Catégorie un")
        Categorie.objects.create(convention=convention, code="C5", libelle="Catégorie cinq", cadre=True)
        for code in ("1", "2"):
            Echelon.objects.create(categorie=c1, code=code, libelle=f"Échelon {code}")

        # État de Horilla avant l'import (attendus.md).
        self.lima = self.agent_existant("T-S12", "Lima", "Animateur", "Permanent", role=self.role)
        self.coquille = contrats("T-S12")
        self.mike = self.agent_existant("T-S13", "Mike", "Animateur", "Vacataire")
        Contract.objects.entire().filter(employee_id=self.mike).delete()
        self.november = self.agent_existant("T-S14", "November", "Animateur", "Permanent")
        vrai = contrats("T-S14")[0]
        vrai.contract_start_date = jour(-2000)
        vrai.save()
        ContratSocle.objects.create(contrat=vrai, type_contrat=TypeContrat.objects.get(code="CDI"))

        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.dossier = Path(dossier.name)

    def agent_existant(self, badge, prenom, poste, emploi, role=None):
        agent = Employee.objects.create(badge_id=badge, employee_first_name=prenom, employee_last_name="AVANT",
                                        email=f"{badge.lower()}@exemple.test", phone="+221000000099",
                                        gender="female")
        info, _c = EmployeeWorkInformation.objects.get_or_create(employee_id=agent)
        info.job_position_id = self.postes[poste]
        info.department_id = self.postes[poste].department_id
        info.employee_type_id = self.emplois[emploi]
        info.job_role_id = role
        info.company_id = self.societe
        info.date_joining = jour(-3000)
        info.save()
        return agent

    def classeur(self, contenu=None):
        chemin = self.dossier / "personnel.xlsx"
        return cas_reference.ecrire_classeur(chemin, contenu or cas_reference.feuilles(AUJOURD_HUI))

    def importer(self, *options, contenu=None):
        sortie = StringIO()
        call_command("jed_import_personnel", str(self.classeur(contenu)), *options, stdout=sortie,
                     stderr=StringIO())
        return sortie.getvalue()

    def sans_valeur(self, texte):
        for valeur in VALEURS_DU_FICHIER:
            self.assertNotIn(valeur, texte)

    # --- attendus.md -----------------------------------------------------------

    def test_resultats_attendus(self):
        rapport = self.importer()
        self.sans_valeur(rapport)
        self.assertIn("Agents créés : 3", rapport)
        self.assertIn("Agents réécrits : 2", rapport)
        self.assertIn("Agents désactivés : 1", rapport)
        self.assertIn("Contrats en attente de décision des RH : 1", rapport)
        self.assertIn("Anomalies : 0", rapport)

        alpha = Employee.objects.get(badge_id="T-S01")
        info = alpha.employee_work_info
        self.assertEqual((alpha.employee_first_name, alpha.gender, alpha.marital_status), ("Alpha", "female", "married"))
        self.assertEqual((info.job_position_id, info.reporting_manager_id, info.date_joining),
                         (self.postes["Directrice"], None, jour(-3650)))
        self.assertEqual(alpha.employee_user_id.username, "t-s01@exemple.test")
        self.assertEqual(EmployeeBankDetails.objects.get(employee_id=alpha).account_number, "SN-TEST-0001")
        dossier = DossierSocle.objects.get(employe_id=alpha.pk)
        self.assertEqual((dossier.numero_ipres, dossier.categorie.code, dossier.situation, dossier.enfants_a_charge),
                         ("IP-S01", "C5", regles.MARIE, 0))
        (cdi,) = contrats("T-S01")
        self.assertEqual((cdi.contract_status, cdi.contract_start_date, cdi.contract_end_date, cdi.wage),
                         ("active", jour(-3650), None, 0))
        complement = ContratSocle.objects.get(contrat_id=cdi.pk)
        self.assertEqual((complement.type_contrat.code, complement.fin_essai, complement.depose_inspection_le),
                         ("CDI", jour(-3560), jour(-3640)))

        premier, second = contrats("T-S03")
        self.assertEqual((premier.contract_status, second.contract_status), ("expired", "active"))
        self.assertEqual(ContratSocle.objects.get(contrat_id=second.pk).contrat_precedent_id, premier.pk)
        self.assertEqual(ContratSocle.objects.get(contrat_id=second.pk).rang_renouvellement, 1)
        self.assertEqual(Employee.objects.get(badge_id="T-S03").employee_work_info.reporting_manager_id, alpha)

        self.assertEqual(contrats("T-S07"), [])

        lima = Employee.objects.get(badge_id="T-S12")
        self.assertEqual((lima.employee_work_info.job_position_id, lima.employee_work_info.job_role_id,
                          lima.marital_status), (self.postes["Assistante de direction"], None, "divorced"))
        (unique,) = contrats("T-S12")
        self.assertEqual(unique.pk, self.coquille[0].pk)
        self.assertEqual((unique.contract_start_date, unique.contract_status), (jour(-800), "active"))

        mike = Employee.objects.get(badge_id="T-S13")
        self.assertEqual(mike.employee_work_info.employee_type_id, self.emplois["Permanent"])
        self.assertTrue(DossierSocle.objects.get(employe_id=mike.pk).conjoint_sans_revenu)
        self.assertTrue(AvailableLeave.objects.filter(employee_id=mike).exists())
        self.assertFalse(AvailableLeave.objects.filter(employee_id__badge_id="T-S07").exists())

        november = Employee.objects.entire().get(badge_id="T-S14")
        self.assertFalse(november.is_active)
        self.assertFalse(november.employee_user_id.is_active)
        self.assertEqual(len(contrats("T-S14")), 1)

    def test_second_import_ne_change_rien(self):
        self.importer()
        avant = (Contract.objects.entire().count(), DossierSocle.objects.count(), AvailableLeave.objects.count())
        rapport = self.importer()
        self.assertIn("Agents créés : 0", rapport)
        self.assertIn("Agents réécrits : 0", rapport)
        self.assertIn("Agents inchangés : 5", rapport)
        self.assertIn("Agents désactivés : 0", rapport)
        self.assertEqual(avant, (Contract.objects.entire().count(), DossierSocle.objects.count(),
                                 AvailableLeave.objects.count()))

    def test_essai_a_blanc_n_ecrit_rien(self):
        rapport = self.importer("--simuler")
        self.assertIn("Essai à blanc", rapport)
        self.assertIn("Agents créés : 3", rapport)
        self.assertFalse(Employee.objects.entire().filter(badge_id="T-S01").exists())
        self.assertTrue(Employee.objects.get(badge_id="T-S14").is_active)
        self.assertEqual(len(contrats("T-S12")), 1)
        self.assertIsNone(contrats("T-S12")[0].contract_end_date)
        self.assertFalse(DossierSocle.objects.exists())

    def test_s16_fichier_fautif_rien_n_est_ecrit(self):
        contenu = copy.deepcopy(cas_reference.feuilles(AUJOURD_HUI))
        entetes, agents = contenu["Agents"]
        agents.append(dict(next(l for l in agents if l["Matricule"] == "T-S03")))
        next(l for l in agents if l["Matricule"] == "T-S12")["Responsable (matricule)"] = "T-INCONNU"
        with self.assertRaises(CommandError) as erreur:
            self.importer(contenu=contenu)
        self.sans_valeur(str(erreur.exception))
        self.assertIn("T-S03 matricule", str(erreur.exception))
        self.assertFalse(Employee.objects.entire().filter(badge_id="T-S01").exists())
        self.assertTrue(Employee.objects.get(badge_id="T-S14").is_active)

    def test_case_vide_efface(self):
        self.importer()
        contenu = copy.deepcopy(cas_reference.feuilles(AUJOURD_HUI))
        alpha = next(l for l in contenu["Agents"][1] if l["Matricule"] == "T-S01")
        alpha.update({"Adresse": "", "Banque": "", "Agence": "", "Numéro de compte (RIB)": "", "Code banque": ""})
        next(l for l in contenu["Dossier JED"][1] if l["Matricule"] == "T-S01")["N° CSS"] = ""
        self.importer(contenu=contenu)
        agent = Employee.objects.get(badge_id="T-S01")
        self.assertIn(agent.address, (None, ""))
        self.assertFalse(EmployeeBankDetails.objects.filter(employee_id=agent).exists())
        self.assertIsNone(DossierSocle.objects.get(employe_id=agent.pk).numero_css)

    def test_veuvage_saisi_a_l_ecran_non_ecrase(self):
        self.importer()
        DossierSocle.objects.filter(employe_id=Employee.objects.get(badge_id="T-S03").pk).update(
            situation=regles.VEUF)
        rapport = self.importer()
        self.assertEqual(DossierSocle.objects.get(employe_id=Employee.objects.get(badge_id="T-S03").pk).situation,
                         regles.VEUF)
        self.assertIn("T-S03 situation_jed", rapport)

    def test_contrat_de_horilla_absent_du_fichier_signale_et_garde(self):
        self.importer()
        ancien = Contract.objects.create(contract_name="Ancien", employee_id=Employee.objects.get(badge_id="T-S01"),
                                         contract_start_date=jour(-5000), contract_end_date=jour(-4000), wage=0,
                                         contract_status="expired")
        rapport = self.importer()
        self.assertTrue(Contract.objects.entire().filter(pk=ancien.pk).exists())
        self.assertIn("T-S01 contrats : contrat de Horilla absent du fichier", rapport)

    def test_aucun_contrat_vide_cree_par_horilla(self):
        self.importer()
        self.assertFalse(Contract.objects.entire().filter(employee_id__badge_id__in=["T-S01", "T-S03", "T-S07"],
                                                          contract_end_date__isnull=True)
                         .exclude(contract_name__startswith="CDI").exists())
        self.assertEqual(contrats("T-S07"), [])


class ModeleDuClasseurTests(ImportPersonnelTests):
    """jed_import_personnel_modele : classeur pré-rempli depuis Horilla, hors dépôt."""

    def modele(self, *options):
        sortie = self.dossier / "modele.xlsx"
        texte = StringIO()
        call_command("jed_import_personnel_modele", "--sortie", str(sortie), *options, stdout=texte)
        return sortie, texte.getvalue()

    def test_aller_retour_sans_changement(self):
        self.importer()
        # Une ligne Vacation n'est pas importée : Horilla n'en garde rien ; le registre la redonne.
        registre = self.dossier / "registre.md"
        registre.write_text("## 7. Compléments JED\n\n```csv\nBadge ID,Type de contrat,Fin de contrat\n"
                            "T-S07,Vacation,\n```\n", encoding="utf-8")
        sortie, texte = self.modele("--registre", str(registre))
        self.sans_valeur(texte)
        rapport = StringIO()
        call_command("jed_import_personnel", str(sortie), stdout=rapport, stderr=StringIO())
        rapport = rapport.getvalue()
        self.assertIn("Anomalies : 0", rapport)
        self.assertIn("Agents inchangés : 5", rapport)
        self.assertIn("Contrats créés : 0", rapport)
        self.assertIn("Contrats réécrits : 0", rapport)

    def test_agent_sans_contrat_ligne_a_completer(self):
        self.importer()
        sortie, _t = self.modele()
        with self.assertRaises(CommandError) as erreur:
            call_command("jed_import_personnel", str(sortie), stdout=StringIO(), stderr=StringIO())
        self.assertIn("T-S07 contrats", str(erreur.exception))

    def test_trois_feuilles_et_listes(self):
        import openpyxl

        self.importer()
        sortie, _t = self.modele()
        classeur = openpyxl.load_workbook(sortie)
        for feuille, entetes in (("Agents", None), ("Dossier JED", None), ("Contrats", None)):
            self.assertIn(feuille, classeur.sheetnames)
        from jed_reprise.personnel import FEUILLES

        for feuille, entetes in FEUILLES.items():
            self.assertEqual([c.value for c in classeur[feuille][1]], entetes)
        self.assertIn("Listes", classeur.sheetnames)
        self.assertIn("Mode d'emploi", classeur.sheetnames)
        badges = [classeur["Agents"].cell(r, 1).value for r in range(2, classeur["Agents"].max_row + 1)]
        self.assertEqual(sorted(badges), ["T-S01", "T-S03", "T-S07", "T-S12", "T-S13"])  # agents actifs
        contrats_t_s03 = [r for r in classeur["Contrats"].iter_rows(min_row=2, values_only=True) if r[0] == "T-S03"]
        self.assertEqual(len(contrats_t_s03), 2)

    def test_refuse_le_depot_et_ecrit_en_600(self):
        from django.conf import settings

        with self.assertRaises(CommandError):
            call_command("jed_import_personnel_modele", "--sortie", str(Path(settings.BASE_DIR) / "x.xlsx"),
                         stdout=StringIO())
        sortie, _t = self.modele()
        self.assertEqual(sortie.stat().st_mode & 0o777, 0o600)

    def test_contrat_vide_non_pre_rempli_et_registre(self):
        # Avant tout import : T-S12 n'a qu'un contrat vide, qui n'est pas pré-rempli ; le registre
        # donne le type et la fin, jamais le début.
        registre = self.dossier / "registre.md"
        registre.write_text(
            "## 7. Compléments JED\n\n```csv\nBadge ID,Type de contrat,Fin de contrat\n"
            "T-S12,CDD,2031-12-31\nT-S13,Vacation,\n```\n", encoding="utf-8")
        sortie, texte = self.modele("--registre", str(registre))
        import openpyxl

        lignes = {r[0]: r for r in openpyxl.load_workbook(sortie)["Contrats"].iter_rows(min_row=2, values_only=True)}
        self.assertEqual(lignes["T-S12"][1:4], ("CDD", None, "2031-12-31"))
        self.assertEqual(lignes["T-S13"][1], "Vacation")
        self.assertIn("Contrats pré-remplis depuis le registre : 2", texte)

    # Les tests hérités de ImportPersonnelTests ne sont pas rejoués ici.
    test_resultats_attendus = test_second_import_ne_change_rien = test_essai_a_blanc_n_ecrit_rien = None
    test_s16_fichier_fautif_rien_n_est_ecrit = test_case_vide_efface = None
    test_veuvage_saisi_a_l_ecran_non_ecrase = test_contrat_de_horilla_absent_du_fichier_signale_et_garde = None
    test_aucun_contrat_vide_cree_par_horilla = None
