"""Modèles de jed_socle : contrôles 4 à 6 et 8 de la fiche, sur des agents fictifs."""

from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import ProtectedError
from django.test import TestCase

from base.models import Company
from employee.models import Employee
from jed_socle import regles
from jed_socle.models import (
    BaremeParts,
    Categorie,
    ContratSocle,
    Convention,
    DossierSocle,
    Echelon,
    LimitesContrat,
    TypeContrat,
)
from jed_socle.services import alertes_du_jour, parts_de

D = Decimal


def bareme(en_vigueur_le, maximum="5", confirme=False):
    return BaremeParts.objects.create(
        en_vigueur_le=en_vigueur_le, base_seul=D("1"), base_marie_ou_veuf_avec_enfant=D("1.5"),
        conjoint_sans_revenu=D("0.5"), par_enfant=D("0.5"), maximum=D(maximum), non_resident=D("1"),
        trimf_marie_conjoint_sans_revenu=D("2"), trimf_autres=D("1"), confirme=confirme)


def limites(en_vigueur_le=date(2026, 1, 1)):
    return LimitesContrat.objects.create(
        en_vigueur_le=en_vigueur_le, cdd_duree_max_mois=24, cdd_cumul_max_mois=48,
        cdd_renouvellements_max=1, alerte_echeance_jours=30, alerte_essai_jours=15)


class Preparation(TestCase):
    def setUp(self):
        Company.objects.create(company="Société Test", hq=True)
        self.alpha = self.agent("T-001", "Alpha")
        self.bravo = self.agent("T-002", "Bravo")
        convention = Convention.objects.create(code="CCT", libelle="Convention test")
        self.cat_a = Categorie.objects.create(convention=convention, code="A", libelle="Cat A")
        self.cat_b = Categorie.objects.create(convention=convention, code="B", libelle="Cat B", cadre=True)
        self.ech_a1 = Echelon.objects.create(categorie=self.cat_a, code="1", libelle="A1")
        self.ech_b1 = Echelon.objects.create(categorie=self.cat_b, code="1", libelle="B1")
        self.cdd = TypeContrat.objects.create(code="CDD", libelle="CDD test", duree_limitee=True)
        self.cdi = TypeContrat.objects.create(code="CDI", libelle="CDI test")

    def agent(self, badge, prenom):
        from payroll.models.models import Contract

        agent = Employee.objects.create(employee_first_name=prenom, employee_last_name="TEST",
                                        badge_id=badge, email=f"{badge.lower()}@exemple.test",
                                        phone="000000000")
        # Horilla crée d'office un contrat à salaire 0 ; les tests posent les leurs.
        Contract.objects.entire().filter(employee_id=agent).delete()
        return agent

    def contrat(self, agent, debut, fin=None, statut="active", nom="Contrat fictif"):
        from payroll.models.models import Contract

        return Contract.objects.create(contract_name=nom, employee_id=agent, contract_start_date=debut,
                                       contract_end_date=fin, wage=1000, contract_status=statut)


class IdentifiantsTests(Preparation):
    def test_ipres_unique_sans_espaces_ni_casse(self):
        DossierSocle.objects.create(employe=self.alpha, numero_ipres="ab 123")
        self.assertEqual(DossierSocle.objects.get(employe_id=self.alpha.pk).numero_ipres, "AB123")
        with self.assertRaises(ValidationError) as erreur:
            DossierSocle.objects.create(employe=self.bravo, numero_ipres="AB123 ")
        self.assertIn("numero_ipres", erreur.exception.message_dict)

    def test_css_unique(self):
        DossierSocle.objects.create(employe=self.alpha, numero_css="C-9")
        with self.assertRaises(ValidationError) as erreur:
            DossierSocle.objects.create(employe=self.bravo, numero_css="c-9")
        self.assertIn("numero_css", erreur.exception.message_dict)

    def test_numeros_vides_ne_se_genent_pas(self):
        DossierSocle.objects.create(employe=self.alpha, numero_ipres="", numero_css="  ")
        DossierSocle.objects.create(employe=self.bravo, numero_ipres="", numero_css="")
        self.assertEqual(DossierSocle.objects.filter(numero_ipres__isnull=True).count(), 2)


class ClassificationTests(Preparation):
    def test_echelon_hors_categorie_refuse(self):
        with self.assertRaises(ValidationError) as erreur:
            DossierSocle.objects.create(employe=self.alpha, categorie=self.cat_a, echelon=self.ech_b1)
        self.assertIn("echelon", erreur.exception.message_dict)

    def test_echelon_sans_categorie_refuse(self):
        with self.assertRaises(ValidationError):
            DossierSocle.objects.create(employe=self.alpha, echelon=self.ech_a1)

    def test_cadre_se_lit_sur_la_categorie(self):
        dossier = DossierSocle.objects.create(employe=self.alpha, categorie=self.cat_b, echelon=self.ech_b1)
        self.assertTrue(dossier.cadre)
        dossier.categorie, dossier.echelon = self.cat_a, self.ech_a1
        dossier.save()
        self.assertFalse(dossier.cadre)

    def test_changement_de_categorie_laisse_une_ligne_datee(self):
        dossier = DossierSocle.objects.create(employe=self.alpha, categorie=self.cat_a, echelon=self.ech_a1)
        dossier.categorie, dossier.echelon = self.cat_b, self.ech_b1
        dossier.save()
        lignes = list(dossier.history_set.order_by("history_date"))
        self.assertEqual(len(lignes), 2)
        self.assertEqual(lignes[0].categorie_id, self.cat_a.pk)
        self.assertEqual(lignes[1].categorie_id, self.cat_b.pk)
        self.assertIsNotNone(lignes[1].history_date)
        changements = [c.field for c in lignes[1].diff_against(lignes[0]).changes]
        self.assertIn("categorie", changements)

    def test_une_categorie_utilisee_ne_se_supprime_pas(self):
        DossierSocle.objects.create(employe=self.alpha, categorie=self.cat_a, echelon=self.ech_a1)
        with self.assertRaises(ProtectedError):
            self.ech_a1.delete()


class PartsEnBaseTests(Preparation):
    def test_bareme_date_ne_change_pas_les_parts_anterieures(self):
        bareme(date(2026, 1, 1), maximum="5")
        dossier = DossierSocle.objects.create(employe=self.alpha, situation=regles.MARIE,
                                              conjoint_sans_revenu=True, enfants_a_charge=8,
                                              justificatifs_recus=True)
        self.assertEqual(parts_de(dossier, date(2027, 3, 1)).fiscales, D("5"))
        bareme(date(2027, 1, 1), maximum="4")
        self.assertEqual(parts_de(dossier, date(2026, 12, 31)).fiscales, D("5"))
        self.assertEqual(parts_de(dossier, date(2027, 3, 1)).fiscales, D("4"))
        self.assertEqual(parts_de(dossier, date(2027, 3, 1)).trimf, D("2"))

    def test_sans_bareme_erreur_explicite(self):
        dossier = DossierSocle.objects.create(employe=self.alpha)
        with self.assertRaises(regles.AucunBaremeApplicable):
            parts_de(dossier, date(2026, 1, 1))

    def test_anomalies_remontent(self):
        bareme(date(2026, 1, 1))
        dossier = DossierSocle.objects.create(employe=self.alpha, situation=regles.MARIE, enfants_a_charge=1)
        self.assertEqual(parts_de(dossier, date(2026, 6, 1)).anomalies,
                         [regles.SANS_JUSTIFICATIF])

    def test_date_de_justificatif_sans_reception_refusee(self):
        with self.assertRaises(ValidationError):
            DossierSocle.objects.create(employe=self.alpha, justificatifs_le=date(2026, 6, 1))


class TablesDateesTests(Preparation):
    def test_ligne_non_confirmee_se_corrige_avec_historique(self):
        b = bareme(date(2026, 1, 1))
        b.maximum = D("4")
        b.save()
        self.assertEqual(b.history_set.count(), 2)

    def test_ligne_confirmee_figee(self):
        b = bareme(date(2026, 1, 1), confirme=True)
        b.maximum = D("4")
        with self.assertRaises(ValidationError):
            b.save()
        b.refresh_from_db()
        b.en_vigueur_le = date(2025, 1, 1)
        with self.assertRaises(ValidationError):
            b.save()
        b.refresh_from_db()
        with self.assertRaises(ValidationError), transaction.atomic():
            b.delete()
        self.assertEqual(BaremeParts.objects.get().maximum, D("5"))

    def test_suppression_en_masse_d_une_ligne_confirmee_refusee(self):
        bareme(date(2026, 1, 1), confirme=True)
        bareme(date(2027, 1, 1))
        with self.assertRaises(ValidationError), transaction.atomic():
            BaremeParts.objects.all().delete()
        self.assertEqual(BaremeParts.objects.count(), 2)
        BaremeParts.objects.filter(confirme=False).delete()
        self.assertEqual(BaremeParts.objects.count(), 1)

    def test_administration_sans_suppression_d_une_ligne_confirmee(self):
        from django.contrib.admin.sites import site
        from django.test import RequestFactory

        b = bareme(date(2026, 1, 1), confirme=True)
        modele_admin = site._registry[BaremeParts]
        requete = RequestFactory().get("/")
        requete.user = type("Super", (), {"is_active": True, "is_staff": True, "is_superuser": True,
                                          "has_perm": lambda self, p, o=None: True})()
        self.assertFalse(modele_admin.has_delete_permission(requete, b))
        self.assertNotIn("delete_selected", modele_admin.get_actions(requete))

    def test_source_d_une_ligne_confirmee_reste_corrigeable(self):
        lim = limites()
        lim.confirme = True
        lim.save()
        lim.source = "Texte du Journal officiel"
        lim.save()
        self.assertEqual(LimitesContrat.objects.get().source, "Texte du Journal officiel")


class ContratsTests(Preparation):
    def test_rang_de_renouvellement_deduit_de_la_chaine(self):
        c1 = self.contrat(self.alpha, date(2025, 1, 1), date(2025, 12, 31), statut="expired", nom="C1")
        c2 = self.contrat(self.alpha, date(2026, 1, 1), date(2027, 6, 30), nom="C2")
        s1 = ContratSocle.objects.create(contrat=c1, type_contrat=self.cdd)
        s2 = ContratSocle.objects.create(contrat=c2, type_contrat=self.cdd, contrat_precedent=c1)
        self.assertEqual(s1.rang_renouvellement, 0)
        self.assertEqual(s2.rang_renouvellement, 1)

    def test_contrat_precedent_d_un_autre_agent_refuse(self):
        c1 = self.contrat(self.bravo, date(2025, 1, 1), date(2025, 12, 31), statut="expired")
        c2 = self.contrat(self.alpha, date(2026, 1, 1), date(2027, 6, 30))
        with self.assertRaises(ValidationError) as erreur:
            ContratSocle.objects.create(contrat=c2, type_contrat=self.cdd, contrat_precedent=c1)
        self.assertIn("contrat_precedent", erreur.exception.message_dict)

    def test_contrat_ne_se_suit_pas_lui_meme(self):
        c = self.contrat(self.alpha, date(2026, 1, 1), date(2027, 6, 30))
        with self.assertRaises(ValidationError):
            ContratSocle.objects.create(contrat=c, type_contrat=self.cdd, contrat_precedent=c)

    def test_fin_d_essai_avant_le_debut_refusee(self):
        c = self.contrat(self.alpha, date(2026, 1, 1))
        with self.assertRaises(ValidationError):
            ContratSocle.objects.create(contrat=c, type_contrat=self.cdi, fin_essai=date(2025, 12, 1))

    def test_contrat_precedent_posterieur_refuse(self):
        c1 = self.contrat(self.alpha, date(2026, 1, 1), date(2027, 6, 30), nom="C1")
        c2 = self.contrat(self.alpha, date(2025, 1, 1), date(2025, 12, 31), statut="expired", nom="C2")
        with self.assertRaises(ValidationError) as erreur:
            ContratSocle.objects.create(contrat=c2, type_contrat=self.cdd, contrat_precedent=c1)
        self.assertIn("contrat_precedent", erreur.exception.message_dict)

    def test_fin_d_essai_apres_la_fin_du_contrat_refusee(self):
        c = self.contrat(self.alpha, date(2026, 1, 1), date(2027, 6, 30))
        with self.assertRaises(ValidationError) as erreur:
            ContratSocle.objects.create(contrat=c, type_contrat=self.cdd, fin_essai=date(2027, 7, 1))
        self.assertIn("fin_essai", erreur.exception.message_dict)

    def test_chaine_en_boucle_en_base_ne_fait_pas_planter(self):
        limites()
        c1 = self.contrat(self.alpha, date(2025, 1, 1), date(2025, 12, 31), statut="expired", nom="C1")
        c2 = self.contrat(self.alpha, date(2026, 1, 1), date(2027, 6, 30), nom="C2")
        ContratSocle.objects.create(contrat=c1, type_contrat=self.cdd)
        s2 = ContratSocle.objects.create(contrat=c2, type_contrat=self.cdd, contrat_precedent=c1)
        ContratSocle.objects.filter(contrat_id=c1.pk).update(contrat_precedent_id=c2.pk)  # boucle forcée en base
        self.assertIsNone(ContratSocle.objects.get(pk=s2.pk).rang_renouvellement)
        alertes_du_jour(date(2027, 1, 15))

    def test_suppression_de_l_agent_malgre_une_chaine(self):
        c1 = self.contrat(self.alpha, date(2025, 1, 1), date(2025, 12, 31), statut="expired", nom="C1")
        c2 = self.contrat(self.alpha, date(2026, 1, 1), date(2027, 6, 30), nom="C2")
        ContratSocle.objects.create(contrat=c1, type_contrat=self.cdd)
        ContratSocle.objects.create(contrat=c2, type_contrat=self.cdd, contrat_precedent=c1)
        c1.delete()
        self.assertIsNone(ContratSocle.objects.get(contrat_id=c2.pk).contrat_precedent)

    def test_brouillon_ignore(self):
        limites()
        c = self.contrat(self.alpha, date(2026, 3, 1), date(2027, 2, 10), statut="draft")
        ContratSocle.objects.create(contrat=c, type_contrat=self.cdd)
        self.assertEqual(alertes_du_jour(date(2027, 1, 15)).alertes, [])

    def test_alertes_du_jour_depuis_la_base(self):
        limites()
        c = self.contrat(self.alpha, date(2026, 3, 1), date(2027, 2, 10))
        ContratSocle.objects.create(contrat=c, type_contrat=self.cdd)
        self.contrat(self.bravo, date(2026, 1, 1))  # sans complément : compté à part
        resultat = alertes_du_jour(date(2027, 1, 15))
        self.assertEqual([(a.genre, a.agent) for a in resultat.alertes], [(regles.ECHEANCE_CDD, "T-001")])
        self.assertEqual(resultat.contrats_sans_type, 1)

    def test_agent_inactif_ignore(self):
        limites()
        c = self.contrat(self.alpha, date(2026, 3, 1), date(2027, 2, 10))
        ContratSocle.objects.create(contrat=c, type_contrat=self.cdd)
        self.alpha.is_active = False
        self.alpha.save()
        self.assertEqual(alertes_du_jour(date(2027, 1, 15)).alertes, [])


class CommandeAlertesTests(Preparation):
    def test_totaux_et_matricules(self):
        from io import StringIO

        from django.core.management import call_command

        limites()
        c = self.contrat(self.alpha, date(2026, 3, 1), date(2027, 2, 10))
        ContratSocle.objects.create(contrat=c, type_contrat=self.cdd)
        sortie = StringIO()
        call_command("jed_socle_alertes", "--date", "2027-01-15", stdout=sortie)
        texte = sortie.getvalue()
        self.assertIn("Alertes du 2027-01-15 : 1", texte)
        self.assertIn("T-001 echeance_cdd 2027-02-10", texte)
        self.assertNotIn("Alpha", texte)

    def test_sans_limites_erreur(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError

        with self.assertRaises(CommandError):
            call_command("jed_socle_alertes", "--date", "2027-01-15")


class ChampsDuRegistreTests(TestCase):
    """Matricule du registre et nationalité (décision du 1er janvier 2027)."""

    def setUp(self):
        from base.models import Company

        Company.objects.create(company="Société Test", hq=True)
        self.a = Employee.objects.create(employee_first_name="Agent", employee_last_name="Un", email="a@exemple.test",
                                         phone="000000000")
        self.b = Employee.objects.create(employee_first_name="Agent", employee_last_name="Deux",
                                         email="b@exemple.test", phone="000000000")

    def test_champs_enregistres(self):
        dossier = DossierSocle.objects.create(employe=self.a, matricule_registre=" R-1 ", nationalite="Fictive")
        dossier.refresh_from_db()
        self.assertEqual((dossier.matricule_registre, dossier.nationalite), ("R-1", "Fictive"))

    def test_matricule_du_registre_unique_et_vide_permis(self):
        from django.core.exceptions import ValidationError

        DossierSocle.objects.create(employe=self.a, matricule_registre="R-1")
        with self.assertRaises(ValidationError):
            DossierSocle.objects.create(employe=self.b, matricule_registre="R-1")
        DossierSocle.objects.filter(employe_id=self.a.pk).update(matricule_registre=None)
        DossierSocle.objects.create(employe=self.b, matricule_registre="")
        self.assertIsNone(DossierSocle.objects.get(employe_id=self.b.pk).matricule_registre)
