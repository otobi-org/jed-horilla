"""Écrans de jed_socle : onglet de l'agent, formulaires, page des alertes, droits."""

from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse

from base.models import Company, CompanyGroupAssignment
from employee.models import Employee, EmployeeWorkInformation
from jed_socle import regles
from jed_socle.models import BaremeParts, ContratSocle, DossierSocle, LimitesContrat, TypeContrat


def agent(prenom, responsable=None):
    from payroll.models.models import Contract

    employe = Employee.objects.create(employee_first_name=prenom, employee_last_name="Fictif",
                                      badge_id=f"T-{prenom[:3].upper()}",
                                      email=f"{prenom.lower()}@exemple.test", phone="770000000")
    info, _cree = EmployeeWorkInformation.objects.get_or_create(employee_id=employe)
    info.reporting_manager_id = responsable
    info.save()
    Contract.objects.entire().filter(employee_id=employe).delete()
    utilisateur = employe.employee_user_id
    if hasattr(utilisateur, "is_new_employee"):
        utilisateur.is_new_employee = False
        utilisateur.save()
    return employe


def dans_groupe(utilisateur, nom):
    groupe = Group.objects.get(name=nom)
    utilisateur.groups.add(groupe)
    CompanyGroupAssignment.objects.get_or_create(user=utilisateur, company=Company.objects.first(), group=groupe)


class PreparationEcrans(TestCase):
    """Agents fictifs et outils communs ; aucun test ici, pour ne rien rejouer deux fois."""

    def setUp(self):
        Company.objects.create(company="Société Test", hq=True)
        self.rh = agent("Rokhaya")
        dans_groupe(self.rh.employee_user_id, "RH")
        self.chef = agent("Cheikh")
        self.gardien = agent("Gora", responsable=self.chef)
        BaremeParts.objects.create(
            en_vigueur_le=date(2020, 1, 1), base_seul=Decimal("1"), base_marie_ou_veuf_avec_enfant=Decimal("1.5"),
            conjoint_sans_revenu=Decimal("0.5"), par_enfant=Decimal("0.5"), maximum=Decimal("5"),
            non_resident=Decimal("1"), trimf_marie_conjoint_sans_revenu=Decimal("2"), trimf_autres=Decimal("1"))
        LimitesContrat.objects.create(en_vigueur_le=date(2020, 1, 1), cdd_duree_max_mois=24, cdd_cumul_max_mois=48,
                                      cdd_renouvellements_max=1, alerte_echeance_jours=30, alerte_essai_jours=None)
        self.cdd = TypeContrat.objects.create(code="CDD", libelle="CDD test", duree_limitee=True)

    def connecter(self, employe):
        self.client.force_login(employe.employee_user_id)

    def onglet(self, employe):
        return self.client.get(reverse("jed-socle-onglet", kwargs={"pk": employe.pk}))


class EcransTests(PreparationEcrans):
    # --- branchement ---------------------------------------------------------

    def test_l_onglet_est_declare_sur_la_fiche_employe(self):
        from employee.cbv.employee_profile import EmployeeProfileView

        vues = [o["view"].__name__ for o in EmployeeProfileView.tabs if hasattr(o["view"], "__name__")]
        self.assertIn("onglet_socle", vues)

    def test_groupes_recoivent_les_droits(self):
        for nom in ("RH", "Responsable RH"):
            codes = set(Group.objects.get(name=nom).permissions.filter(content_type__app_label="jed_socle")
                        .values_list("codename", flat=True))
            self.assertTrue({"view_dossiersocle", "change_dossiersocle", "add_dossiersocle",
                             "view_contratsocle", "change_contratsocle", "add_contratsocle"} <= codes, nom)

    # --- droits ----------------------------------------------------------------

    def test_rh_voit_l_onglet_avec_les_parts(self):
        DossierSocle.objects.create(employe=self.gardien, situation=regles.MARIE, enfants_a_charge=2,
                                    justificatifs_recus=True)
        self.connecter(self.rh)
        reponse = self.onglet(self.gardien)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "2.5")
        self.assertContains(reponse, "not confirmed")

    def test_onglet_sans_dossier(self):
        self.connecter(self.rh)
        reponse = self.onglet(self.gardien)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "No JED record yet")

    def test_l_agent_ne_voit_pas_son_dossier_jed(self):
        self.connecter(self.gardien)
        self.assertEqual(self.onglet(self.gardien).status_code, 403)

    def test_le_responsable_ne_voit_pas_le_dossier_de_son_equipe(self):
        self.connecter(self.chef)
        self.assertEqual(self.onglet(self.gardien).status_code, 403)

    def test_formulaire_refuse_hors_rh(self):
        self.connecter(self.chef)
        url = reverse("jed-socle-modifier", kwargs={"pk": self.gardien.pk})
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, {"situation": regles.MARIE}).status_code, 403)
        self.assertFalse(DossierSocle.objects.exists())

    def test_alertes_refusees_hors_rh(self):
        self.connecter(self.chef)
        self.assertEqual(self.client.get(reverse("jed-socle-alertes")).status_code, 403)

    # --- saisie --------------------------------------------------------------

    def test_rh_cree_puis_modifie_le_dossier_avec_historique(self):
        self.connecter(self.rh)
        url = reverse("jed-socle-modifier", kwargs={"pk": self.gardien.pk})
        donnees = {"situation": regles.MARIE, "enfants_a_charge": "1", "resident": "on", "numero_ipres": "ip 1"}
        reponse = self.client.post(url, donnees)
        self.assertEqual(reponse.status_code, 302)
        dossier = DossierSocle.objects.get(employe=self.gardien)
        self.assertEqual((dossier.situation, dossier.enfants_a_charge, dossier.numero_ipres), (regles.MARIE, 1, "IP1"))
        donnees["enfants_a_charge"] = "3"
        self.client.post(url, donnees)
        dossier.refresh_from_db()
        self.assertEqual(dossier.enfants_a_charge, 3)
        self.assertEqual(dossier.history_set.count(), 2)
        self.assertEqual(dossier.history_set.latest("history_date").history_user, self.rh.employee_user_id)
        self.assertContains(self.onglet(self.gardien), "Dependent children")

    def test_erreur_de_saisie_reaffiche_le_formulaire(self):
        DossierSocle.objects.create(employe=self.chef, numero_css="C1")
        self.connecter(self.rh)
        url = reverse("jed-socle-modifier", kwargs={"pk": self.gardien.pk})
        reponse = self.client.post(url, {"situation": regles.CELIBATAIRE, "enfants_a_charge": "0",
                                         "resident": "on", "numero_css": "c 1"})
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(DossierSocle.objects.filter(employe=self.gardien).exists())

    def test_rh_complete_un_contrat_et_voit_l_alerte(self):
        from payroll.models.models import Contract

        fin = date.today() + timedelta(days=10)
        contrat = Contract.objects.create(contract_name="Contrat fictif", employee_id=self.gardien,
                                          contract_start_date=date.today() - timedelta(days=200),
                                          contract_end_date=fin, wage=1000, contract_status="active")
        self.connecter(self.rh)
        url = reverse("jed-socle-contrat", kwargs={"pk": contrat.pk})
        reponse = self.client.post(url, {"type_contrat": self.cdd.pk})
        self.assertEqual(reponse.status_code, 302)
        self.assertTrue(ContratSocle.objects.filter(contrat=contrat, type_contrat=self.cdd).exists())
        page = self.client.get(reverse("jed-socle-alertes"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "T-GOR")
        self.assertContains(page, fin.strftime("%d/%m/%Y"))

    def test_historique_du_contrat_dans_l_onglet(self):
        from payroll.models.models import Contract

        contrat = Contract.objects.create(contract_name="Contrat fictif", employee_id=self.gardien,
                                          contract_start_date=date(2026, 1, 1), contract_end_date=date(2027, 12, 31),
                                          wage=1000, contract_status="active")
        self.connecter(self.rh)
        url = reverse("jed-socle-contrat", kwargs={"pk": contrat.pk})
        self.client.post(url, {"type_contrat": self.cdd.pk})
        self.client.post(url, {"type_contrat": self.cdd.pk, "fin_essai": "2026-03-31"})
        self.client.post(url, {"type_contrat": self.cdd.pk, "fin_essai": "2026-03-31"})  # sans changement
        reponse = self.onglet(self.gardien)
        self.assertContains(reponse, "End of probation", count=2)  # en-tête du tableau et ligne d'historique
        self.assertContains(reponse, "Contract « Contrat fictif »", count=2)  # création et modification

    def test_anomalie_traduite_dans_l_onglet(self):
        DossierSocle.objects.create(employe=self.gardien, situation=regles.MARIE, enfants_a_charge=1)
        self.connecter(self.rh)
        self.assertContains(self.onglet(self.gardien), "without supporting documents")

    def test_responsable_rh_voit_et_modifie(self):
        responsable_rh = agent("Ramatoulaye")
        dans_groupe(responsable_rh.employee_user_id, "Responsable RH")
        self.connecter(responsable_rh)
        self.assertEqual(self.onglet(self.gardien).status_code, 200)
        self.assertEqual(self.client.get(reverse("jed-socle-alertes")).status_code, 200)
        reponse = self.client.post(reverse("jed-socle-modifier", kwargs={"pk": self.gardien.pk}),
                                   {"situation": regles.VEUF, "enfants_a_charge": "1", "resident": "on"})
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(DossierSocle.objects.get(employe=self.gardien).situation, regles.VEUF)

    def test_contrat_d_un_agent_refuse_hors_rh(self):
        from payroll.models.models import Contract

        contrat = Contract.objects.create(contract_name="Contrat fictif", employee_id=self.gardien,
                                          contract_start_date=date(2026, 1, 1), wage=1000, contract_status="active")
        self.connecter(self.gardien)
        url = reverse("jed-socle-contrat", kwargs={"pk": contrat.pk})
        self.assertEqual(self.client.post(url, {"type_contrat": self.cdd.pk}).status_code, 403)
        self.assertFalse(ContratSocle.objects.exists())

    def test_contrat_precedent_limite_aux_contrats_de_l_agent(self):
        from payroll.models.models import Contract

        autre = Contract.objects.create(contract_name="Autre", employee_id=self.chef,
                                        contract_start_date=date(2025, 1, 1), contract_end_date=date(2025, 6, 30),
                                        wage=1000, contract_status="expired")
        contrat = Contract.objects.create(contract_name="Contrat fictif", employee_id=self.gardien,
                                          contract_start_date=date(2026, 1, 1), wage=1000, contract_status="active")
        self.connecter(self.rh)
        reponse = self.client.post(reverse("jed-socle-contrat", kwargs={"pk": contrat.pk}),
                                   {"type_contrat": self.cdd.pk, "contrat_precedent": autre.pk})
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(ContratSocle.objects.exists())


class ExportTests(PreparationEcrans):
    """B1 de la relecture : l'export générique de Horilla ne livre pas le dossier JED hors RH."""

    def exporter(self, modele, colonnes, ids):
        import json

        return self.client.post(
            reverse("export-list", kwargs={"short_id": "x"}) + f"?model={modele}",
            {"ids": json.dumps(ids), "columns": json.dumps(colonnes), "format": "csv"},
        )

    def setUp(self):
        super().setUp()
        from base.models import DefaultExportPermission

        # Export par défaut ouvert, comme sur la base en service.
        DefaultExportPermission.objects.update_or_create(company_id=None, defaults={"is_enabled": True})
        DossierSocle.objects.create(employe=self.gardien, numero_ipres="IPRESSECRET1")

    def contenu(self, reponse):
        return b"".join(reponse.streaming_content) if reponse.streaming else reponse.content

    def test_par_employee_hors_rh_colonne_videe(self):
        self.connecter(self.chef)
        reponse = self.exporter("employee.Employee", [["IPRES", "dossier_socle__numero_ipres"]],
                                [self.gardien.pk, self.chef.pk])
        self.assertNotIn(b"IPRESSECRET1", self.contenu(reponse))

    def test_modele_jed_socle_hors_rh_refuse(self):
        self.connecter(self.chef)
        dossier = DossierSocle.objects.get()
        for modele in ("jed_socle.DossierSocle", "jed_socle.historicaldossiersocle", "JED_SOCLE.dossiersocle"):
            with self.subTest(modele=modele):
                ids = [dossier.pk] if "historical" not in modele else list(
                    dossier.history_set.values_list("history_id", flat=True))
                reponse = self.exporter(modele, [["IPRES", "numero_ipres"]], ids)
                self.assertEqual(reponse.status_code, 403)
                self.assertNotIn(b"IPRESSECRET1", self.contenu(reponse))

    def test_rh_exporte_le_dossier(self):
        self.connecter(self.rh)
        reponse = self.exporter("employee.Employee", [["IPRES", "dossier_socle__numero_ipres"]],
                                [self.gardien.pk])
        self.assertIn(b"IPRESSECRET1", self.contenu(reponse))

    def test_relations_declarees_sensibles(self):
        from horilla_views.views import _EXPORT_SENSITIVE_PARTS

        for relation in ("dossier_socle", "contrat_socle", "renouvele_par"):
            self.assertEqual(_EXPORT_SENSITIVE_PARTS[relation], "jed_socle.view_dossiersocle")


class ChampsChoisisParLeClientTests(PreparationEcrans):
    """B2 de la seconde relecture : regroupement, tri et filtres sur un champ choisi par le client."""

    def setUp(self):
        super().setUp()
        DossierSocle.objects.create(employe=self.gardien, numero_ipres="IPRESSECRET2")

    def test_regroupement_par_le_responsable_refuse(self):
        self.connecter(self.chef)
        for parametres in ({"field": "dossier_socle__numero_ipres"},
                           {"nested_fields": "dossier_socle__numero_ipres"},
                           {"groupby_field": "dossier_socle__situation"},
                           {"orderby": "dossier_socle__numero_ipres"},
                           {"orderby": "-dossier_socle__numero_ipres"},
                           {"field": "contract_set__contrat_socle__fin_essai"}):
            with self.subTest(parametres=parametres):
                reponse = self.client.get(reverse("employees-list"), parametres, HTTP_HX_REQUEST="true")
                self.assertEqual(reponse.status_code, 403)
                self.assertNotContains(reponse, "IPRESSECRET2", status_code=403)

    def test_meme_requete_en_post_refusee(self):
        self.connecter(self.chef)
        reponse = self.client.post(reverse("employees-list"), {"field": "dossier_socle__numero_ipres"},
                                   HTTP_HX_REQUEST="true")
        self.assertEqual(reponse.status_code, 403)

    def test_liste_normale_du_responsable_non_touchee(self):
        self.connecter(self.chef)
        reponse = self.client.get(reverse("employees-list"), {"field": "employee_work_info__department_id"},
                                  HTTP_HX_REQUEST="true")
        self.assertNotEqual(reponse.status_code, 403)

    def test_rh_peut_regrouper(self):
        self.connecter(self.rh)
        reponse = self.client.get(reverse("employees-list"), {"field": "dossier_socle__numero_ipres"},
                                  HTTP_HX_REQUEST="true")
        self.assertNotEqual(reponse.status_code, 403)

