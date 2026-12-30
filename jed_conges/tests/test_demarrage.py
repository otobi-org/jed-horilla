"""
Démarrage des congés au 1er janvier 2027 et reliquat antérieur (section 8 de
data/referentiels/regles-conges-horilla.md, cas de recette 10 et 11).
"""

from datetime import date, timedelta
from io import StringIO

from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings

from jed_conges import reliquats
from jed_conges.models import RegleTypeConge, SaisieReliquat
from jed_conges.tests.outils import Monde, attribuer, circuit, commande, demander, en_tant_que, type_conge
from jed_conges.tests.test_circuit import lundi
from jed_conges.tests.test_recette import approuver_sans_circuit, codes_de_refus
from leave.forms import AvailableLeaveUpdateForm
from leave.methods import run_missed_resets
from leave.models import AvailableLeave, LeaveRequest


def piece():
    return SimpleUploadedFile("validation.pdf", b"%PDF-1.4 fictif", content_type="application/pdf")


def solde(employe, code):
    return AvailableLeave.objects.get(employee_id=employe, leave_type_id=type_conge(code))


def acquisition(code, jour):
    run_missed_resets(type_conge(code), "Acquisition mensuelle", "Expiration", today_date=jour)


class MondeAvecRH(Monde):
    """Le monde de test, avec le groupe « RH » dont le titulaire RH est membre."""

    def __init__(self):
        super().__init__()
        self.groupe_rh, _cree = Group.objects.get_or_create(name="RH")
        self.rh.employee_user_id.groups.add(self.groupe_rh)


class DemarrageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.monde = MondeAvecRH()
        commande("jed_conges_parametrage")

    def test_onze_types_dont_le_reliquat(self):
        self.assertEqual(RegleTypeConge.objects.count(), 11)
        reliquat = type_conge("REL")
        self.assertEqual(reliquat.name, "Reliquat antérieur à 2027")
        self.assertEqual(reliquat.payment, "paid")
        self.assertFalse(reliquat.reset)  # ni acquisition ni remise à zéro
        self.assertEqual(reliquat.total_days, 0)
        self.assertEqual(reliquat.exclude_holiday, "yes")
        regle = reliquat.regle_jed
        self.assertEqual((regle.circuit, regle.circuit_long), ("N1,RH", "N1,RH,DE"))
        self.assertTrue(regle.delai_demande)
        self.assertTrue(regle.saisie_rh)
        self.assertEqual(regle.consomme_avant, "CA")

    def test_cas_11_zero_au_1er_janvier_2027_deux_jours_au_31_janvier(self):
        commande("jed_conges_attribution", "--date", "2027-01-01")
        annuel = solde(self.monde.agent, "CA")
        self.assertEqual(annuel.total_leave_days, 0)
        acquisition("CA", date(2027, 1, 1))
        annuel.refresh_from_db()
        self.assertEqual(annuel.total_leave_days, 0)
        acquisition("CA", date(2027, 1, 30))
        annuel.refresh_from_db()
        self.assertEqual(annuel.total_leave_days, 0)
        acquisition("CA", date(2027, 1, 31))
        annuel.refresh_from_db()
        self.assertEqual(annuel.total_leave_days, 2)
        acquisition("CA", date(2027, 2, 28))
        annuel.refresh_from_db()
        self.assertEqual(annuel.total_leave_days, 4)

    def test_une_attribution_lancee_avant_le_demarrage_ne_credite_rien_en_2026(self):
        rapport = commande("jed_conges_attribution", "--date", "2026-12-15")
        self.assertIn("01/01/2027", rapport)
        for code in ("CA", "PF", "REL"):
            self.assertEqual(solde(self.monde.agent, code).assigned_date, date(2027, 1, 1), code)
        acquisition("CA", date(2026, 12, 31))
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 0)
        acquisition("CA", date(2027, 1, 31))
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 2)

    @override_settings(JED_CONGES_DEMARRAGE=date(2026, 6, 1))
    def test_la_date_de_demarrage_est_un_reglage(self):
        commande("jed_conges_attribution", "--date", "2026-12-15")
        self.assertEqual(solde(self.monde.agent, "CA").assigned_date, date(2026, 12, 15))

    def test_un_agent_sans_date_d_entree_acquiert_le_conge_annuel_sans_reliquat(self):
        sans_date = self.monde.employe("Sansdate", entree=None)
        rapport = commande("jed_conges_attribution", "--date", "2027-01-01")
        self.assertTrue(AvailableLeave.objects.filter(employee_id=sans_date, leave_type_id=type_conge("CA")).exists())
        self.assertFalse(AvailableLeave.objects.filter(employee_id=sans_date, leave_type_id=type_conge("REL")).exists())
        self.assertIn("Ayants droit sans date d'entrée : 1", rapport)
        acquisition("CA", date(2027, 1, 31))
        self.assertEqual(solde(sans_date, "CA").total_leave_days, 2)

    def test_l_attribution_rejouee_ne_touche_pas_aux_soldes(self):
        commande("jed_conges_attribution", "--date", "2027-01-01")
        acquisition("CA", date(2027, 1, 31))
        rapport = commande("jed_conges_attribution", "--date", "2027-02-10")
        self.assertIn("Attributions créées : 0", rapport)
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 2)

    def test_une_attribution_le_dernier_jour_du_mois_credite_ce_mois(self):
        commande("jed_conges_attribution", "--date", "2027-01-31")
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 2)
        acquisition("CA", date(2027, 1, 31))
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 2)  # pas de double crédit
        acquisition("CA", date(2027, 2, 27))
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 2)
        acquisition("CA", date(2027, 2, 28))
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 4)

    def test_une_attribution_la_veille_de_la_fin_du_mois_part_de_zero(self):
        commande("jed_conges_attribution", "--date", "2027-01-30")
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 0)
        acquisition("CA", date(2027, 1, 31))
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 2)

    def test_fevrier_d_une_annee_bissextile_est_credite_le_29(self):
        commande("jed_conges_attribution", "--date", "2028-02-01")
        acquisition("CA", date(2028, 2, 28))
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 0)
        acquisition("CA", date(2028, 2, 29))
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 2)
        acquisition("CA", date(2028, 3, 31))
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 4)


class ReliquatTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.monde = MondeAvecRH()
        commande("jed_conges_parametrage")
        commande("jed_conges_attribution", "--date", "2027-01-01")

    def saisir(self, jours, employe=None, auteur=None, **champs):
        return reliquats.saisir(
            employe or self.monde.agent,
            jours,
            piece=champs.pop("piece", piece()),
            auteur=(auteur or self.monde.rh).employee_user_id,
            **champs,
        )

    # --- Saisie réservée aux RH et historisée ---------------------------------

    def test_la_saisie_des_rh_fixe_le_solde_et_laisse_une_trace(self):
        saisie = self.saisir(12)
        self.assertEqual(solde(self.monde.agent, "REL").total_leave_days, 12)
        self.assertEqual((saisie.avant, saisie.apres), (0, 12))
        self.assertEqual(saisie.auteur, self.monde.rh.employee_user_id)
        self.assertEqual(saisie.employe, self.monde.agent)
        self.assertIsNotNone(saisie.saisi_le)
        self.assertTrue(saisie.piece.name)
        correction = self.saisir(10.5)
        self.assertEqual((correction.avant, correction.apres), (12, 10.5))
        self.assertEqual(SaisieReliquat.objects.filter(employe=self.monde.agent).count(), 2)
        self.assertEqual(solde(self.monde.agent, "REL").total_leave_days, 10.5)

    def test_seul_le_groupe_rh_saisit_un_reliquat(self):
        for auteur in (self.monde.agent, self.monde.chef, self.monde.directeur):
            with self.assertRaises(PermissionDenied):
                self.saisir(5, auteur=auteur)
        self.assertEqual(solde(self.monde.agent, "REL").total_leave_days, 0)
        self.assertFalse(SaisieReliquat.objects.exists())

    @override_settings(JED_CONGES_GROUPE_RH="Personnel")
    def test_le_groupe_des_rh_est_un_reglage(self):
        with self.assertRaises(PermissionDenied):
            self.saisir(5)

    def test_la_piece_de_validation_est_obligatoire(self):
        with self.assertRaises(ValidationError):
            self.saisir(5, piece=None)
        self.assertFalse(SaisieReliquat.objects.exists())

    def test_un_reliquat_negatif_est_refuse(self):
        with self.assertRaises(ValidationError):
            self.saisir(-1)

    def test_le_reliquat_se_saisit_par_demi_journee(self):
        for jours in (0.3, 4.25, 0.1):
            with self.assertRaises(ValidationError, msg=jours):
                self.saisir(jours)
        self.assertFalse(SaisieReliquat.objects.exists())
        for jours in (4.5, 0.5, 7):
            self.saisir(jours)
            self.assertEqual(solde(self.monde.agent, "REL").total_leave_days, jours)

    @override_settings(JED_CONGES_PAS_RELIQUAT=1.0)
    def test_le_pas_de_saisie_est_un_reglage(self):
        with self.assertRaises(ValidationError):
            self.saisir(4.5)
        self.saisir(4)

    def test_la_piece_est_un_pdf_ou_une_image(self):
        refusees = (
            SimpleUploadedFile("validation.exe", b"MZ fictif"),
            SimpleUploadedFile("validation.html", b"<html>"),
            SimpleUploadedFile("validation", b"%PDF-1.4 fictif"),  # sans extension
            SimpleUploadedFile("validation.pdf", b"<html>pas un PDF"),  # contenu qui dément l'extension
            SimpleUploadedFile("validation.png", b"%PDF-1.4 fictif"),
        )
        for fichier in refusees:
            with self.assertRaises(ValidationError, msg=fichier.name):
                self.saisir(5, piece=fichier)
        self.assertFalse(SaisieReliquat.objects.exists())
        acceptees = (
            SimpleUploadedFile("validation.PDF", b"%PDF-1.7 fictif"),
            SimpleUploadedFile("validation.png", b"\x89PNG\r\n\x1a\n fictif"),
            SimpleUploadedFile("validation.jpg", b"\xff\xd8\xff\xe0 fictif"),
            SimpleUploadedFile("validation.jpeg", b"\xff\xd8\xff\xe1 fictif"),
        )
        for fichier in acceptees:
            self.saisir(5, piece=fichier)
        self.assertEqual(SaisieReliquat.objects.count(), 4)

    @override_settings(JED_CONGES_PIECE_TAILLE_MAX_MO=1)
    def test_la_piece_a_une_taille_maximale(self):
        trop_grosse = SimpleUploadedFile("validation.pdf", b"%PDF-1.4" + b"0" * (1024 * 1024))
        with self.assertRaises(ValidationError):
            self.saisir(5, piece=trop_grosse)
        self.saisir(5, piece=SimpleUploadedFile("validation.pdf", b"%PDF-1.4" + b"0" * (1024 * 1024 - 8)))

    @override_settings(JED_CONGES_PIECE_EXTENSIONS=["pdf"])
    def test_les_types_de_piece_sont_un_reglage(self):
        with self.assertRaises(ValidationError):
            self.saisir(5, piece=SimpleUploadedFile("validation.png", b"\x89PNG\r\n\x1a\n fictif"))

    def test_pas_de_reliquat_sans_date_d_entree_ni_hors_des_ayants_droit(self):
        sans_date = self.monde.employe("Sansdate", entree=None)
        prestataire = self.monde.employe("Prestataire", emploi="Vacataire", entree=date(2020, 1, 1))
        for employe in (sans_date, prestataire):
            with self.assertRaises(ValidationError):
                self.saisir(5, employe=employe)

    def test_la_saisie_cree_le_solde_d_un_ayant_droit_pas_encore_attribue(self):
        nouveau = self.monde.employe("Nouveau", entree=date(2024, 5, 1))
        self.saisir(3, employe=nouveau)
        self.assertEqual(solde(nouveau, "REL").total_leave_days, 3)

    def test_l_ecran_des_soldes_de_horilla_ne_modifie_pas_un_reliquat(self):
        self.saisir(8)
        formulaire = AvailableLeaveUpdateForm(
            {"available_days": 20, "carryforward_days": 0}, instance=solde(self.monde.agent, "REL")
        )
        with en_tant_que(superutilisateur=True):
            self.assertFalse(formulaire.is_valid())
        self.assertEqual(solde(self.monde.agent, "REL").total_leave_days, 8)

    def test_l_ecran_des_soldes_de_horilla_modifie_toujours_les_autres_types(self):
        formulaire = AvailableLeaveUpdateForm(
            {"available_days": 6, "carryforward_days": 0}, instance=solde(self.monde.agent, "CA")
        )
        with en_tant_que(superutilisateur=True):
            self.assertTrue(formulaire.is_valid(), formulaire.errors)

    def test_l_historique_ne_se_modifie_pas(self):
        saisie = self.saisir(8)
        saisie.apres = 30
        with self.assertRaises(ValidationError):
            saisie.save()
        with self.assertRaises(ValidationError):
            saisie.delete()

    # --- Cas 10 : ni acquisition ni remise à zéro, consommé avant le congé annuel ---

    def test_cas_10_le_reliquat_n_acquiert_rien_et_n_est_pas_remis_a_zero(self):
        self.saisir(9)
        for jour in (date(2027, 1, 31), date(2027, 12, 31), date(2028, 1, 1), date(2028, 6, 30)):
            acquisition("REL", jour)
        self.assertEqual(solde(self.monde.agent, "REL").total_leave_days, 9)

    def test_cas_10_le_reliquat_se_pose_avant_le_conge_annuel(self):
        self.saisir(4)
        annuel = solde(self.monde.agent, "CA")
        annuel.available_days = 10
        annuel.save()
        debut = lundi()
        with self.assertRaises(ValidationError) as refus:
            demander(self.monde.agent, "CA", debut, debut + timedelta(days=1))
        self.assertIn("jed_reliquat_d_abord", codes_de_refus(refus.exception))

        # Le reliquat est posé : tant que la demande est en attente, il compte comme consommé.
        demande = demander(self.monde.agent, "REL", debut, debut + timedelta(days=3))
        self.assertEqual(demande.requested_days, 4)
        suite = demander(self.monde.agent, "CA", debut + timedelta(days=7), debut + timedelta(days=8))
        self.assertEqual(suite.status, "requested")

        # Le débit se fait sur le reliquat, pas sur le congé annuel.
        approuver_sans_circuit(demande)
        self.assertEqual(solde(self.monde.agent, "REL").total_leave_days, 0)
        self.assertEqual(solde(self.monde.agent, "CA").total_leave_days, 10)

    def test_un_reliquat_partiellement_pose_bloque_encore_le_conge_annuel(self):
        self.saisir(4)
        annuel = solde(self.monde.agent, "CA")
        annuel.available_days = 10
        annuel.save()
        debut = lundi()
        demander(self.monde.agent, "REL", debut, debut + timedelta(days=1))
        with self.assertRaises(ValidationError) as refus:
            demander(self.monde.agent, "CA", debut + timedelta(days=7), debut + timedelta(days=8))
        self.assertIn("jed_reliquat_d_abord", codes_de_refus(refus.exception))

    def test_un_reliquat_remis_a_zero_par_les_rh_libere_le_conge_annuel(self):
        self.saisir(4)
        annuel = solde(self.monde.agent, "CA")
        annuel.available_days = 10
        annuel.save()
        debut = lundi()
        with self.assertRaises(ValidationError):
            demander(self.monde.agent, "CA", debut, debut + timedelta(days=1))
        self.saisir(0)
        demande = demander(self.monde.agent, "CA", debut, debut + timedelta(days=1))
        self.assertEqual(demande.status, "requested")

    def test_un_reliquat_de_plus_de_dix_jours_passe_par_le_directeur(self):
        self.saisir(20)
        debut = lundi()
        courte = demander(self.monde.agent, "REL", debut, debut + timedelta(days=5))
        self.assertEqual(courte.requested_days, 6)
        self.assertEqual(circuit(courte), [self.monde.chef, self.monde.rh])
        longue = demander(self.monde.agent, "REL", debut + timedelta(days=14), debut + timedelta(days=25))
        self.assertEqual(longue.requested_days, 11)
        self.assertEqual(circuit(longue), [self.monde.chef, self.monde.rh, self.monde.directeur])

    def test_sans_reliquat_le_conge_annuel_se_pose(self):
        annuel = solde(self.monde.agent, "CA")
        annuel.available_days = 10
        annuel.save()
        debut = lundi()
        demande = demander(self.monde.agent, "CA", debut, debut + timedelta(days=1))
        self.assertEqual(demande.status, "requested")

    def test_le_reliquat_suit_le_delai_de_demande_du_conge_annuel(self):
        self.saisir(4)
        demain = date.today() + timedelta(days=1)
        with self.assertRaises(ValidationError) as refus:
            demander(self.monde.agent, "REL", demain, demain)
        self.assertIn("jed_delai", codes_de_refus(refus.exception))

    # --- Contrôle annuel --------------------------------------------------------

    def test_le_controle_compte_les_reliquats_restants_et_ceux_sans_saisie(self):
        self.saisir(4)
        # Un solde de reliquat écrit sans passer par la saisie des RH (import, API).
        AvailableLeave.objects.filter(pk=solde(self.monde.chef, "REL").pk).update(available_days=7, total_leave_days=7)
        sortie = StringIO()
        call_command("jed_conges_controle", "--annee", "2027", stdout=sortie)
        rapport = sortie.getvalue()
        self.assertIn("Agents avec un reliquat restant : 2", rapport)
        self.assertIn("Reliquats qui ne correspondent à aucune saisie des RH : 1", rapport)
        self.assertIn("Reliquats au-dessus du plafond de report (72 jours) : 0", rapport)

    def test_le_controle_signale_un_reliquat_au_dessus_du_plafond_de_report(self):
        self.saisir(80)
        rapport = commande("jed_conges_controle", "--annee", "2027")
        self.assertIn("Reliquats au-dessus du plafond de report (72 jours) : 1", rapport)

    def test_le_controle_signale_un_reliquat_supprime_apres_une_saisie(self):
        self.saisir(4)
        rapport = commande("jed_conges_controle", "--annee", "2027")
        self.assertIn("Reliquats supprimés après une saisie des RH : 0", rapport)
        AvailableLeave.objects.filter(pk=solde(self.monde.agent, "REL").pk).delete()
        rapport = commande("jed_conges_controle", "--annee", "2027")
        self.assertIn("Reliquats supprimés après une saisie des RH : 1", rapport)

    def test_le_controle_signale_un_reliquat_baisse_sans_conge_pris(self):
        self.saisir(8)
        rapport = commande("jed_conges_controle", "--annee", "2027")
        self.assertIn("Reliquats plus bas que la dernière saisie des RH, congés pris déduits : 0", rapport)
        # Baisse hors de la saisie des RH (mise à jour en lot de Horilla, API, console).
        AvailableLeave.objects.filter(pk=solde(self.monde.agent, "REL").pk).update(available_days=3, total_leave_days=3)
        rapport = commande("jed_conges_controle", "--annee", "2027")
        self.assertIn("Reliquats plus bas que la dernière saisie des RH, congés pris déduits : 1", rapport)

    def test_le_controle_ne_signale_pas_la_baisse_due_a_un_conge_pris(self):
        self.saisir(8)
        debut = lundi()
        demande = demander(self.monde.agent, "REL", debut, debut + timedelta(days=3))
        approuver_sans_circuit(demande)
        self.assertEqual(solde(self.monde.agent, "REL").total_leave_days, 4)
        self.assertEqual(LeaveRequest.objects.get(pk=demande.pk).status, "approved")
        rapport = commande("jed_conges_controle", "--annee", "2027")
        self.assertIn("Reliquats plus bas que la dernière saisie des RH, congés pris déduits : 0", rapport)
        self.assertIn("Reliquats qui ne correspondent à aucune saisie des RH : 0", rapport)


class EcranDesReliquatsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.monde = MondeAvecRH()
        commande("jed_conges_parametrage")
        commande("jed_conges_attribution", "--date", "2027-01-01")

    def test_l_ecran_est_reserve_au_groupe_rh(self):
        self.client.force_login(self.monde.chef.employee_user_id)
        self.assertEqual(self.client.get("/conges/reliquats/").status_code, 403)
        self.client.force_login(self.monde.rh.employee_user_id)
        self.assertEqual(self.client.get("/conges/reliquats/").status_code, 200)

    def test_la_saisie_par_l_ecran(self):
        self.client.force_login(self.monde.rh.employee_user_id)
        reponse = self.client.post(
            "/conges/reliquats/", {"employe": self.monde.agent.pk, "jours": "6.5", "piece": piece()}
        )
        self.assertEqual(reponse.status_code, 302)
        self.assertEqual(solde(self.monde.agent, "REL").total_leave_days, 6.5)
        saisie = SaisieReliquat.objects.get()
        self.assertEqual(saisie.auteur, self.monde.rh.employee_user_id)

    def test_un_agent_hors_rh_ne_saisit_pas_par_l_ecran(self):
        self.client.force_login(self.monde.chef.employee_user_id)
        reponse = self.client.post(
            "/conges/reliquats/", {"employe": self.monde.agent.pk, "jours": "6", "piece": piece()}
        )
        self.assertEqual(reponse.status_code, 403)
        self.assertFalse(SaisieReliquat.objects.exists())

    def test_la_piece_n_est_servie_qu_aux_rh(self):
        saisie = reliquats.saisir(self.monde.agent, 3, piece=piece(), auteur=self.monde.rh.employee_user_id)
        self.client.force_login(self.monde.chef.employee_user_id)
        self.assertEqual(self.client.get(f"/conges/reliquats/{saisie.pk}/piece/").status_code, 403)
        self.client.force_login(self.monde.rh.employee_user_id)
        self.assertEqual(self.client.get(f"/conges/reliquats/{saisie.pk}/piece/").status_code, 200)

    def test_sans_connexion_ni_l_ecran_ni_la_piece_ne_sont_servis(self):
        saisie = reliquats.saisir(self.monde.agent, 3, piece=piece(), auteur=self.monde.rh.employee_user_id)
        self.client.logout()
        for adresse in ("/conges/reliquats/", f"/conges/reliquats/{saisie.pk}/piece/"):
            reponse = self.client.get(adresse)
            self.assertIn(reponse.status_code, (302, 403), adresse)
            self.assertNotEqual(reponse.status_code, 200, adresse)
        reponse = self.client.post(
            "/conges/reliquats/", {"employe": self.monde.agent.pk, "jours": "6", "piece": piece()}
        )
        self.assertIn(reponse.status_code, (302, 403))
        self.assertEqual(SaisieReliquat.objects.count(), 1)

    def test_par_l_ecran_la_piece_est_obligatoire(self):
        self.client.force_login(self.monde.rh.employee_user_id)
        reponse = self.client.post("/conges/reliquats/", {"employe": self.monde.agent.pk, "jours": "6"})
        self.assertEqual(reponse.status_code, 200)
        self.assertTrue(reponse.context["formulaire"].errors.get("piece"))
        self.assertFalse(SaisieReliquat.objects.exists())
        self.assertEqual(solde(self.monde.agent, "REL").total_leave_days, 0)

    def test_par_l_ecran_un_reliquat_hors_du_pas_ou_une_piece_refusee_reste_sur_le_formulaire(self):
        self.client.force_login(self.monde.rh.employee_user_id)
        envois = (
            {"employe": self.monde.agent.pk, "jours": "0.3", "piece": piece()},
            {"employe": self.monde.agent.pk, "jours": "6", "piece": SimpleUploadedFile("validation.exe", b"MZ")},
        )
        for envoi in envois:
            reponse = self.client.post("/conges/reliquats/", envoi)
            self.assertEqual(reponse.status_code, 200)
            self.assertTrue(reponse.context["formulaire"].errors)
        self.assertFalse(SaisieReliquat.objects.exists())

    def test_l_historique_est_pagine_et_se_filtre_par_agent(self):
        auteur = self.monde.rh.employee_user_id
        for numero in range(55):
            reliquats.saisir(self.monde.agent, numero % 5, piece=piece(), auteur=auteur)
        for _numero in range(3):
            reliquats.saisir(self.monde.chef, 2, piece=piece(), auteur=auteur)
        self.client.force_login(auteur)
        premiere = self.client.get("/conges/reliquats/")
        self.assertEqual(len(premiere.context["saisies"]), 50)
        self.assertEqual(premiere.context["saisies"].paginator.count, 58)
        seconde = self.client.get("/conges/reliquats/?page=2")
        self.assertEqual(len(seconde.context["saisies"]), 8)
        # Les saisies les plus anciennes restent consultables.
        plus_ancienne = SaisieReliquat.objects.order_by("saisi_le", "pk").first()
        self.assertIn(plus_ancienne, list(seconde.context["saisies"]))
        filtree = self.client.get(f"/conges/reliquats/?agent={self.monde.chef.pk}")
        self.assertEqual(len(filtree.context["saisies"]), 3)
        self.assertTrue(all(saisie.employe == self.monde.chef for saisie in filtree.context["saisies"]))
        self.assertEqual(self.client.get("/conges/reliquats/?page=99").status_code, 200)
        for valeur in ("abc", "²", "-1", "1e3", "9" * 40):  # « ² » : chiffre pour isdigit(), pas pour int()
            reponse = self.client.get("/conges/reliquats/", {"agent": valeur})
            self.assertEqual(reponse.status_code, 200, valeur)
