"""
Alertes de contrat : contrôles 1 à 3 de la fiche, aux bornes. Aucune base.
"""

from datetime import date

from django.test import SimpleTestCase

from jed_socle.regles import (
    CDD_SANS_FIN,
    CUMUL_CDD,
    DUREE_CDD,
    ECHEANCE_CDD,
    FIN_ESSAI,
    RENOUVELLEMENTS,
    AucunBaremeApplicable,
    ContratLu,
    Limites,
    ajouter_mois,
    dernier_jour_permis,
    alertes_contrats,
    limites_applicables,
)

AUJOURD_HUI = date(2027, 1, 15)


def limites(**valeurs):
    champs = dict(
        en_vigueur_le=date(2026, 1, 1),
        cdd_duree_max_mois=24,
        cdd_cumul_max_mois=48,
        cdd_renouvellements_max=1,
        alerte_echeance_jours=30,
        alerte_essai_jours=15,
    )
    champs.update(valeurs)
    return Limites(**champs)


def cdd(ident=1, agent="T-001", debut=date(2026, 6, 1), fin=None, **autres):
    champs = dict(
        ident=ident,
        agent=agent,
        debut=debut,
        fin=fin,
        duree_limitee=True,
        actif=True,
        fin_essai=None,
        rang_renouvellement=0,
    )
    champs.update(autres)
    return ContratLu(**champs)


def types(alertes):
    return sorted((a.genre, a.contrat) for a in alertes)


class EcheanceTests(SimpleTestCase):
    def test_echeance_a_30_jours_alerte(self):
        c = cdd(fin=date(2027, 2, 14))  # 30 jours après le 15 janvier
        self.assertEqual(types(alertes_contrats([c], limites(), AUJOURD_HUI)), [(ECHEANCE_CDD, 1)])

    def test_echeance_a_31_jours_pas_d_alerte(self):
        c = cdd(fin=date(2027, 2, 15))
        self.assertEqual(alertes_contrats([c], limites(), AUJOURD_HUI), [])

    def test_echeance_le_jour_meme(self):
        c = cdd(fin=AUJOURD_HUI)
        self.assertEqual(types(alertes_contrats([c], limites(), AUJOURD_HUI)), [(ECHEANCE_CDD, 1)])

    def test_echeance_passee_ou_contrat_inactif(self):
        passe = cdd(fin=date(2027, 1, 14))
        inactif = cdd(ident=2, fin=date(2027, 1, 20), actif=False)
        self.assertEqual(alertes_contrats([passe, inactif], limites(), AUJOURD_HUI), [])

    def test_cdi_jamais_en_echeance(self):
        c = cdd(fin=date(2027, 1, 20), duree_limitee=False)
        self.assertEqual(alertes_contrats([c], limites(), AUJOURD_HUI), [])

    def test_le_delai_vient_des_limites(self):
        c = cdd(fin=date(2027, 2, 14))
        self.assertEqual(alertes_contrats([c], limites(alerte_echeance_jours=10), AUJOURD_HUI), [])

    def test_cdd_actif_sans_date_de_fin(self):
        self.assertEqual(types(alertes_contrats([cdd()], limites(), AUJOURD_HUI)), [(CDD_SANS_FIN, 1)])


class EssaiTests(SimpleTestCase):
    def test_fin_d_essai_dans_le_delai(self):
        c = cdd(fin=date(2027, 12, 31), fin_essai=date(2027, 1, 30), duree_limitee=False)
        self.assertEqual(types(alertes_contrats([c], limites(), AUJOURD_HUI)), [(FIN_ESSAI, 1)])

    def test_sans_delai_d_essai_fixe_aucune_alerte(self):
        c = cdd(fin=None, fin_essai=AUJOURD_HUI, duree_limitee=False)
        self.assertEqual(alertes_contrats([c], limites(alerte_essai_jours=None), AUJOURD_HUI), [])

    def test_fin_d_essai_hors_delai(self):
        c = cdd(fin=None, fin_essai=date(2027, 1, 31), duree_limitee=False)
        self.assertEqual(alertes_contrats([c], limites(), AUJOURD_HUI), [])


class LimitesDuCddTests(SimpleTestCase):
    def test_24_mois_exactement_accepte(self):
        c = cdd(debut=date(2025, 3, 1), fin=date(2027, 2, 28))
        self.assertNotIn(DUREE_CDD, [a.genre for a in alertes_contrats([c], limites(), AUJOURD_HUI)])

    def test_24_mois_et_un_jour_signale(self):
        c = cdd(debut=date(2025, 3, 1), fin=date(2027, 3, 1))
        self.assertIn(DUREE_CDD, [a.genre for a in alertes_contrats([c], limites(), AUJOURD_HUI)])

    def test_29_fevrier(self):
        # Début le 29 février 2024, 24 mois : dernier jour permis le 28 février 2026.
        bon = cdd(debut=date(2024, 2, 29), fin=date(2026, 2, 28))
        trop = cdd(ident=2, agent="T-002", debut=date(2024, 2, 29), fin=date(2026, 3, 1))
        genres = types(alertes_contrats([bon, trop], limites(), date(2025, 6, 1)))
        self.assertEqual(genres, [(DUREE_CDD, 2)])

    def test_contrat_clos_trop_long_n_est_plus_signale(self):
        c = cdd(debut=date(2022, 1, 1), fin=date(2025, 1, 1), actif=False, rang_renouvellement=3)
        self.assertEqual(alertes_contrats([c], limites(), AUJOURD_HUI), [])

    def test_un_renouvellement_accepte_deux_signales(self):
        un = cdd(debut=date(2026, 1, 1), fin=date(2027, 6, 30), rang_renouvellement=1)
        deux = cdd(ident=2, agent="T-002", debut=date(2026, 1, 1), fin=date(2027, 6, 30), rang_renouvellement=2)
        self.assertEqual(types(alertes_contrats([un, deux], limites(), AUJOURD_HUI)), [(RENOUVELLEMENTS, 2)])

    def test_cumul_de_48_mois_accepte(self):
        premier = cdd(ident=1, debut=date(2023, 3, 1), fin=date(2025, 2, 28), actif=False)
        second = cdd(ident=2, debut=date(2025, 3, 1), fin=date(2027, 2, 28), rang_renouvellement=1)
        genres = [a.genre for a in alertes_contrats([premier, second], limites(), AUJOURD_HUI)]
        self.assertNotIn(CUMUL_CDD, genres)

    def test_cumul_de_48_mois_et_un_jour_signale(self):
        premier = cdd(ident=1, debut=date(2023, 3, 1), fin=date(2025, 2, 28), actif=False)
        second = cdd(ident=2, debut=date(2025, 3, 1), fin=date(2027, 3, 1), rang_renouvellement=1)
        alertes = alertes_contrats([premier, second], limites(), AUJOURD_HUI)
        self.assertIn((CUMUL_CDD, 2), types(alertes))

    def test_le_cumul_ne_melange_pas_les_agents(self):
        a = cdd(ident=1, agent="T-001", debut=date(2023, 3, 1), fin=date(2025, 2, 28), actif=False)
        b = cdd(ident=2, agent="T-002", debut=date(2025, 3, 1), fin=date(2027, 3, 31))
        self.assertNotIn(CUMUL_CDD, [x.genre for x in alertes_contrats([a, b], limites(), AUJOURD_HUI)])

    def test_les_cdi_ne_comptent_pas_dans_le_cumul(self):
        cdi = cdd(ident=1, debut=date(2020, 1, 1), fin=date(2024, 12, 31), duree_limitee=False, actif=False)
        c = cdd(ident=2, debut=date(2025, 3, 1), fin=date(2027, 2, 28))
        self.assertNotIn(CUMUL_CDD, [x.genre for x in alertes_contrats([cdi, c], limites(), AUJOURD_HUI)])


class OutilsTests(SimpleTestCase):
    def test_ajouter_mois_en_fin_de_mois(self):
        self.assertEqual(ajouter_mois(date(2025, 1, 31), 1), date(2025, 2, 28))
        self.assertEqual(ajouter_mois(date(2024, 2, 29), 12), date(2025, 2, 28))
        self.assertEqual(ajouter_mois(date(2025, 3, 1), 24), date(2027, 3, 1))

    def test_dernier_jour_permis(self):
        self.assertEqual(dernier_jour_permis(date(2025, 3, 1), 24), date(2027, 2, 28))
        self.assertEqual(dernier_jour_permis(date(2023, 3, 1), 12), date(2024, 2, 29))
        self.assertEqual(dernier_jour_permis(date(2024, 2, 29), 24), date(2026, 2, 28))
        self.assertEqual(dernier_jour_permis(date(2025, 1, 15), 24), date(2027, 1, 14))
        self.assertEqual(dernier_jour_permis(date(2025, 2, 1), 1), date(2025, 2, 28))

    def test_limites_applicables(self):
        a, b = limites(en_vigueur_le=date(2025, 1, 1)), limites(en_vigueur_le=date(2027, 1, 1))
        self.assertIs(limites_applicables([a, b], date(2026, 6, 1)), a)
        with self.assertRaises(AucunBaremeApplicable):
            limites_applicables([b], date(2026, 6, 1))
