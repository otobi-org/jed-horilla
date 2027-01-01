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

    def test_onglet_affiche_matricule_du_registre_et_nationalite(self):
        DossierSocle.objects.create(employe=self.gardien, matricule_registre="R-77", nationalite="Fictive")
        self.connecter(self.rh)
        reponse = self.onglet(self.gardien)
        self.assertContains(reponse, "R-77")
        self.assertContains(reponse, "Fictive")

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
        dossier = DossierSocle.objects.get(employe_id=self.gardien.pk)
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
        self.assertFalse(DossierSocle.objects.filter(employe_id=self.gardien.pk).exists())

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
        self.assertTrue(ContratSocle.objects.filter(contrat_id=contrat.pk, type_contrat=self.cdd).exists())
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
        self.assertEqual(DossierSocle.objects.get(employe_id=self.gardien.pk).situation, regles.VEUF)

    def test_contrat_d_un_agent_refuse_hors_rh(self):
        from payroll.models.models import Contract

        contrat = Contract.objects.create(contract_name="Contrat fictif", employee_id=self.gardien,
                                          contract_start_date=date(2026, 1, 1), wage=1000, contract_status="active")
        self.connecter(self.gardien)
        url = reverse("jed-socle-contrat", kwargs={"pk": contrat.pk})
        self.assertEqual(self.client.post(url, {"type_contrat": self.cdd.pk}).status_code, 403)
        self.assertFalse(ContratSocle.objects.exists())

    def test_contrat_precedent_deja_pris_message_et_pas_d_erreur(self):
        from payroll.models.models import Contract

        a = Contract.objects.create(contract_name="A", employee_id=self.gardien, contract_start_date=date(2024, 1, 1),
                                    contract_end_date=date(2024, 12, 31), wage=1000, contract_status="expired")
        b = Contract.objects.create(contract_name="B", employee_id=self.gardien, contract_start_date=date(2025, 1, 1),
                                    contract_end_date=date(2025, 12, 31), wage=1000, contract_status="expired")
        c = Contract.objects.create(contract_name="C", employee_id=self.gardien, contract_start_date=date(2026, 1, 1),
                                    wage=1000, contract_status="active")
        ContratSocle.objects.create(contrat=b, type_contrat=self.cdd, contrat_precedent=a)
        self.connecter(self.rh)
        reponse = self.client.post(reverse("jed-socle-contrat", kwargs={"pk": c.pk}),
                                   {"type_contrat": self.cdd.pk, "contrat_precedent": a.pk})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "already the previous contract")
        self.assertFalse(ContratSocle.objects.filter(contrat_id=c.pk).exists())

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



class CloisonTests(PreparationEcrans):
    """
    Aucun modèle hors de jed_socle n'a de relation interrogeable vers jed_socle :
    aucun chemin de champ choisi par le client (export, regroupement, tri,
    filtres, API, sous-requêtes internes) ne peut atteindre le dossier JED.
    """

    def setUp(self):
        super().setUp()
        from base.models import DefaultExportPermission

        DefaultExportPermission.objects.update_or_create(company_id=None, defaults={"is_enabled": True})
        dossier = DossierSocle.objects.create(employe=self.gardien, numero_ipres="IPRESSECRET1",
                                              situation=regles.VEUF)
        dossier.numero_ipres = "IPRESSECRET2"
        dossier.save()  # une seconde ligne d'historique

    def test_aucune_relation_de_horilla_vers_jed_socle(self):
        """Relations cachées comprises : l'ORM suit aussi une relation related_name="+" (nom « + »)."""
        from django.apps import apps

        chemins = []
        for modele in apps.get_models(include_auto_created=True):
            if modele._meta.app_label == "jed_socle":
                continue
            for champ in modele._meta.get_fields(include_hidden=True):
                cible = getattr(champ, "related_model", None)
                if cible is not None and not isinstance(cible, str) and cible._meta.app_label == "jed_socle":
                    chemins.append(f"{modele._meta.label}.{champ.name}")
        self.assertEqual(chemins, [])

    def test_les_chemins_caches_ne_menent_pas_au_dossier(self):
        from django.contrib.auth import get_user_model
        from django.core.exceptions import FieldError

        User = get_user_model()

        from payroll.models.models import Contract

        for modele, chemin in ((Employee, "+__numero_ipres"), (Employee, "+__history_set__numero_ipres"),
                               (Contract, "+__fin_essai"), (User, "+__numero_ipres"),
                               (User, "employee_get__+__numero_ipres")):
            with self.subTest(modele=modele.__name__, chemin=chemin):
                try:
                    valeurs = [str(v) for v in modele.objects.all().values_list(chemin, flat=True)]
                except FieldError:
                    continue
                self.assertFalse(any("IPRESSECRET" in v for v in valeurs), valeurs)
                self.fail(f"{modele.__name__}.{chemin} est un chemin valide")

    def test_suppression_du_contrat_puis_de_l_agent_supprime_les_complements(self):
        dossier = DossierSocle.objects.get()
        from payroll.models.models import Contract

        contrat = Contract.objects.create(contract_name="Contrat fictif", employee_id=self.gardien,
                                          contract_start_date=date(2026, 1, 1), wage=1000, contract_status="active")
        ContratSocle.objects.create(contrat=contrat, type_contrat=self.cdd)
        complement = ContratSocle.objects.get()
        contrat.delete()  # Horilla protège l'agent tant qu'il a un contrat
        self.assertFalse(ContratSocle.objects.exists())
        self.assertEqual(complement.history_set.latest("history_date").history_type, "-")
        self.gardien.delete()
        self.assertFalse(DossierSocle.objects.filter(pk=dossier.pk).exists())
        self.assertEqual(dossier.history_set.latest("history_date").history_type, "-")

    def trois_contrats_chaines(self):
        from payroll.models.models import Contract

        def contrat(nom, debut, fin, statut):
            return Contract.objects.create(contract_name=nom, employee_id=self.gardien, contract_start_date=debut,
                                           contract_end_date=fin, wage=1000, contract_status=statut)

        a = contrat("A", date(2024, 1, 1), date(2024, 12, 31), "expired")
        b = contrat("B", date(2025, 1, 1), date(2025, 12, 31), "expired")
        c = contrat("C", date(2026, 1, 1), None, "active")
        ContratSocle.objects.create(contrat=a, type_contrat=self.cdd)
        ContratSocle.objects.create(contrat=b, type_contrat=self.cdd, contrat_precedent=a)
        ContratSocle.objects.create(contrat=c, type_contrat=self.cdd, contrat_precedent=b)
        return a, b, c

    def test_suppression_en_masse_des_contrats(self):
        from payroll.models.models import Contract

        a, b, c = self.trois_contrats_chaines()
        ids = {x.pk: ContratSocle.objects.get(contrat_id=x.pk).pk for x in (a, b)}
        Contract.objects.entire().filter(pk__in=[a.pk, b.pk]).delete()
        self.assertEqual(list(ContratSocle.objects.values_list("contrat_id", "contrat_precedent_id")), [(c.pk, None)])
        for pk in ids.values():
            self.assertEqual(ContratSocle.history.filter(id=pk).latest("history_date").history_type, "-")

    def test_agent_protege_garde_son_dossier(self):
        from django.db import transaction
        from django.db.models import ProtectedError

        dossier = DossierSocle.objects.get()
        self.trois_contrats_chaines()
        with self.assertRaises(ProtectedError), transaction.atomic():
            self.gardien.delete()
        self.assertTrue(DossierSocle.objects.filter(pk=dossier.pk).exists())
        self.assertNotEqual(dossier.history_set.latest("history_date").history_type, "-")

    def test_retour_arriere_retablit_les_complements(self):
        from django.db import transaction

        a, b, c = self.trois_contrats_chaines()
        a_pk = a.pk  # Django remet a.pk à None après delete()
        with self.assertRaises(RuntimeError), transaction.atomic():
            a.delete()
            raise RuntimeError
        self.assertEqual(ContratSocle.objects.get(contrat_id=b.pk).contrat_precedent_id, a_pk)
        self.assertTrue(ContratSocle.objects.filter(contrat_id=a_pk).exists())

    def test_modification_qui_garde_son_precedent(self):
        a, b, c = self.trois_contrats_chaines()
        self.connecter(self.rh)
        reponse = self.client.post(reverse("jed-socle-contrat", kwargs={"pk": c.pk}),
                                   {"type_contrat": self.cdd.pk, "contrat_precedent": b.pk,
                                    "fin_essai": "2026-02-28"})
        self.assertNotEqual(reponse.status_code, 500)
        self.assertNotContains(reponse, "already the previous contract", status_code=reponse.status_code)
        complement = ContratSocle.objects.get(contrat_id=c.pk)
        self.assertEqual((complement.contrat_precedent_id, complement.fin_essai), (b.pk, date(2026, 2, 28)))

    def test_identifiant_inconnu_refuse(self):
        from django.core.exceptions import ValidationError

        with self.assertRaises(ValidationError):
            DossierSocle.objects.create(employe_id=10**9)

    def contenu(self, reponse):
        return b"".join(reponse.streaming_content) if getattr(reponse, "streaming", False) else reponse.content

    def test_regroupement_et_tri_ne_livrent_rien(self):
        from django.test import Client

        client = Client(raise_request_exception=False)
        client.force_login(self.chef.employee_user_id)
        for parametres in ({"field": "dossier_socle__numero_ipres"},
                           {"nested_fields": "dossier_socle__numero_ipres"},
                           {"orderby": "dossier_socle__numero_ipres"},
                           {"field": "contract_set__contrat_socle__fin_essai"},
                           {"field": "+__numero_ipres"},
                           {"orderby": "+__numero_ipres"},
                           {"field": "+__history_set__numero_ipres"}):
            with self.subTest(parametres=parametres):
                reponse = client.get(reverse("employees-list"), parametres, HTTP_HX_REQUEST="true")
                self.assertNotIn(b"IPRESSECRET", self.contenu(reponse))

    def exporter(self, client, modele, colonnes, ids):
        import json

        return client.post(reverse("export-list", kwargs={"short_id": "x"}) + f"?model={modele}",
                           {"ids": json.dumps(ids), "columns": json.dumps(colonnes), "format": "csv"})

    def test_export_par_employee_ne_livre_rien_meme_aux_rh(self):
        from django.test import Client

        for qui in (self.chef, self.rh):
            client = Client(raise_request_exception=False)
            client.force_login(qui.employee_user_id)
            reponse = self.exporter(client, "employee.Employee", [["IPRES", "dossier_socle__numero_ipres"]],
                                    [self.gardien.pk, self.chef.pk])
            self.assertNotIn(b"IPRESSECRET", self.contenu(reponse))

    def test_export_direct_d_un_modele_jed_socle_refuse_hors_rh(self):
        from django.test import Client

        client = Client(raise_request_exception=False)
        client.force_login(self.chef.employee_user_id)
        dossier = DossierSocle.objects.get()
        historiques = list(dossier.history_set.values_list("history_id", flat=True))
        for modele, ids in (("jed_socle.DossierSocle", [dossier.pk]),
                            ("jed_socle.historicaldossiersocle", historiques),
                            ("JED_SOCLE.dossiersocle", [dossier.pk])):
            with self.subTest(modele=modele):
                reponse = self.exporter(client, modele, [["IPRES", "numero_ipres"]], ids)
                self.assertEqual(reponse.status_code, 403)
                self.assertNotIn(b"IPRESSECRET", self.contenu(reponse))

    def test_historique_sans_etiquettes_d_audit(self):
        noms = [f.name for f in DossierSocle.history.model._meta.get_fields()]
        self.assertNotIn("history_tags", noms)
        self.assertEqual(DossierSocle.objects.get().history_set.count(), 2)

