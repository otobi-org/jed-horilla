"""Import des jours fériés du document « Jours fériés au Sénégal, 2026 à 2028 ».

Les cas viennent du document lui-même (data/referentiels/jours-feries-senegal-2026-2028.md),
qui ne contient aucune donnée personnelle.
"""

from datetime import date
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from base.models import Company, Holidays
from jed_conges import feries
from jed_conges.models import ElementParametre
from jed_fiches_poste.models import tout
from leave.methods import holiday_dates_list

SOURCE = Path(settings.BASE_DIR) / "data" / "referentiels" / "jours-feries-senegal-2026-2028.md"
TEXTE = SOURCE.read_text(encoding="utf-8")


def importer(*options, source=SOURCE):
    sortie = StringIO()
    call_command("jed_jours_feries", "--source", str(source), *options, stdout=sortie)
    return sortie.getvalue()


def jours():
    return tout(Holidays)


def jours_chomes():
    return set(holiday_dates_list(jours()))


class LectureTests(TestCase):
    def test_trente_lignes_donnent_quarante_deux_jours_feries(self):
        # 6 fêtes à date fixe × 3 années, plus 24 fêtes mobiles ou décrétées.
        lus = feries.lire_document(TEXTE)
        self.assertEqual(len(lus), 42)
        self.assertEqual(sum(1 for lu in lus if lu.recurrent), 0)

    def test_une_fete_a_date_fixe_a_une_ligne_par_annee(self):
        lus = {lu.nom: lu for lu in feries.lire_document(TEXTE)}
        for annee in (2026, 2027, 2028):
            self.assertEqual(lus[f"Noël {annee}"].debut, date(annee, 12, 25))
            self.assertEqual(lus[f"Fête de l'Indépendance {annee}"].debut, date(annee, 4, 4))

    @override_settings(JED_FERIES_DATES_FIXES="recurrent")
    def test_le_reglage_recurrent_garde_une_seule_ligne_cochee(self):
        lus = {lu.nom: lu for lu in feries.lire_document(TEXTE)}
        self.assertEqual(len(lus), 30)
        self.assertTrue(lus["Noël"].recurrent)
        self.assertFalse(lus["Korité 2026"].recurrent)

    def test_les_noms_tiennent_dans_trente_caracteres(self):
        for lu in feries.lire_document(TEXTE):
            self.assertLessEqual(len(lu.nom), 30, lu.nom)

    def test_un_nom_trop_long_sans_nom_court_est_refuse(self):
        texte = TEXTE.replace("| Journée chômée (victoire à la CAN) | Journée chômée CAN 2026 |\n", "")
        with self.assertRaises(feries.DocumentIncoherent):
            feries.lire_document(texte)

    def test_une_date_illisible_est_refusee(self):
        with self.assertRaises(feries.DocumentIncoherent):
            feries.lire_document(TEXTE.replace("Korité 2026;2026-03-21", "Korité 2026;21/03/2026"))

    def test_une_fin_avant_le_debut_est_refusee(self):
        with self.assertRaises(feries.DocumentIncoherent):
            feries.lire_document(TEXTE.replace("2028-02-27;2028-02-28", "2028-02-27;2028-02-26"))

    def test_deux_lignes_aux_memes_dates_sont_refusees(self):
        # Horilla n'accepte qu'un jour férié par plage de dates.
        texte = TEXTE.replace("Ascension 2026;2026-05-14;2026-05-14", "Ascension 2026;2026-05-25;2026-05-25")
        with self.assertRaises(feries.DocumentIncoherent):
            feries.lire_document(texte)

    def test_un_document_sans_bloc_est_refuse(self):
        with self.assertRaises(feries.DocumentIncoherent):
            feries.lire_document("# Jours fériés\n\n## 5. Saisie dans Horilla\n\nRien.\n")

    def test_la_mention_estime_ne_fait_pas_partie_de_l_identite(self):
        lus = {lu.nom: lu for lu in feries.lire_document(TEXTE)}
        self.assertEqual(lus["Korité 2027 (estimé)"].code, "F-KORITE-2027")
        self.assertTrue(lus["Korité 2027 (estimé)"].estime)
        self.assertEqual(lus["Korité 2026"].code, "F-KORITE-2026")
        self.assertFalse(lus["Korité 2026"].estime)


class ImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.societe = Company.objects.create(company="Société Test", hq=True)

    def test_l_import_cree_les_jours_feries_de_la_societe(self):
        rapport = importer()
        self.assertEqual(jours().count(), 42)
        self.assertEqual(jours().exclude(company_id=self.societe).count(), 0)
        self.assertEqual(jours().filter(recurring=True).count(), 0)
        self.assertIn("Jours fériés créés : 42", rapport)
        tabaski = jours().get(name="Tabaski 2026")
        self.assertEqual((tabaski.start_date, tabaski.end_date), (date(2026, 5, 28), date(2026, 5, 28)))

    def test_un_second_passage_ne_cree_aucun_doublon(self):
        importer()
        avant = sorted(jours().values_list("pk", "name", "start_date", "end_date"))
        rapport = importer()
        self.assertEqual(sorted(jours().values_list("pk", "name", "start_date", "end_date")), avant)
        self.assertIn("Jours fériés créés : 0", rapport)
        self.assertIn("Jours fériés mis à jour : 0", rapport)
        self.assertIn("Jours fériés inchangés : 42", rapport)

    def test_l_essai_a_blanc_n_ecrit_rien(self):
        rapport = importer("--dry-run")
        self.assertEqual(jours().count(), 0)
        self.assertEqual(ElementParametre.objects.count(), 0)
        self.assertIn("Essai à blanc", rapport)
        self.assertIn("Jours fériés créés : 42", rapport)

    def test_une_korite_2028_un_dimanche_rend_le_lundi_ferie(self):
        importer()
        self.assertEqual(date(2028, 2, 27).weekday(), 6)  # dimanche
        self.assertEqual(date(2028, 2, 28).weekday(), 0)  # lundi
        chomes = jours_chomes()
        self.assertIn(date(2028, 2, 27), chomes)
        self.assertIn(date(2028, 2, 28), chomes)
        self.assertNotIn(date(2028, 2, 29), chomes)

    def test_un_lendemain_de_magal_un_dimanche_n_est_pas_ferie(self):
        importer()
        chomes = jours_chomes()
        self.assertIn(date(2026, 8, 2), chomes)
        self.assertNotIn(date(2026, 8, 3), chomes)

    def test_une_fete_fixe_de_chaque_annee_est_chomee(self):
        # Le décompte des congés de Horilla ne lit que les dates enregistrées.
        importer()
        chomes = jours_chomes()
        for annee in (2026, 2027, 2028):
            self.assertIn(date(annee, 1, 1), chomes)
            self.assertIn(date(annee, 12, 25), chomes)

    def test_une_date_confirmee_met_a_jour_la_meme_ligne(self):
        importer()
        korite = jours().get(name="Korité 2027 (estimé)")
        confirme = self._source(
            TEXTE.replace("Korité 2027 (estimé);2027-03-10;2027-03-10", "Korité 2027;2027-03-09;2027-03-09")
        )
        rapport = importer(source=confirme)
        korite.refresh_from_db()
        self.assertEqual(korite.name, "Korité 2027")
        self.assertEqual((korite.start_date, korite.end_date), (date(2027, 3, 9), date(2027, 3, 9)))
        self.assertEqual(jours().count(), 42)
        self.assertIn("Jours fériés mis à jour : 1", rapport)

    def test_une_korite_2028_ramenee_au_samedi_libere_le_lundi(self):
        importer()
        confirme = self._source(
            TEXTE.replace("Korité 2028 (estimé);2028-02-27;2028-02-28", "Korité 2028;2028-02-26;2028-02-26")
        )
        importer(source=confirme)
        chomes = jours_chomes()
        self.assertIn(date(2028, 2, 26), chomes)
        self.assertNotIn(date(2028, 2, 27), chomes)
        self.assertNotIn(date(2028, 2, 28), chomes)

    def test_une_date_corrigee_dans_horilla_n_est_pas_ecrasee(self):
        importer()
        korite = jours().get(name="Korité 2027 (estimé)")
        korite.name = "Korité 2027"
        korite.start_date = korite.end_date = date(2027, 3, 9)
        korite.save()
        rapport = importer()
        korite.refresh_from_db()
        self.assertEqual(korite.start_date, date(2027, 3, 9))
        self.assertEqual(korite.name, "Korité 2027")
        self.assertEqual(jours().count(), 42)
        self.assertIn("F-KORITE-2027", rapport)
        self.assertIn("Jours fériés protégés (modifiés dans Horilla) : 1", rapport)

    def test_forcer_ecrase_une_ligne_modifiee_dans_horilla(self):
        importer()
        korite = jours().get(name="Korité 2027 (estimé)")
        korite.start_date = korite.end_date = date(2027, 3, 9)
        korite.save()
        importer("--forcer", "F-KORITE-2027")
        korite.refresh_from_db()
        self.assertEqual(korite.start_date, date(2027, 3, 10))

    def test_forcer_un_code_inconnu_est_refuse(self):
        with self.assertRaises(CommandError):
            importer("--forcer", "F-INCONNU")

    def test_un_jour_supprime_dans_horilla_n_est_pas_recree(self):
        importer()
        jours().filter(name="Maouloud 2026").delete()
        rapport = importer()
        self.assertFalse(jours().filter(name="Maouloud 2026").exists())
        self.assertIn("F-MAOULOUD-2026", rapport)
        importer("--forcer", "F-MAOULOUD-2026")
        self.assertTrue(jours().filter(name="Maouloud 2026").exists())

    def test_un_jour_saisi_a_la_main_sous_le_meme_nom_n_est_pas_double(self):
        Holidays.objects.create(
            name="Tabaski 2026", start_date=date(2026, 5, 27), end_date=date(2026, 5, 27), company_id=self.societe
        )
        rapport = importer()
        self.assertEqual(jours().filter(name="Tabaski 2026").count(), 1)
        self.assertEqual(jours().get(name="Tabaski 2026").start_date, date(2026, 5, 27))
        self.assertEqual(jours().count(), 42)
        self.assertIn("saisi à la main", rapport)

    def test_un_jour_saisi_a_la_main_identique_est_repris_sans_doublon(self):
        Holidays.objects.create(
            name="Tabaski 2026", start_date=date(2026, 5, 28), end_date=date(2026, 5, 28), company_id=self.societe
        )
        importer()
        self.assertEqual(jours().count(), 42)
        self.assertTrue(ElementParametre.objects.filter(code="F-TABASKI-2026").exists())

    def test_un_jour_saisi_aux_memes_dates_sous_un_autre_nom_est_signale(self):
        # Horilla refuse deux jours fériés sur la même plage de dates.
        Holidays.objects.create(
            name="Aïd el-Kébir", start_date=date(2026, 5, 28), end_date=date(2026, 5, 28), company_id=self.societe
        )
        rapport = importer()
        self.assertEqual(jours().count(), 42)
        self.assertFalse(jours().filter(name="Tabaski 2026").exists())
        self.assertIn("Aïd el-Kébir", rapport)

    def test_une_ligne_retiree_du_document_est_signalee_puis_retiree_sur_demande(self):
        importer()
        reduit = self._source(TEXTE.replace("Maouloud 2028 (estimé);2028-08-03;2028-08-03;non\n", ""))
        rapport = importer(source=reduit)
        self.assertEqual(jours().count(), 42)
        self.assertIn("F-MAOULOUD-2028", rapport)
        importer("--retirer", source=reduit)
        self.assertEqual(jours().count(), 41)
        self.assertFalse(ElementParametre.objects.filter(code="F-MAOULOUD-2028").exists())

    def test_retirer_ne_supprime_pas_une_ligne_modifiee_dans_horilla(self):
        importer()
        maouloud = jours().get(name="Maouloud 2028 (estimé)")
        maouloud.start_date = maouloud.end_date = date(2028, 8, 4)
        maouloud.save()
        reduit = self._source(TEXTE.replace("Maouloud 2028 (estimé);2028-08-03;2028-08-03;non\n", ""))
        importer("--retirer", source=reduit)
        self.assertTrue(jours().filter(pk=maouloud.pk).exists())

    def test_plusieurs_societes_demandent_de_preciser(self):
        Company.objects.create(company="Autre société")
        with self.assertRaises(CommandError):
            importer()

    def test_le_rapport_ne_contient_que_des_comptes_et_des_codes(self):
        rapport = importer()
        self.assertIn("Document lu : 30 lignes, 42 jours fériés", rapport)
        self.assertIn("JED_FERIES_DATES_FIXES = par_annee", rapport)

    def _source(self, texte):
        import tempfile

        dossier = Path(tempfile.mkdtemp(prefix="jed-tests-feries-"))
        self.addCleanup(lambda: __import__("shutil").rmtree(dossier, ignore_errors=True))
        chemin = dossier / "jours-feries.md"
        chemin.write_text(texte, encoding="utf-8")
        return chemin
