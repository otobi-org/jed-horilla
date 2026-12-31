"""Commande jed_socle_parametrage : chargement des listes et des tables datées."""

import shutil
import tempfile
from datetime import date
from decimal import Decimal
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from jed_socle.models import (
    BaremeParts,
    Categorie,
    Convention,
    Echelon,
    LimitesContrat,
    TypeContrat,
    TypePiece,
)

SOURCE = Path(settings.BASE_DIR) / "data" / "parametres"


class ParametrageTests(TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.dossier = Path(dossier.name)
        for nom in ("parts-fiscales.csv", "limites-contrats.csv", "socle-types-contrat.csv",
                    "socle-types-piece.csv", "socle-classification.csv"):
            shutil.copy(SOURCE / nom, self.dossier / nom)

    def lancer(self, *options):
        sortie = StringIO()
        call_command("jed_socle_parametrage", "--dossier", str(self.dossier), *options, stdout=sortie)
        return sortie.getvalue()

    def ecrire(self, nom, texte):
        (self.dossier / nom).write_text(texte, encoding="utf-8")

    def test_charge_les_fichiers_du_depot(self):
        self.lancer()
        self.assertEqual(BaremeParts.objects.count(), 1)
        b = BaremeParts.objects.get()
        self.assertEqual((b.en_vigueur_le, b.maximum, b.confirme), (date(2026, 12, 2), Decimal("5"), False))
        lim = LimitesContrat.objects.get()
        self.assertEqual((lim.cdd_duree_max_mois, lim.alerte_echeance_jours, lim.alerte_essai_jours), (24, 30, None))
        self.assertEqual(TypeContrat.objects.count(), 6)
        self.assertTrue(TypeContrat.objects.get(code="CDD").duree_limitee)
        self.assertFalse(TypeContrat.objects.get(code="PRESTATION").avec_bulletin)
        self.assertEqual(TypePiece.objects.count(), 3)
        self.assertEqual(Categorie.objects.count(), 0)

    def test_relance_sans_changement(self):
        self.lancer()
        sortie = self.lancer()
        self.assertIn("0 créée(s)", sortie)
        self.assertNotIn("écart", sortie.lower().replace("0 écart", ""))

    def test_une_valeur_modifiee_dans_l_interface_n_est_pas_ecrasee(self):
        self.lancer()
        BaremeParts.objects.update(maximum=Decimal("4"))
        sortie = self.lancer()
        self.assertEqual(BaremeParts.objects.get().maximum, Decimal("4"))
        self.assertIn("2026-12-02 maximum", sortie)

    def test_essai_a_blanc_n_ecrit_rien(self):
        sortie = self.lancer("--simuler")
        self.assertIn("Essai à blanc", sortie)
        self.assertEqual(BaremeParts.objects.count(), 0)
        self.assertEqual(TypeContrat.objects.count(), 0)

    def test_valeur_invalide_rien_n_est_ecrit(self):
        texte = (SOURCE / "socle-types-contrat.csv").read_text(encoding="utf-8")
        self.ecrire("socle-types-contrat.csv", texte.replace("CDD;Contrat à durée déterminée;oui", "CDD;Contrat à durée déterminée;peut-être"))
        with self.assertRaises(CommandError) as erreur:
            self.lancer()
        self.assertIn("socle-types-contrat.csv", str(erreur.exception))
        self.assertEqual(BaremeParts.objects.count(), 0)

    def test_colonne_manquante_refusee(self):
        self.ecrire("socle-types-piece.csv", "code\nCNI\n")
        with self.assertRaises(CommandError) as erreur:
            self.lancer()
        self.assertIn("libelle", str(erreur.exception))

    def test_date_invalide_refusee(self):
        texte = (SOURCE / "parts-fiscales.csv").read_text(encoding="utf-8")
        self.ecrire("parts-fiscales.csv", texte.replace("2026-12-02;", "02/12/2026;"))
        with self.assertRaises(CommandError):
            self.lancer()

    def test_classification(self):
        self.ecrire("socle-classification.csv",
                    "convention;convention_libelle;categorie;categorie_libelle;cadre;ordre_categorie;echelon;echelon_libelle;ordre_echelon\n"
                    "CT;Convention test;1;Première;non;1;A;Échelon A;1\n"
                    "CT;Convention test;1;Première;non;1;B;Échelon B;2\n"
                    "CT;Convention test;9;Neuvième;oui;9;A;Échelon A;1\n")
        self.lancer()
        self.assertEqual(Convention.objects.count(), 1)
        self.assertEqual(Categorie.objects.count(), 2)
        self.assertTrue(Categorie.objects.get(code="9").cadre)
        self.assertEqual(Echelon.objects.filter(categorie__code="1").count(), 2)

    def test_classification_incoherente_refusee(self):
        self.ecrire("socle-classification.csv",
                    "convention;convention_libelle;categorie;categorie_libelle;cadre;ordre_categorie;echelon;echelon_libelle;ordre_echelon\n"
                    "CT;Convention test;1;Première;non;1;A;Échelon A;1\n"
                    "CT;Convention test;1;Première;oui;1;B;Échelon B;2\n")
        with self.assertRaises(CommandError) as erreur:
            self.lancer()
        self.assertIn("cadre", str(erreur.exception))

    def test_colonne_en_trop_refusee(self):
        self.ecrire("socle-types-piece.csv", "code;libelle\nCNI;Carte;en trop\n")
        with self.assertRaises(CommandError) as erreur:
            self.lancer()
        self.assertIn("plus de colonnes", str(erreur.exception))
