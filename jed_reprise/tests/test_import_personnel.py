"""
Import complet du personnel, de bout en bout, sur les cas de référence fictifs
(tests/cas_reference/personnel/attendus.md).
"""

import copy
import tempfile
from datetime import date, timedelta
from io import StringIO
from pathlib import Path

from django.core.exceptions import ValidationError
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

    def test_listes_acceptees_par_l_import_et_justificatifs_sans_date(self):
        import openpyxl

        self.importer()
        DossierSocle.objects.filter(employe_id=Employee.objects.get(badge_id="T-S03").pk).update(
            justificatifs_recus=True, justificatifs_le=None)
        sortie, texte = self.modele()
        listes = openpyxl.load_workbook(sortie)["Listes"]
        colonne = [c.value for c in listes[1]].index("Type de contrat") + 1
        valeurs = {listes.cell(r, colonne).value for r in range(2, listes.max_row + 1)} - {None, ""}
        self.assertTrue({"Prestation", "Vacation"} <= valeurs)
        self.assertFalse(any("(" in v for v in valeurs))
        self.assertIn("Dossiers « justificatifs reçus » sans date (décochés à l'import si la date reste vide) : 1",
                      texte)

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


class RelectureImportTests(ImportPersonnelTests):
    """Points de la relecture et décisions du chef de projet du 1er janvier 2027."""

    def contenu(self):
        return copy.deepcopy(cas_reference.feuilles(AUJOURD_HUI))

    def ligne(self, contenu, feuille, badge, rang=0):
        return [l for l in contenu[feuille][1] if l["Matricule"] == badge][rang]

    def echec(self, *options, contenu=None):
        with self.assertRaises(CommandError) as erreur:
            self.importer(*options, contenu=contenu)
        return str(erreur.exception)

    # C1 : contrat en cours de Horilla absent du fichier : bloqué, message clair, rien d'écrit.
    def test_contrat_en_cours_absent_du_fichier_bloque(self):
        self.importer()
        contenu = self.contenu()
        second = self.ligne(contenu, "Contrats", "T-S03", 1)
        contenu["Contrats"][1].remove(second)
        message = self.echec(contenu=contenu)
        self.assertIn("T-S03 contrats : contrat en cours dans Horilla du", message)
        self.assertEqual([c.contract_status for c in contrats("T-S03")], ["expired", "active"])

    # C2 : date de début corrigée au second import : le même contrat est réécrit.
    def test_date_de_debut_corrigee(self):
        self.importer()
        avant = [c.pk for c in contrats("T-S03")] + [c.pk for c in contrats("T-S12")]
        contenu = self.contenu()
        self.ligne(contenu, "Contrats", "T-S12")["Début"] = jour(-700).isoformat()
        self.ligne(contenu, "Contrats", "T-S03", 0)["Début"] = jour(-530).isoformat()
        rapport = self.importer(contenu=contenu)
        self.assertEqual([c.pk for c in contrats("T-S03")] + [c.pk for c in contrats("T-S12")], avant)
        self.assertEqual(contrats("T-S12")[0].contract_start_date, jour(-700))
        self.assertEqual(contrats("T-S03")[0].contract_start_date, jour(-530))
        self.assertIn("T-S12 contrats : ligne 6 : date de début corrigée", rapport)

    # C4 : comptes administrateurs jamais désactivés ; seuil de désactivations ; pas de compte créé.
    def test_compte_administrateur_absent_non_desactive(self):
        utilisateur = self.november.employee_user_id
        utilisateur.is_superuser = True
        utilisateur.save()
        rapport = self.importer()
        november = Employee.objects.entire().get(badge_id="T-S14")
        self.assertTrue(november.is_active)
        self.assertTrue(november.employee_user_id.is_active)
        self.assertIn("Agents désactivés : 0", rapport)
        self.assertIn("T-S14 matricule : compte administrateur absent du fichier : non désactivé", rapport)

    def test_seuil_de_desactivations(self):
        for i in range(10):
            self.agent_existant(f"T-X{i:02d}", "Extra", "Animateur", "Vacataire")
        message = self.echec()
        self.assertIn("11 agents à désactiver", message)
        self.assertTrue(Employee.objects.get(badge_id="T-X00").is_active)
        self.assertIn("10 annoncé(s) par --desactivations, 11 agents à désactiver",
                      self.echec("--desactivations", "10"))
        rapport = self.importer("--desactivations", "11")
        self.assertIn("Agents désactivés : 11", rapport)

    def test_absent_sans_compte_desactive_sans_creer_de_compte(self):
        from horilla_auth.models import HorillaUser

        utilisateur = self.november.employee_user_id
        Employee.objects.filter(pk=self.november.pk).update(employee_user_id=None)
        utilisateur.delete()
        comptes = HorillaUser.objects.count()
        self.importer()
        november = Employee.objects.entire().get(badge_id="T-S14")
        self.assertFalse(november.is_active)
        self.assertIsNone(november.employee_user_id)
        self.assertEqual(HorillaUser.objects.count(), comptes + 3)  # les trois agents créés seulement

    # C5 : le contrat vide réutilisé suit la nouvelle situation professionnelle.
    def test_contrat_reutilise_aligne_sur_la_situation(self):
        self.importer()
        (contrat,) = contrats("T-S12")
        self.assertEqual((contrat.department, contrat.job_position, contrat.job_role),
                         (self.postes["Assistante de direction"].department_id,
                          self.postes["Assistante de direction"], None))

    # C6 : tout ou rien quand un agent est refusé pendant l'écriture, après d'autres.
    def test_refus_pendant_l_ecriture_annule_tout(self):
        # T-S13, dernier du fichier, est refusé à l'étape des contrats (contrat en cours absent du fichier),
        # après la création de T-S01 (étape 1) ; la désactivation de T-S14 (étape 3) est annulée aussi.
        for debut, fin, statut in ((jour(-1000), jour(-900), "expired"), (jour(-50), None, "active")):
            contrat = Contract.objects.create(contract_name="Écran", employee_id=self.mike, wage=0,
                                              contract_start_date=debut, contract_end_date=fin,
                                              contract_status=statut)
            ContratSocle.objects.create(contrat=contrat, type_contrat=TypeContrat.objects.get(code="CDI"))
        message = self.echec()
        self.assertIn("T-S13 contrats : contrat en cours dans Horilla", message)
        self.assertFalse(Employee.objects.entire().filter(badge_id="T-S01").exists())
        november = Employee.objects.entire().get(badge_id="T-S14")
        self.assertTrue(november.is_active)
        self.assertTrue(november.employee_user_id.is_active)

    def test_valeur_deja_prise_par_un_agent_hors_fichier(self):
        contenu = self.contenu()
        self.ligne(contenu, "Agents", "T-S07")["Courriel professionnel"] = "t-s14@exemple.test"
        self.assertIn("T-S07 courriel : déjà pris par un agent absent du fichier", self.echec(contenu=contenu))

    def test_courriel_modifie(self):
        self.importer()
        contenu = self.contenu()
        self.ligne(contenu, "Agents", "T-S01")["Courriel professionnel"] = "nouveau-s01@exemple.test"
        rapport = self.importer(contenu=contenu)
        utilisateur = Employee.objects.get(badge_id="T-S01").employee_user_id
        self.assertEqual((utilisateur.email, utilisateur.username),
                         ("nouveau-s01@exemple.test", "t-s01@exemple.test"))
        self.assertIn("T-S01 courriel : courriel modifié", rapport)

    def test_agent_inactif_reactive(self):
        self.importer()
        contenu = self.contenu()
        contenu["Agents"][1].append(dict(self.ligne(contenu, "Agents", "T-S13"), Matricule="T-S14",
                                         **{"Courriel professionnel": "t-s14@exemple.test"}))
        contenu["Dossier JED"][1].append(dict(self.ligne(contenu, "Dossier JED", "T-S13"), Matricule="T-S14",
                                              **{"N° IPRES": "IP-S14"}))
        contenu["Contrats"][1].append({"Matricule": "T-S14", "Type de contrat": "CDI",
                                       "Début": jour(-2000).isoformat()})
        rapport = self.importer(contenu=contenu)
        november = Employee.objects.get(badge_id="T-S14")
        self.assertTrue(november.employee_user_id.is_active)
        self.assertIn("T-S14 matricule : agent inactif réactivé", rapport)

    def test_droits_retires_quand_l_agent_n_est_plus_permanent(self):
        self.importer()
        self.assertTrue(AvailableLeave.objects.filter(employee_id__badge_id="T-S13").exists())
        contenu = self.contenu()
        self.ligne(contenu, "Agents", "T-S13")["Type d'emploi"] = "Vacataire"
        rapport = self.importer(contenu=contenu)
        self.assertFalse(AvailableLeave.objects.filter(employee_id__badge_id="T-S13").exists())
        self.assertNotIn("Droits à congé retirés : 0", rapport)

    def test_compte_orphelin_au_meme_courriel_signale(self):
        from horilla_auth.models import HorillaUser

        HorillaUser.objects.create_user(username="t-s01@exemple.test", password="x-fictif-123")
        rapport = self.importer()
        self.assertIn("T-S01 courriel : un compte de connexion porte déjà ce courriel", rapport)

    def test_essai_a_blanc_sans_aucun_effet(self):
        from horilla_auth.models import HorillaUser

        def etat():
            return (HorillaUser.objects.count(), AvailableLeave.objects.count(), Contract.objects.entire().count(),
                    EmployeeWorkInformation.history.count(), Employee.objects.entire().filter(is_active=True).count())

        avant = etat()
        self.importer("--simuler")
        self.assertEqual(etat(), avant)

    # Contrat qui commence dans le futur : brouillon ; le contrat en cours reste actif.
    def test_dernier_contrat_futur_en_brouillon(self):
        contenu = self.contenu()
        self.ligne(contenu, "Contrats", "T-S03", 0)["Fin"] = jour(29).isoformat()
        self.ligne(contenu, "Contrats", "T-S03", 1).update({"Début": jour(30).isoformat(),
                                                            "Fin": jour(300).isoformat(),
                                                            "Déposé à l'inspection le": ""})
        self.importer(contenu=contenu)
        self.assertEqual([c.contract_status for c in contrats("T-S03")], ["active", "draft"])

    # Seconde relecture.
    def test_ancien_contrat_retire_du_fichier_non_reecrit(self):
        self.importer()
        premier, second = contrats("T-S03")
        contenu = self.contenu()
        contenu["Contrats"][1].remove(self.ligne(contenu, "Contrats", "T-S03", 0))
        contenu["Contrats"][1].append({"Matricule": "T-S03", "Type de contrat": "CDD",
                                       "Début": jour(185).isoformat(), "Fin": jour(500).isoformat()})
        rapport = self.importer(contenu=contenu)
        tous = contrats("T-S03")
        self.assertEqual(len(tous), 3)
        self.assertEqual((tous[0].pk, tous[0].contract_start_date, tous[0].contract_status),
                         (premier.pk, jour(-540), "expired"))
        self.assertEqual([c.contract_status for c in tous], ["expired", "active", "draft"])
        self.assertNotIn("date de début corrigée", rapport)
        self.assertIn("T-S03 contrats : contrat de Horilla absent du fichier : conservé", rapport)

    def test_brouillon_de_horilla_face_a_un_contrat_futur(self):
        self.importer()
        brouillon = Contract.objects.create(contract_name="Écran", employee_id=Employee.objects.get(badge_id="T-S03"),
                                            wage=0, contract_start_date=jour(200), contract_end_date=jour(400),
                                            contract_status="draft")
        contenu = self.contenu()
        contenu["Contrats"][1].extend([
            {"Matricule": "T-S03", "Type de contrat": "CDD", "Début": jour(-900).isoformat(),
             "Fin": jour(-600).isoformat()},
            {"Matricule": "T-S03", "Type de contrat": "CDD", "Début": jour(185).isoformat(),
             "Fin": jour(500).isoformat()},
        ])
        message = self.echec(contenu=contenu)
        self.assertIn(f"T-S03 contrats : brouillon dans Horilla du {jour(200).isoformat()} absent du fichier",
                      message)
        self.assertTrue(Contract.objects.entire().filter(pk=brouillon.pk, contract_status="draft").exists())

    def test_renouvellement_futur_sur_un_agent_existant(self):
        self.importer()
        contenu = self.contenu()
        contenu["Contrats"][1].append({"Matricule": "T-S03", "Type de contrat": "CDD",
                                       "Début": jour(185).isoformat(), "Fin": jour(500).isoformat()})
        self.importer(contenu=contenu)
        self.assertEqual([c.contract_status for c in contrats("T-S03")], ["expired", "active", "draft"])

    def test_brouillon_passe_en_cours_quand_son_debut_est_arrive(self):
        self.importer()
        # Un brouillon d'un import précédent dont le début est arrivé depuis.
        brouillon = Contract.objects.create(contract_name="CDD", employee_id=Employee.objects.get(badge_id="T-S03"),
                                            wage=0, contract_start_date=jour(-5), contract_end_date=jour(300),
                                            contract_status="draft")
        ContratSocle.objects.create(contrat=brouillon, type_contrat=TypeContrat.objects.get(code="CDD"))
        contenu = self.contenu()
        self.ligne(contenu, "Contrats", "T-S03", 1)["Fin"] = jour(-6).isoformat()
        contenu["Contrats"][1].append({"Matricule": "T-S03", "Type de contrat": "CDD",
                                       "Début": jour(-5).isoformat(), "Fin": jour(300).isoformat()})
        self.importer(contenu=contenu)
        tous = contrats("T-S03")
        self.assertEqual([c.contract_status for c in tous], ["expired", "expired", "active"])
        self.assertEqual(tous[-1].pk, brouillon.pk)

    def test_compte_staff_absent_non_desactive(self):
        utilisateur = self.november.employee_user_id
        utilisateur.is_staff = True
        utilisateur.save()
        self.importer()
        self.assertTrue(Employee.objects.entire().get(badge_id="T-S14").is_active)

    def test_absent_a_fiche_ancienne_invalide_desactive(self):
        Employee.objects.filter(pk=self.november.pk).update(email="pas-un-courriel")
        with self.assertRaises(ValidationError):
            Employee.objects.entire().get(pk=self.november.pk).full_clean()
        self.importer()
        self.assertFalse(Employee.objects.entire().get(badge_id="T-S14").is_active)

    def test_absent_encore_responsable_signale(self):
        chef = self.agent_existant("T-X01", "Chef", "Animateur", "Permanent")
        EmployeeWorkInformation.objects.filter(employee_id=self.november).update(reporting_manager_id=chef)
        rapport = self.importer()
        self.assertIn("T-X01 matricule : désactivé, mais encore responsable dans Horilla", rapport)
