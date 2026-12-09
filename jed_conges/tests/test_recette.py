"""Les cas de recette de la section 10 de data/referentiels/regles-conges-horilla.md."""

from datetime import date, timedelta

from dateutil.relativedelta import relativedelta
from django.core.exceptions import ValidationError
from django.test import TestCase

from base.models import Holidays
from jed_conges.tests.outils import Monde, attribuer, circuit, commande, demander, en_tant_que, type_conge
from jed_conges.tests.test_circuit import lundi
from leave.methods import run_missed_resets
from leave.models import AvailableLeave


def laisser_passer_les_mois(code, annee, du_mois, au_mois=12):
    """Rejoue la tâche d'acquisition de Horilla le dernier jour de chaque mois."""
    for mois in range(du_mois, au_mois + 1):
        dernier_jour = date(annee, mois, 1) + relativedelta(day=31)
        run_missed_resets(type_conge(code), "Acquisition mensuelle", "Expiration", today_date=dernier_jour)


def codes_de_refus(erreur):
    return {refus.code for refus_du_champ in erreur.error_dict.values() for refus in refus_du_champ}


def premier_lundi_de_fevrier():
    """Un lundi de l'année en cours, loin de la remise à zéro du 1er janvier."""
    jour = date(date.today().year, 2, 1)
    return jour + timedelta(days=(7 - jour.weekday()) % 7)


def saisie():
    """Saisie par un administrateur : Horilla lui laisse saisir des dates passées."""
    return en_tant_que(superutilisateur=True)


def approuver_sans_circuit(demande):
    """Ce que fait l'approbation finale de Horilla : statut et solde."""
    solde = AvailableLeave.objects.get(employee_id=demande.employee_id, leave_type_id=demande.leave_type_id)
    solde.available_days -= demande.requested_days
    solde.save()
    type(demande).objects.filter(pk=demande.pk).update(status="approved")


class CasDeRecetteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.monde = Monde()
        commande("jed_conges_parametrage")

    def test_cas_1_entre_le_1er_mars_vingt_jours_au_31_decembre(self):
        nouveau = self.monde.employe("Nouveau", entree=date(2027, 3, 1))
        commande("jed_conges_attribution", "--date", "2027-03-01")
        solde = AvailableLeave.objects.get(employee_id=nouveau, leave_type_id=type_conge("CA"))
        self.assertEqual(solde.total_leave_days, 0)  # crédité en fin de mois, après le mois de service
        laisser_passer_les_mois("CA", 2027, du_mois=3)
        solde.refresh_from_db()
        self.assertEqual(solde.total_leave_days, 20)  # 10 mois × 2
        self.assertGreater(solde.reset_date, date(2027, 12, 31))

    def test_cas_2_du_lundi_au_samedi_six_jours_ouvrables(self):
        attribuer(self.monde.agent, "CA", jours=24)
        debut = lundi()
        demande = demander(self.monde.agent, "CA", debut, debut + timedelta(days=5))
        self.assertEqual(demande.end_date.weekday(), 5)  # samedi
        self.assertEqual(demande.requested_days, 6)

    def test_cas_2_bis_le_dimanche_n_est_pas_decompte(self):
        attribuer(self.monde.agent, "CA", jours=24)
        debut = lundi()
        demande = demander(self.monde.agent, "CA", debut, debut + timedelta(days=7))  # lundi au lundi
        self.assertEqual(demande.requested_days, 7)

    def test_cas_3_un_jour_ferie_n_est_pas_decompte(self):
        attribuer(self.monde.agent, "CA", jours=24)
        debut = lundi()
        mercredi = debut + timedelta(days=2)
        Holidays.objects.create(
            name="Fête fictive", start_date=mercredi, end_date=mercredi, company_id=self.monde.societe
        )
        demande = demander(self.monde.agent, "CA", debut, debut + timedelta(days=5))
        self.assertEqual(demande.requested_days, 5)

    def test_cas_3_bis_la_korite_2028_et_son_lundi_ne_sont_pas_decomptes(self):
        from jed_conges.tests.outils import FERIES

        commande("jed_jours_feries", "--source", str(FERIES))
        attribuer(self.monde.agent, "CA", jours=24)
        # Du vendredi 25 février au mardi 29 février 2028 : vendredi, samedi et mardi.
        demande = demander(self.monde.agent, "CA", date(2028, 2, 25), date(2028, 2, 29), par=saisie())
        self.assertEqual(demande.requested_days, 3)

    def test_cas_4_seize_ans_d_anciennete_vingt_six_jours_par_an(self):
        ancien = self.monde.employe("Ancien", entree=date(2011, 1, 1))
        commande("jed_conges_attribution", "--date", "2027-01-01")
        commande("jed_conges_majorations", "--au", "2027-01-01")
        laisser_passer_les_mois("CA", 2027, du_mois=1)
        solde = AvailableLeave.objects.get(employee_id=ancien, leave_type_id=type_conge("CA"))
        self.assertEqual(solde.total_leave_days, 26)  # 24 + 2

    def test_cas_5_mariage_a_quatre_mois_d_anciennete_permission_refusee(self):
        debut = lundi()
        recent = self.monde.employe("Recent", entree=debut - relativedelta(months=4))
        commande("jed_conges_attribution")
        self.assertFalse(
            AvailableLeave.objects.filter(employee_id=recent, leave_type_id=type_conge("PF")).exists()
        )
        # Même attribuée à la main, la permission est refusée à la demande.
        attribuer(recent, "PF")
        with self.assertRaises(ValidationError) as refus:
            demander(recent, "PF", debut, debut + timedelta(days=2))
        self.assertIn("jed_anciennete", codes_de_refus(refus.exception))

    def test_cas_5_bis_a_six_mois_la_permission_est_acceptee(self):
        debut = lundi()
        confirme = self.monde.employe("Confirme", entree=debut - relativedelta(months=6))
        attribuer(confirme, "PF")
        demande = demander(confirme, "PF", debut, debut + timedelta(days=2))
        self.assertEqual(demande.requested_days, 3)

    def test_cas_6_une_quatrieme_permission_qui_porte_le_total_a_seize_jours_est_refusee(self):
        attribuer(self.monde.agent, "PF")
        debut = premier_lundi_de_fevrier()
        for semaine in range(3):  # trois permissions de 4 jours, approuvées : 12 jours
            depart = debut + timedelta(weeks=semaine)
            approuver_sans_circuit(demander(self.monde.agent, "PF", depart, depart + timedelta(days=3), par=saisie()))
        depart = debut + timedelta(weeks=3)
        with self.assertRaises(ValidationError):
            demander(self.monde.agent, "PF", depart, depart + timedelta(days=3), par=saisie())  # 12 + 4 = 16
        demande = demander(self.monde.agent, "PF", depart, depart + timedelta(days=2), par=saisie())  # 12 + 3 = 15
        self.assertEqual(demande.requested_days, 3)

    def test_cas_7_maternite_quatre_vingt_dix_huit_jours_consecutifs(self):
        from jed_conges.tests.outils import FERIES

        commande("jed_jours_feries", "--source", str(FERIES))
        mere = self.monde.employe("Mere", entree=date(2020, 1, 1), sexe="female")
        attribuer(mere, "MAT")
        accouchement = date(2027, 5, 3)
        debut, fin = accouchement - timedelta(weeks=6), accouchement + timedelta(weeks=8) - timedelta(days=1)
        with self.assertRaises(ValidationError):  # une 99e journée dépasse le droit
            demander(mere, "MAT", debut - timedelta(days=1), fin)
        demande = demander(mere, "MAT", debut, fin)
        # Dimanches et jours fériés compris (Ascension, Pentecôte, Tamkharit…).
        self.assertEqual(demande.requested_days, 98)
        # Horilla n'a pas la date d'accouchement : les 56 jours après la naissance
        # tiennent aux dates saisies, que les RH contrôlent.
        self.assertEqual((fin - accouchement).days + 1, 56)

    def test_cas_8_douze_jours_ouvrables_passent_par_le_directeur(self):
        attribuer(self.monde.agent, "CA", jours=24)
        debut = lundi()
        demande = demander(self.monde.agent, "CA", debut, debut + timedelta(days=12))
        self.assertEqual(demande.requested_days, 12)
        self.assertEqual(circuit(demande), [self.monde.chef, self.monde.rh, self.monde.directeur])

    def test_cas_9_un_prestataire_a_la_vacation_n_a_aucun_type_de_conge(self):
        prestataire = self.monde.employe("Prestataire", emploi="Vacataire", entree=date(2020, 1, 1))
        commande("jed_conges_attribution")
        self.assertFalse(AvailableLeave.objects.filter(employee_id=prestataire).exists())

    # Cas 10 (reliquat antérieur à 2027) et cas 11 (compteur à zéro au 1er janvier 2027) :
    # jed_conges/tests/test_demarrage.py.
