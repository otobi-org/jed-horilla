"""Circuit de validation de la section 5 (décision D5)."""

from datetime import date, timedelta

from django.test import TestCase, override_settings
from django.urls import reverse

from jed_conges.tests.outils import Monde, attribuer, circuit, commande, demander, en_tant_que, type_conge
from leave.models import LeaveRequest, LeaveRequestConditionApproval, LeaveType


def lundi(dans=30):
    """Un lundi, au moins « dans » jours après aujourd'hui (délai de la décision D4)."""
    jour = date.today() + timedelta(days=dans)
    return jour + timedelta(days=(7 - jour.weekday()) % 7)


class CircuitTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.monde = Monde()
        commande("jed_conges_parametrage")
        for employe in (cls.monde.directeur, cls.monde.rh, cls.monde.chef, cls.monde.agent):
            for code in ("CA", "PF", "MAL", "CSS", "VEU", "REC", "AT"):
                attribuer(employe, code, jours=30 if code == "CA" else None)

    def demande(self, employe, code, jours=1, debut=None):
        debut = debut or lundi()
        return demander(employe, code, debut, debut + timedelta(days=jours - 1))

    def test_conge_annuel_jusqu_a_dix_jours(self):
        demande = self.demande(self.monde.agent, "CA", jours=6)  # lundi à samedi
        self.assertEqual(demande.requested_days, 6)
        self.assertEqual(circuit(demande), [self.monde.chef, self.monde.rh])

    def test_conge_annuel_de_dix_jours_exactement(self):
        demande = self.demande(self.monde.agent, "CA", jours=11)  # un dimanche non décompté
        self.assertEqual(demande.requested_days, 10)
        self.assertEqual(circuit(demande), [self.monde.chef, self.monde.rh])

    def test_conge_annuel_de_plus_de_dix_jours(self):
        demande = self.demande(self.monde.agent, "CA", jours=12)
        self.assertEqual(demande.requested_days, 11)
        self.assertEqual(circuit(demande), [self.monde.chef, self.monde.rh, self.monde.directeur])

    @override_settings(JED_CONGES_SEUIL_DIRECTEUR=5)
    def test_le_seuil_du_directeur_est_un_reglage(self):
        demande = self.demande(self.monde.agent, "CA", jours=6)
        self.assertEqual(circuit(demande), [self.monde.chef, self.monde.rh, self.monde.directeur])

    def test_permission_familiale(self):
        self.assertEqual(circuit(self.demande(self.monde.agent, "PF", jours=3)), [self.monde.chef, self.monde.rh])

    def test_maladie_et_accident_du_travail_vont_aux_rh_seules(self):
        self.assertEqual(circuit(self.demande(self.monde.agent, "MAL", jours=3)), [self.monde.rh])
        self.assertEqual(
            circuit(self.demande(self.monde.agent, "AT", jours=3, debut=lundi(60))), [self.monde.rh]
        )

    def test_conge_sans_solde_et_veuvage_passent_par_le_directeur(self):
        attendu = [self.monde.chef, self.monde.rh, self.monde.directeur]
        self.assertEqual(circuit(self.demande(self.monde.agent, "CSS", jours=2)), attendu)
        self.assertEqual(circuit(self.demande(self.monde.agent, "VEU", jours=2, debut=lundi(60))), attendu)

    def test_recuperation_validee_par_le_responsable(self):
        solde = attribuer(self.monde.agent, "REC")
        solde.available_days = 2
        solde.save()
        self.assertEqual(circuit(self.demande(self.monde.agent, "REC")), [self.monde.chef])

    def test_agent_rattache_au_directeur(self):
        court = self.demande(self.monde.chef, "CA", jours=3)
        self.assertEqual(circuit(court), [self.monde.directeur, self.monde.rh])
        long = self.demande(self.monde.chef, "CA", jours=13, debut=lundi(60))
        self.assertEqual(circuit(long), [self.monde.directeur, self.monde.rh])

    def test_agent_sans_responsable_va_directement_aux_rh(self):
        isole = self.monde.employe("Isole", entree=date(2020, 1, 1))
        attribuer(isole, "CA", jours=30)
        self.assertEqual(circuit(self.demande(isole, "CA", jours=3)), [self.monde.rh])

    def test_personne_ne_valide_sa_propre_demande(self):
        self.assertEqual(circuit(self.demande(self.monde.rh, "CA", jours=3)), [self.monde.directeur])
        self.assertEqual(circuit(self.demande(self.monde.directeur, "CA", jours=3, debut=lundi(60))), [self.monde.rh])

    def test_un_type_hors_parametrage_jed_garde_la_validation_de_horilla(self):
        autre = LeaveType.objects.create(name="Type libre", total_days=5, company_id=self.monde.societe)
        from leave.models import AvailableLeave

        AvailableLeave.objects.create(employee_id=self.monde.agent, leave_type_id=autre, available_days=5)
        demande = LeaveRequest(
            employee_id=self.monde.agent, leave_type_id=autre, start_date=lundi(), end_date=lundi()
        )
        demande.save()
        self.assertEqual(circuit(demande), [])

    def test_une_demande_modifiee_refait_son_circuit_tant_que_personne_n_a_valide(self):
        demande = self.demande(self.monde.agent, "CA", jours=3)
        demande.end_date = demande.start_date + timedelta(days=12)
        demande.save()
        self.assertEqual(circuit(demande), [self.monde.chef, self.monde.rh, self.monde.directeur])
        self.assertEqual(LeaveRequestConditionApproval.objects.filter(leave_request_id=demande).count(), 3)

    def test_une_demande_allongee_apres_une_validation_repart_du_premier_niveau(self):
        # Sinon 3 jours validés par le responsable deviendraient 12 jours sans le Directeur exécutif.
        demande = self.demande(self.monde.agent, "CA", jours=3)
        self.approuver(self.monde.chef, demande)
        demande.refresh_from_db()
        demande.end_date = demande.start_date + timedelta(days=12)
        with en_tant_que(self.monde.agent):
            demande.full_clean()
            demande.save()
        self.assertEqual(circuit(demande), [self.monde.chef, self.monde.rh, self.monde.directeur])
        self.assertEqual(self.etat(demande), ("requested", []))
        self.approuver(self.monde.rh, demande)
        self.assertEqual(self.etat(demande), ("requested", []))

    def test_des_dates_changees_annulent_les_validations_meme_a_circuit_egal(self):
        demande = self.demande(self.monde.agent, "CA", jours=3)
        self.approuver(self.monde.chef, demande)
        demande.refresh_from_db()
        demande.end_date = demande.start_date + timedelta(days=4)
        demande.save()
        self.assertEqual(self.etat(demande), ("requested", []))

    def test_un_enregistrement_sans_changement_garde_les_validations(self):
        demande = self.demande(self.monde.agent, "CA", jours=3)
        self.approuver(self.monde.chef, demande)
        demande.refresh_from_db()
        demande.description = "Précision"
        demande.save()
        self.assertEqual(self.etat(demande), ("requested", [self.monde.chef]))

    # --- Ordre des validations, par les écrans de Horilla ---------------------

    def approuver(self, employe, demande):
        self.client.force_login(employe.employee_user_id)
        return self.client.get(reverse("request-approve", kwargs={"id": demande.pk}))

    def etat(self, demande):
        demande.refresh_from_db()
        approuves = LeaveRequestConditionApproval.objects.filter(leave_request_id=demande, is_approved=True)
        return demande.status, [ligne.manager_id for ligne in approuves.order_by("sequence")]

    def test_les_rh_ne_valident_pas_avant_le_responsable(self):
        demande = self.demande(self.monde.agent, "CA", jours=3)
        self.approuver(self.monde.rh, demande)
        self.assertEqual(self.etat(demande), ("requested", []))

    def test_le_directeur_ne_valide_pas_avant_les_niveaux_precedents(self):
        demande = self.demande(self.monde.agent, "CA", jours=13)
        self.approuver(self.monde.directeur, demande)
        self.assertEqual(self.etat(demande), ("requested", []))

    def test_la_demande_est_approuvee_apres_le_dernier_niveau(self):
        demande = self.demande(self.monde.agent, "CA", jours=12)
        solde = attribuer(self.monde.agent, "CA")
        avant = solde.available_days + solde.carryforward_days
        self.approuver(self.monde.chef, demande)
        self.assertEqual(self.etat(demande), ("requested", [self.monde.chef]))
        self.approuver(self.monde.rh, demande)
        self.assertEqual(self.etat(demande), ("requested", [self.monde.chef, self.monde.rh]))
        self.approuver(self.monde.directeur, demande)
        self.assertEqual(self.etat(demande)[0], "approved")
        solde.refresh_from_db()
        self.assertEqual(avant - (solde.available_days + solde.carryforward_days), 11)

    def test_un_responsable_hors_circuit_ne_valide_pas_une_maladie(self):
        demande = self.demande(self.monde.agent, "MAL", jours=2)
        self.approuver(self.monde.chef, demande)
        self.assertEqual(self.etat(demande), ("requested", []))
        self.approuver(self.monde.rh, demande)
        self.assertEqual(self.etat(demande)[0], "approved")

    def test_deux_niveaux_la_demande_est_approuvee_apres_les_rh(self):
        demande = self.demande(self.monde.agent, "CA", jours=3)
        self.approuver(self.monde.chef, demande)
        self.assertEqual(self.etat(demande), ("requested", [self.monde.chef]))
        self.approuver(self.monde.rh, demande)
        self.assertEqual(self.etat(demande), ("approved", [self.monde.chef, self.monde.rh]))
        self.assertEqual(demande.approved_available_days + demande.approved_carryforward_days, 3)

    def test_le_solde_n_est_debite_qu_une_fois(self):
        solde = attribuer(self.monde.agent, "CA")
        avant = solde.available_days + solde.carryforward_days
        demande = self.demande(self.monde.agent, "CA", jours=3)
        for niveau in (self.monde.chef, self.monde.rh, self.monde.rh):
            self.approuver(niveau, demande)
        solde.refresh_from_db()
        self.assertEqual(avant - (solde.available_days + solde.carryforward_days), 3)

    def test_une_demande_n_est_pas_approuvee_tant_qu_un_niveau_manque(self):
        # Horilla lit les niveaux sans les trier et peut prendre un niveau
        # intermédiaire pour le dernier : la clôture prématurée est refusée.
        from django.core.exceptions import PermissionDenied

        demande = self.demande(self.monde.agent, "CA", jours=12)
        LeaveRequestConditionApproval.objects.filter(leave_request_id=demande, sequence=1).update(is_approved=True)
        demande.status = "approved"
        with self.assertRaises(PermissionDenied):
            demande.save()
        self.assertEqual(self.etat(demande)[0], "requested")

    def test_un_administrateur_peut_approuver_seul(self):
        demande = self.demande(self.monde.agent, "CA", jours=12)
        LeaveRequestConditionApproval.objects.filter(leave_request_id=demande).update(is_approved=True)
        demande.status = "approved"
        demande.save()
        self.assertEqual(self.etat(demande)[0], "approved")

    def test_le_refus_par_un_niveau_reste_possible(self):
        demande = self.demande(self.monde.agent, "CA", jours=3)
        demande.status = "rejected"
        demande.save()
        self.assertEqual(self.etat(demande)[0], "rejected")

    # --- Chemins du cœur qui écrivent le solde avant la demande (API) ---------

    def api(self, employe, chemin, **donnees):
        from rest_framework.test import APIClient

        client = APIClient()
        client.force_authenticate(user=employe.employee_user_id)
        return client.put(chemin, data=donnees).status_code

    def debit(self, avant):
        solde = attribuer(self.monde.agent, "CA")
        solde.refresh_from_db()
        return avant - (solde.available_days + solde.carryforward_days)

    def solde_de_depart(self):
        solde = attribuer(self.monde.agent, "CA")
        return solde.available_days + solde.carryforward_days

    def test_par_l_api_un_niveau_qui_valide_deux_fois_ne_debite_rien(self):
        avant = self.solde_de_depart()
        demande = self.demande(self.monde.agent, "CA", jours=3)
        for _essai in range(3):
            self.api(self.monde.chef, f"/api/leave/approve/{demande.pk}/")
            self.assertEqual(self.etat(demande), ("requested", [self.monde.chef]))
            self.assertEqual(self.debit(avant), 0)
        self.api(self.monde.rh, f"/api/leave/approve/{demande.pk}/")
        self.assertEqual(self.etat(demande)[0], "approved")
        self.assertEqual(self.debit(avant), 3)

    def test_par_l_api_en_lot_les_rh_ne_passent_pas_avant_le_responsable(self):
        avant = self.solde_de_depart()
        demande = self.demande(self.monde.agent, "CA", jours=3)
        for _essai in range(2):
            self.api(self.monde.rh, "/api/leave/request-bulk-action/", leave_request_id=[demande.pk])
            self.assertEqual(self.etat(demande), ("requested", []))
            self.assertEqual(self.debit(avant), 0)
        self.approuver(self.monde.chef, demande)
        self.approuver(self.monde.rh, demande)
        self.assertEqual(self.etat(demande)[0], "approved")
        self.assertEqual(self.debit(avant), 3)

    def test_par_l_api_trois_niveaux_un_seul_debit(self):
        avant = self.solde_de_depart()
        demande = self.demande(self.monde.agent, "CA", jours=12)
        for niveau in (self.monde.chef, self.monde.rh, self.monde.directeur):
            self.assertEqual(self.etat(demande)[0], "requested")
            self.api(niveau, f"/api/leave/approve/{demande.pk}/")
        self.assertEqual(self.etat(demande)[0], "approved")
        self.assertEqual(self.debit(avant), 11)
        demande.refresh_from_db()
        self.assertEqual(demande.approved_available_days + demande.approved_carryforward_days, 11)

    # --- Demande refusée ---------------------------------------------------------

    def refuser(self, employe, demande):
        self.client.force_login(employe.employee_user_id)
        return self.client.post(
            reverse("request-cancel", kwargs={"id": demande.pk}), {"reason": "Refus"}, HTTP_HX_REQUEST="true"
        )

    def test_une_demande_refusee_par_un_niveau_n_est_plus_approuvable(self):
        avant = self.solde_de_depart()
        demande = self.demande(self.monde.agent, "CA", jours=3)
        self.refuser(self.monde.chef, demande)
        self.assertEqual(self.etat(demande)[0], "rejected")
        for niveau in (self.monde.chef, self.monde.rh):
            self.approuver(niveau, demande)
            self.api(niveau, f"/api/leave/approve/{demande.pk}/")
        self.api(self.monde.rh, "/api/leave/request-bulk-action/", leave_request_id=[demande.pk])
        self.assertEqual(self.etat(demande), ("rejected", []))
        self.assertEqual(self.debit(avant), 0)

    def test_un_refus_apres_une_premiere_validation_ne_se_retourne_pas(self):
        avant = self.solde_de_depart()
        demande = self.demande(self.monde.agent, "CA", jours=12)
        self.approuver(self.monde.chef, demande)
        self.refuser(self.monde.rh, demande)
        self.approuver(self.monde.rh, demande)
        self.approuver(self.monde.directeur, demande)
        self.assertEqual(self.etat(demande)[0], "rejected")
        self.assertEqual(self.debit(avant), 0)

    def test_un_administrateur_approuve_par_l_ecran_tous_niveaux_d_un_coup(self):
        avant = self.solde_de_depart()
        demande = self.demande(self.monde.agent, "CA", jours=12)
        administrateur = self.monde.directeur.employee_user_id
        administrateur.is_superuser = True
        administrateur.save()
        self.approuver(self.monde.directeur, demande)
        self.assertEqual(self.etat(demande)[0], "approved")
        self.assertEqual(self.debit(avant), 11)

    def test_une_demande_approuvee_puis_refusee_ne_repasse_pas_par_le_lot_de_l_api(self):
        demande = self.demande(self.monde.agent, "CA", jours=3)
        self.approuver(self.monde.chef, demande)
        self.approuver(self.monde.rh, demande)
        self.assertEqual(self.etat(demande)[0], "approved")
        self.refuser(self.monde.rh, demande)
        self.assertEqual(self.etat(demande), ("rejected", []))
        self.api(self.monde.chef, "/api/leave/request-bulk-action/", leave_request_id=[demande.pk])
        self.api(self.monde.rh, "/api/leave/request-bulk-action/", leave_request_id=[demande.pk])
        self.assertEqual(self.etat(demande), ("rejected", []))

    # --- Refus par l'API : défaut du cœur corrigé à l'exécution ------------------

    def test_un_refus_par_l_api_recredite_le_demandeur_pas_celui_qui_refuse(self):
        avant = self.solde_de_depart()
        solde_rh = attribuer(self.monde.rh, "CA")
        avant_rh = solde_rh.available_days + solde_rh.carryforward_days
        demande = self.demande(self.monde.agent, "CA", jours=3)
        self.approuver(self.monde.chef, demande)
        self.approuver(self.monde.rh, demande)
        self.assertEqual(self.debit(avant), 3)
        self.assertEqual(self.api(self.monde.rh, f"/api/leave/reject/{demande.pk}/"), 200)
        self.assertEqual(self.etat(demande), ("rejected", []))
        self.assertEqual(self.debit(avant), 0)
        solde_rh.refresh_from_db()
        self.assertEqual(solde_rh.available_days + solde_rh.carryforward_days, avant_rh)

    def test_un_refus_par_l_api_passe_quand_celui_qui_refuse_n_a_pas_ce_type(self):
        from leave.models import AvailableLeave

        demande = self.demande(self.monde.agent, "CA", jours=3)
        AvailableLeave.objects.filter(employee_id=self.monde.chef, leave_type_id=type_conge("CA")).delete()
        self.assertEqual(self.api(self.monde.chef, f"/api/leave/reject/{demande.pk}/"), 200)
        self.assertEqual(self.etat(demande)[0], "rejected")

    def test_le_lot_de_l_api_ne_redebite_pas_un_conge_dont_l_annulation_est_demandee(self):
        from leave.methods import decide_leave_cancellation, request_leave_cancellation

        avant = self.solde_de_depart()
        demande = self.demande(self.monde.agent, "CA", jours=3)
        self.approuver(self.monde.chef, demande)
        self.approuver(self.monde.rh, demande)
        request_leave_cancellation(demande.pk, "Empêchement", self.monde.agent)
        self.assertEqual(self.etat(demande)[0], "cancel_requested")
        self.api(self.monde.rh, "/api/leave/request-bulk-action/", leave_request_id=[demande.pk])
        self.assertEqual(self.etat(demande)[0], "cancel_requested")
        self.assertEqual(self.debit(avant), 3)
        # L'annulation se décide toujours par son propre chemin, dans les deux sens.
        decide_leave_cancellation(demande.pk, False, self.monde.rh)
        self.assertEqual(self.etat(demande)[0], "approved")
        self.assertEqual(self.debit(avant), 3)

    def test_le_correctif_du_coeur_ne_s_applique_qu_une_fois(self):
        from horilla_api.api_views.leave.views import LeaveRequestRejectAPIView
        from jed_conges import correctif_coeur

        en_place = LeaveRequestRejectAPIView.leave_calculation
        correctif_coeur.appliquer()
        self.assertIs(LeaveRequestRejectAPIView.leave_calculation, en_place)
