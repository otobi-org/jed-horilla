"""Paramétrage des congés : types de la section 3, repos hebdomadaire, barème d'ancienneté."""

from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from base.models import Company, CompanyLeaves
from jed_conges import parametres
from jed_conges.management.commands.jed_conges_parametrage import _empreinte, valeurs_du_type
from jed_conges.models import ElementParametre, MajorationAnciennete, RegleTypeConge
from jed_conges.tests.outils import commande, type_conge
from jed_fiches_poste.models import tout
from leave.forms import LEAVE_MAX_LIMIT
from leave.models import LeaveType

NOMS = {
    "CA": "Congé annuel",
    "REL": "Reliquat antérieur à 2027",
    "PF": "Permission familiale",
    "MAT": "Congé de maternité",
    "MAL": "Absence pour maladie",
    "AT": "Accident travail, maladie pro.",
    "SYN": "Absence syndicale",
    "ABS": "Absence courte non rémunérée",
    "CSS": "Congé sans solde",
    "VEU": "Congé de veuvage",
    "REC": "Récupération",
}


def parametrer(*options):
    return commande("jed_conges_parametrage", *options)


def repos():
    return sorted(tout(CompanyLeaves).values_list("based_on_week", "based_on_week_day"))


class ParametrageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.societe = Company.objects.create(company="Société Test", hq=True)

    def test_les_onze_types_de_la_section_3_sont_crees(self):
        parametrer()
        self.assertEqual(tout(LeaveType).count(), 11)
        self.assertEqual({r.code: r.type_conge.name for r in RegleTypeConge.objects.all()}, NOMS)
        for conge in tout(LeaveType):
            self.assertLessEqual(len(conge.name), 30)
            self.assertEqual(conge.company_id, self.societe)
            self.assertEqual(conge.require_approval, "yes")
            self.assertFalse(conge.is_encashable)  # monétisation désactivée (section 2)

    def test_le_conge_annuel_s_acquiert_par_mois_et_se_reporte_sur_trois_ans(self):
        parametrer()
        annuel = type_conge("CA")
        self.assertEqual(annuel.payment, "paid")
        self.assertTrue(annuel.limit_leave)
        self.assertEqual(annuel.total_days, 2)  # 24 jours ouvrables par an (D1)
        self.assertTrue(annuel.reset)
        self.assertEqual((annuel.reset_based, annuel.reset_day), ("monthly", "last day"))  # crédit en fin de mois
        self.assertEqual(annuel.carryforward_type, "carryforward")
        self.assertEqual(annuel.carryforward_max, 72)
        self.assertEqual((annuel.exclude_holiday, annuel.exclude_company_leave), ("yes", "yes"))

    def test_le_nombre_affiche_par_horilla_est_le_droit_du_type(self):
        # Les écrans de Horilla affichent « count » ; le solde se calcule sur « total_days ».
        # Pour un type limité, compté en jours, les deux doivent porter le même chiffre.
        parametrer()
        for code, droit in (("CA", 2), ("PF", 15), ("MAT", 98), ("REC", 0)):
            conge = type_conge(code)
            self.assertEqual(conge.period_in, "day", code)
            self.assertEqual(conge.count, droit, code)
            self.assertEqual(conge.count, conge.total_days, code)

    def test_un_type_deja_charge_recoit_le_nombre_affiche_sans_forcer(self):
        # État de la base chargée avant la correction : « count » à 1, et l'empreinte prise sur cet état.
        parametrer()
        for lu in parametres.lire_types():
            conge = type_conge(lu.code)
            conge.count = 1.0
            conge.save()
            regle = RegleTypeConge.objects.get(type_conge=conge)
            ElementParametre.objects.filter(genre=ElementParametre.TYPE, objet_id=conge.pk).update(
                empreinte=_empreinte(conge, regle, valeurs_du_type(lu, parametres.OUVRABLES))
            )
        rapport = parametrer()
        self.assertNotIn("non écrasé", rapport)
        self.assertEqual(type_conge("PF").count, 15)
        self.assertEqual(type_conge("MAT").count, 98)
        self.assertIn("Types de congé mis à jour : 5", rapport)  # CA, REL, PF, MAT, REC
        self.assertEqual(type_conge("CSS").count, 1)  # sans plafond : laissé tel quel
        self.assertIn("Types de congé inchangés : 11", parametrer())

    def test_les_types_en_service_depuis_decembre_2026_sont_mis_a_jour_sans_forcer(self):
        # État de la base en service : dix types, congé annuel crédité le 1er du mois et réservé aux
        # agents dont la date d'entrée est connue, empreinte prise sur les champs de la règle d'alors.
        from jed_conges.management.commands.jed_conges_parametrage import CHAMPS_REGLE_2026_12

        parametrer()
        reliquat = type_conge("REL")
        ElementParametre.objects.filter(code="T-REL").delete()
        RegleTypeConge.objects.filter(code="REL").delete()
        reliquat.delete()
        for lu in parametres.lire_types():
            if lu.code == "REL":
                continue
            conge = type_conge(lu.code)
            if lu.code == "CA":
                conge.reset_day = "1"
                conge.save()
                RegleTypeConge.objects.filter(code="CA").update(date_entree=True)
            regle = RegleTypeConge.objects.get(type_conge=conge)
            ElementParametre.objects.filter(genre=ElementParametre.TYPE, objet_id=conge.pk).update(
                empreinte=_empreinte(conge, regle, valeurs_du_type(lu, parametres.OUVRABLES), CHAMPS_REGLE_2026_12)
            )
        rapport = parametrer()
        self.assertNotIn("non écrasé", rapport)
        self.assertIn("Types de congé créés : 1", rapport)
        self.assertIn("Types de congé mis à jour : 1", rapport)
        self.assertEqual(type_conge("CA").reset_day, "last day")
        self.assertFalse(RegleTypeConge.objects.get(code="CA").date_entree)
        self.assertIn("Types de congé inchangés : 11", parametrer())

    def test_un_type_modifie_dans_horilla_reste_protege(self):
        parametrer()
        conge = type_conge("PF")
        conge.total_days = 20
        conge.save()
        rapport = parametrer()
        self.assertIn("Type de congé modifié dans Horilla, non écrasé : T-PF", rapport)
        self.assertEqual(type_conge("PF").total_days, 20)

    def test_la_permission_familiale_est_plafonnee_a_quinze_jours_par_an(self):
        parametrer()
        permission = type_conge("PF")
        self.assertEqual(permission.payment, "paid")
        self.assertEqual(permission.total_days, 15)
        self.assertEqual(
            (permission.reset, permission.reset_based, permission.reset_month, permission.reset_day),
            (True, "yearly", "1", "1"),
        )
        self.assertEqual(permission.carryforward_type, "no carryforward")
        self.assertEqual(RegleTypeConge.objects.get(code="PF").anciennete_mois, 6)

    def test_la_maternite_compte_quatre_vingt_dix_huit_jours_calendaires(self):
        parametrer()
        maternite = type_conge("MAT")
        self.assertEqual(maternite.total_days, 98)
        self.assertFalse(maternite.reset)
        self.assertEqual((maternite.exclude_holiday, maternite.exclude_company_leave), ("no", "no"))
        self.assertEqual(RegleTypeConge.objects.get(code="MAT").sexe, "F")

    def test_les_types_sans_solde_fixe_ne_sont_pas_limites(self):
        parametrer()
        for code in ("MAL", "AT", "SYN", "ABS", "CSS", "VEU"):
            conge = type_conge(code)
            self.assertFalse(conge.limit_leave, code)
            self.assertEqual(conge.total_days, LEAVE_MAX_LIMIT, code)
        self.assertEqual({code: type_conge(code).payment for code in ("ABS", "CSS", "VEU")}, dict.fromkeys(("ABS", "CSS", "VEU"), "unpaid"))
        self.assertEqual(type_conge("MAL").exclude_holiday, "no")  # jours calendaires du certificat
        self.assertEqual(type_conge("SYN").exclude_holiday, "yes")

    def test_les_circuits_sont_ceux_de_la_section_5(self):
        parametrer()
        circuits = {r.code: (r.circuit, r.circuit_long) for r in RegleTypeConge.objects.all()}
        self.assertEqual(circuits["CA"], ("N1,RH", "N1,RH,DE"))
        self.assertEqual(circuits["PF"], ("N1,RH", ""))
        for code in ("MAL", "MAT", "AT"):
            self.assertEqual(circuits[code], ("RH", ""))
        for code in ("CSS", "VEU"):
            self.assertEqual(circuits[code], ("N1,RH,DE", ""))

    def test_en_jours_ouvrables_seul_le_dimanche_est_un_repos(self):
        parametrer()
        self.assertEqual(repos(), [(None, "6")])
        self.assertEqual(list(tout(CompanyLeaves).get().company_id.all()), [self.societe])

    @override_settings(JED_CONGES_UNITE="ouvres")
    def test_en_jours_ouvres_le_droit_passe_a_vingt_jours_et_le_samedi_est_un_repos(self):
        parametrer()
        annuel = type_conge("CA")
        self.assertAlmostEqual(annuel.total_days * 12, 20, places=6)
        self.assertEqual(annuel.count, annuel.total_days)
        self.assertEqual(annuel.carryforward_max, 60)
        self.assertEqual(repos(), [(None, "5"), (None, "6")])

    def test_revenir_aux_jours_ouvrables_retire_le_samedi_et_remet_deux_jours(self):
        with override_settings(JED_CONGES_UNITE="ouvres"):
            parametrer()
        parametrer()
        self.assertEqual(repos(), [(None, "6")])
        self.assertEqual(type_conge("CA").total_days, 2)
        self.assertEqual(tout(LeaveType).count(), 11)

    @override_settings(JED_CONGES_UNITE="calendaires")
    def test_une_unite_inconnue_est_refusee(self):
        with self.assertRaises(CommandError):
            parametrer()

    def test_un_second_passage_ne_cree_aucun_doublon(self):
        parametrer()
        rapport = parametrer()
        self.assertEqual(tout(LeaveType).count(), 11)
        self.assertEqual(RegleTypeConge.objects.count(), 11)
        self.assertEqual(tout(CompanyLeaves).count(), 1)
        self.assertEqual(MajorationAnciennete.objects.count(), 4)
        self.assertIn("Types de congé créés : 0", rapport)
        self.assertIn("Types de congé inchangés : 11", rapport)

    def test_l_essai_a_blanc_n_ecrit_rien(self):
        rapport = parametrer("--dry-run")
        self.assertEqual(tout(LeaveType).count(), 0)
        self.assertEqual(tout(CompanyLeaves).count(), 0)
        self.assertEqual(MajorationAnciennete.objects.count(), 0)
        self.assertEqual(ElementParametre.objects.count(), 0)
        self.assertIn("Essai à blanc", rapport)
        self.assertIn("Types de congé créés : 11", rapport)

    def test_le_rapport_liste_les_sept_decisions_et_leur_reglage(self):
        rapport = parametrer("--dry-run")
        for numero, reglage in enumerate(
            (
                "JED_CONGES_UNITE = ouvrables",
                "JED_CONGES_TYPES_EMPLOI = Permanent",
                "JED_CONGES_PRISE_ANTICIPEE = oui",
                "JED_CONGES_DELAI_DEMANDE = 15",
                "JED_CONGES_SEUIL_DIRECTEUR = 10",
                "JED_CONGES_MAJORATION_MERES = ccni",
                "JED_CONGES_JUSTIFICATIF_MALADIE = ccni",
            ),
            start=1,
        ):
            self.assertIn(f"D{numero}", rapport)
            self.assertIn(reglage, rapport)

    def test_un_type_modifie_dans_horilla_n_est_pas_ecrase(self):
        parametrer()
        annuel = type_conge("CA")
        annuel.total_days = 2.5
        annuel.save()
        rapport = parametrer()
        self.assertEqual(type_conge("CA").total_days, 2.5)
        self.assertIn("T-CA", rapport)
        self.assertIn("Types de congé protégés (modifiés dans Horilla) : 1", rapport)
        parametrer("--forcer", "T-CA")
        self.assertEqual(type_conge("CA").total_days, 2)

    def test_un_type_cree_a_la_main_sous_le_meme_nom_n_est_pas_double(self):
        LeaveType.objects.create(name="Congé annuel", total_days=30, company_id=self.societe)
        rapport = parametrer()
        self.assertEqual(tout(LeaveType).filter(name="Congé annuel").count(), 1)
        self.assertEqual(tout(LeaveType).get(name="Congé annuel").total_days, 30)
        self.assertFalse(RegleTypeConge.objects.filter(code="CA").exists())
        self.assertIn("créé à la main", rapport)

    def test_le_bareme_d_anciennete_vient_de_la_table_datee(self):
        parametrer()
        self.assertEqual(
            sorted(MajorationAnciennete.objects.values_list("annees", "jours")),
            [(10, 1), (15, 2), (20, 3), (25, 7)],
        )

    def test_une_ligne_du_bareme_corrigee_dans_l_interface_n_est_pas_ecrasee(self):
        parametrer()
        MajorationAnciennete.objects.filter(annees=10).update(jours=2)
        rapport = parametrer()
        self.assertEqual(MajorationAnciennete.objects.get(annees=10).jours, 2)
        self.assertIn("barème", rapport.lower())
