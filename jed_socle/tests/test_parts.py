"""
Parts fiscales et parts TRIMF : les neuf cas de la fiche
(docs/lots/L2/fiche-jed-socle.md). Agents fictifs, aucune base de données.
"""

from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase

from jed_socle.regles import (
    CELIBATAIRE,
    CONJOINT_HORS_MARIAGE,
    ENFANTS_NEGATIFS,
    SANS_JUSTIFICATIF,
    DIVORCE,
    MARIE,
    VEUF,
    AucunBaremeApplicable,
    Bareme,
    Situation,
    anomalies_situation,
    bareme_applicable,
    parts_fiscales,
    parts_trimf,
)

D = Decimal


def bareme(en_vigueur_le=date(2026, 1, 1), **valeurs):
    """Barème du cahier de paie ; les valeurs viennent du test, pas du code."""
    champs = dict(
        en_vigueur_le=en_vigueur_le,
        base_seul=D("1"),
        base_marie_ou_veuf_avec_enfant=D("1.5"),
        conjoint_sans_revenu=D("0.5"),
        par_enfant=D("0.5"),
        maximum=D("5"),
        non_resident=D("1"),
        trimf_marie_conjoint_sans_revenu=D("2"),
        trimf_autres=D("1"),
    )
    champs.update(valeurs)
    return Bareme(**champs)


CAS = [
    # (cas, situation, conjoint sans revenu, enfants, résident, parts fiscales, parts TRIMF)
    (1, CELIBATAIRE, False, 0, True, "1", "1"),
    (2, MARIE, False, 2, True, "2.5", "1"),
    (3, MARIE, True, 3, True, "3.5", "2"),
    (4, MARIE, True, 8, True, "5", "2"),
    (5, VEUF, False, 1, True, "2", "1"),
    (6, DIVORCE, False, 2, True, "2", "1"),
    (7, MARIE, False, 2, False, "1", "1"),
    (8, VEUF, False, 0, True, "1", "1"),
    (9, CELIBATAIRE, True, 0, True, "1", "1"),
]


class CasDeLaFicheTests(SimpleTestCase):
    def test_neuf_cas(self):
        b = bareme()
        for cas, situation, sans_revenu, enfants, resident, fiscales, trimf in CAS:
            s = Situation(situation, sans_revenu, enfants, resident)
            with self.subTest(cas=cas):
                self.assertEqual(parts_fiscales(s, b), D(fiscales))
                self.assertEqual(parts_trimf(s, b), D(trimf))

    def test_cas_9_signale_le_conjoint_sans_revenu_hors_mariage(self):
        s = Situation(CELIBATAIRE, conjoint_sans_revenu=True, enfants_a_charge=0)
        self.assertIn(CONJOINT_HORS_MARIAGE, anomalies_situation(s, bareme()))

    def test_parts_au_dessus_de_un_sans_justificatif(self):
        s = Situation(MARIE, False, 2, justificatifs_recus=False)
        self.assertIn(SANS_JUSTIFICATIF, anomalies_situation(s, bareme()))
        s = Situation(MARIE, False, 2, justificatifs_recus=True)
        self.assertEqual(anomalies_situation(s, bareme()), [])

    def test_une_part_sans_justificatif_n_est_pas_signalee(self):
        self.assertEqual(anomalies_situation(Situation(CELIBATAIRE), bareme()), [])

    def test_enfants_negatifs(self):
        s = Situation(CELIBATAIRE, enfants_a_charge=-1)
        self.assertIn(ENFANTS_NEGATIFS, anomalies_situation(s, bareme()))
        with self.assertRaises(ValueError):
            parts_fiscales(s, bareme())

    def test_situation_inconnue(self):
        with self.assertRaises(ValueError):
            parts_fiscales(Situation("pacse"), bareme())


class BaremeTests(SimpleTestCase):
    def test_les_valeurs_viennent_du_bareme(self):
        b = bareme(par_enfant=D("1"), maximum=D("10"))
        self.assertEqual(parts_fiscales(Situation(MARIE, False, 3), b), D("4.5"))

    def test_bareme_applicable_selon_la_date(self):
        ancien = bareme(date(2025, 1, 1), maximum=D("5"))
        nouveau = bareme(date(2027, 1, 1), maximum=D("4"))
        baremes = [nouveau, ancien]
        self.assertIs(bareme_applicable(baremes, date(2026, 12, 31)), ancien)
        self.assertIs(bareme_applicable(baremes, date(2027, 1, 1)), nouveau)
        s = Situation(MARIE, True, 8)
        self.assertEqual(parts_fiscales(s, bareme_applicable(baremes, date(2026, 6, 1))), D("5"))
        self.assertEqual(parts_fiscales(s, bareme_applicable(baremes, date(2027, 6, 1))), D("4"))

    def test_aucun_bareme_applicable(self):
        with self.assertRaises(AucunBaremeApplicable):
            bareme_applicable([bareme(date(2027, 1, 1))], date(2026, 12, 31))
        with self.assertRaises(AucunBaremeApplicable):
            bareme_applicable([], date(2026, 12, 31))
