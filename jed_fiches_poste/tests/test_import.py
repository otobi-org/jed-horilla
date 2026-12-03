import tempfile
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

from base.models import JobPosition
from jed_fiches_poste import contenu
from jed_fiches_poste.models import FichePoste
from jed_fiches_poste.tests.outils import creer_employe, creer_organisation

DOCUMENT_REEL = Path(settings.BASE_DIR) / "data" / "referentiels" / "fiches-de-poste-horilla.md"

DOCUMENT = """# Fiches fictives

## 8. Manifeste des fiches

| Réf. | Intitulé | Postes à rattacher (département : poste) | Supérieur selon la fiche | Catégorie | Horaires selon la fiche |
| --- | --- | --- | --- | --- | --- |
| FP-01 | Gardien | Atelier, Bureau : Gardien | Directeur de centre | 3e | — |
| FP-02 | Comptable | Bureau : Comptable ; Atelier : Magasinier | Chef comptable | — | 8 h par jour ouvré |
| FP-03 | Chargé de projet | Aucun (poste absent du catalogue) | Directeur exécutif | — | — |

Texte libre après le tableau.

## 9. Texte des fiches

### FP-01 | Gardien

**Intitulé du poste :** Gardien

**Catégorie salariale :** 3e

**Mission**

- Assurer la sécurité du centre.

**Principales tâches**

- Tenir un registre.
- Effectuer des rondes :
  - de jour ;
  - de nuit.

**Compétences nécessaires**

- Ponctuel.

**Horaires de travail convenus :** non renseignés.

#### Version du second centre

**Mission**

- Garder le second centre.

### FP-02 | Comptable

**Nature du contrat :** CDD

**Mission principale**

Tenir la comptabilité.

**Responsabilités et principales tâches**

- Saisir les pièces.

**Profil et compétences requises**

- Formation en comptabilité.

**Moyens mis à disposition**

- Un ordinateur.

### FP-03 | Chargé de projet

**Relations fonctionnelles**

- Responsable du suivi.

**Mission principale**

Coordonner le projet.

## 10. Versions écartées

| Poste | Version écartée | Raison |
| --- | --- | --- |
| Gardien | Ancienne | Plus ancienne |
"""


class LectureTests(SimpleTestCase):
    def test_manifeste_et_textes(self):
        fiches = contenu.lire_document(DOCUMENT)
        self.assertEqual([f.reference for f in fiches], ["FP-01", "FP-02", "FP-03"])
        gardien, comptable, charge = fiches
        self.assertEqual(gardien.intitule, "Gardien")
        self.assertEqual(gardien.postes, [("Atelier", "Gardien"), ("Bureau", "Gardien")])
        self.assertEqual(comptable.postes, [("Bureau", "Comptable"), ("Atelier", "Magasinier")])
        self.assertEqual(charge.postes, [])
        self.assertEqual((gardien.categorie, gardien.horaires), ("3e", ""))
        self.assertEqual(comptable.horaires, "8 h par jour ouvré")
        self.assertEqual(charge.superieur, "Directeur exécutif")
        self.assertNotIn("Versions écartées", charge.texte)
        self.assertNotIn("FP-02", gardien.texte)

    def test_decoupage_en_rubriques(self):
        gardien, comptable, charge = contenu.lire_document(DOCUMENT)
        self.assertIn("Assurer la sécurité du centre.", gardien.rubriques["mission"])
        self.assertIn("Tenir un registre.", gardien.rubriques["taches"])
        self.assertIn("Ponctuel.", gardien.rubriques["competences"])
        self.assertNotIn("non renseignés", gardien.rubriques["competences"])
        self.assertEqual(gardien.rubriques["profil"], "")
        self.assertIn("Tenir la comptabilité.", comptable.rubriques["mission"])
        self.assertIn("Saisir les pièces.", comptable.rubriques["taches"])
        self.assertIn("Formation en comptabilité.", comptable.rubriques["profil"])
        self.assertIn("Un ordinateur.", comptable.rubriques["conditions"])
        self.assertIn("CDD", comptable.rubriques["conditions"])
        self.assertEqual(comptable.rubriques["competences"], "")
        # Une rubrique non reconnue ne va dans aucun champ.
        self.assertFalse(any("Responsable du suivi" in v for v in charge.rubriques.values()))

    def test_le_texte_sous_un_intertitre_rejoint_les_memes_rubriques(self):
        gardien = contenu.lire_document(DOCUMENT)[0]
        self.assertIn("Version du second centre", gardien.rubriques["mission"])
        self.assertIn("Garder le second centre.", gardien.rubriques["mission"])

    def test_un_intertitre_termine_par_deux_points_reste_un_intertitre(self):
        rubriques = contenu.decouper("**Compétences nécessaires :**\n\n- Rigueur.\n\n**Lieu d'affectation :** Dakar")
        self.assertIn("Rigueur.", rubriques["competences"])
        self.assertIn("Dakar", rubriques["conditions"])

    def test_markdown_en_html_nettoye(self):
        html = contenu.markdown_en_html(
            "**Mission**\n\n- Un :\n  - deux ;\n  - trois.\n\n<script>alert(1)</script>"
        )
        self.assertIn("<strong>Mission</strong>", html)
        self.assertEqual(html.count("<ul>"), 2)
        self.assertNotIn("<script", html)

    def test_nettoyer_html(self):
        propre = contenu.nettoyer_html('<p onclick="x()">A</p><iframe src="x"></iframe><ul><li>B</li></ul>')
        self.assertNotIn("onclick", propre)
        self.assertNotIn("iframe", propre)
        self.assertIn("<li>B</li>", propre)

    def test_reference_sans_texte_refusee(self):
        tronque = DOCUMENT.replace("### FP-03 | Chargé de projet", "### Autre titre")
        with self.assertRaises(contenu.DocumentIncoherent):
            contenu.lire_document(tronque)

    def test_texte_sans_reference_refuse(self):
        tronque = DOCUMENT.replace("| FP-03 | Chargé de projet |", "| XX-03 | Chargé de projet |")
        with self.assertRaises(contenu.DocumentIncoherent):
            contenu.lire_document(tronque)

    def test_le_document_reel_contient_28_fiches(self):
        fiches = contenu.lire_document(DOCUMENT_REEL.read_text(encoding="utf-8"))
        self.assertEqual(len(fiches), 28)
        self.assertEqual(fiches[0].reference, "FP-01")
        self.assertEqual(fiches[-1].reference, "FP-28")
        fp11 = fiches[10]
        self.assertIn("Version du CREPE", fp11.texte)
        self.assertIn("Coordonner le comité local de gestion du projet.", fp11.texte)
        self.assertEqual(len(fiches[15].postes), 5)  # Gardien dans cinq départements
        self.assertEqual(sum(len(f.postes) for f in fiches), 31)
        self.assertEqual([f.reference for f in fiches if not f.postes], ["FP-25", "FP-26", "FP-27", "FP-28"])
        for fiche in fiches:
            self.assertTrue(fiche.rubriques["mission"], fiche.reference)


class CommandeImportTests(TestCase):
    def setUp(self):
        self.societe, self.postes = creer_organisation()
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.chemin = Path(dossier.name) / "fiches.md"
        self.chemin.write_text(DOCUMENT, encoding="utf-8")

    def lancer(self, *options, source=None):
        sortie = StringIO()
        call_command(
            "jed_fiches_poste_import", "--source", str(source or self.chemin),
            *options, stdout=sortie, stderr=StringIO(),
        )
        return sortie.getvalue()

    def test_importe_les_fiches_en_brouillon(self):
        sortie = self.lancer()
        self.assertEqual(FichePoste.objects.count(), 3)
        gardien = FichePoste.objects.get(reference="FP-01")
        self.assertEqual((gardien.statut, gardien.version), (FichePoste.BROUILLON, 1))
        self.assertEqual(gardien.intitule, "Gardien")
        self.assertEqual(gardien.categorie, "3e")
        self.assertEqual(gardien.rattachement_texte, "Directeur de centre")
        self.assertEqual(gardien.societe, self.societe)
        self.assertIsNone(gardien.fiche_superieure)
        self.assertIsNone(gardien.validee_par)
        self.assertIn("<li>Tenir un registre.</li>", gardien.taches)
        self.assertIn("Version du second centre", gardien.contenu_integral)
        self.assertEqual(gardien.contenu_integral.count("<ul>"), 5)
        self.assertEqual(gardien.postes_rattaches().count(), 2)
        self.assertEqual(FichePoste.objects.get(reference="FP-02").horaires, "8 h par jour ouvré")
        self.assertIn("Fiches créées : 3", sortie)
        self.assertIn("Fiches mises à jour : 0", sortie)

    def test_un_poste_introuvable_est_signale_et_jamais_cree(self):
        sortie = self.lancer()
        self.assertEqual(JobPosition.objects.count(), 3)
        self.assertIn("Poste introuvable : FP-02 | Atelier : Magasinier", sortie)
        comptable = FichePoste.objects.get(reference="FP-02")
        self.assertEqual(list(comptable.postes_rattaches()), [self.postes["comptable"]])

    def test_le_rapport_donne_les_rubriques_vides(self):
        sortie = self.lancer()
        self.assertIn("FP-01 : remplies mission, taches, competences ; vides profil, conditions", sortie)
        self.assertIn("FP-03 : remplies mission ; vides taches, competences, profil, conditions", sortie)

    def test_deuxieme_passage_sans_doublon(self):
        self.lancer()
        sortie = self.lancer()
        self.assertEqual(FichePoste.objects.count(), 3)
        self.assertIn("Fiches créées : 0", sortie)
        self.assertIn("Fiches mises à jour : 3", sortie)
        self.assertIn("Fiches protégées (modifiées dans Horilla) : 0", sortie)
        self.assertEqual(FichePoste.objects.get(reference="FP-01").postes_rattaches().count(), 2)

    def test_un_brouillon_reste_tel_quel_suit_le_document(self):
        self.lancer()
        self.chemin.write_text(
            DOCUMENT.replace("Assurer la sécurité du centre.", "Assurer la sécurité du site."),
            encoding="utf-8",
        )
        self.lancer()
        self.assertIn("sécurité du site.", FichePoste.objects.get(reference="FP-01").mission)

    def test_un_brouillon_modifie_dans_horilla_n_est_pas_ecrase(self):
        self.lancer()
        gardien = FichePoste.objects.get(reference="FP-01")
        gardien.profil = "<p>Complété par les RH.</p>"
        gardien.save()
        sortie = self.lancer()
        gardien.refresh_from_db()
        self.assertEqual(gardien.profil, "<p>Complété par les RH.</p>")
        self.assertIn("Brouillon modifié dans Horilla, non écrasé : FP-01", sortie)
        self.assertIn("Fiches protégées (modifiées dans Horilla) : 1", sortie)
        self.assertIn("Fiches mises à jour : 2", sortie)
        # L'essai à blanc le signale aussi.
        self.assertIn("Brouillon modifié dans Horilla, non écrasé : FP-01", self.lancer("--dry-run"))

    def test_forcer_ecrase_fiche_par_fiche(self):
        self.lancer()
        for reference in ("FP-01", "FP-02"):
            fiche = FichePoste.objects.get(reference=reference)
            fiche.profil = "<p>Complété par les RH.</p>"
            fiche.save()
        sortie = self.lancer("--forcer", "FP-01")
        self.assertEqual(FichePoste.objects.get(reference="FP-01").profil, "")
        self.assertEqual(FichePoste.objects.get(reference="FP-02").profil, "<p>Complété par les RH.</p>")
        self.assertIn("Brouillon modifié dans Horilla, écrasé (--forcer) : FP-01", sortie)
        self.assertIn("Brouillon modifié dans Horilla, non écrasé : FP-02", sortie)
        self.assertIn("Fiches protégées (modifiées dans Horilla) : 1", sortie)
        # Une fois écrasée, la fiche suit de nouveau le document.
        self.assertIn("Fiches protégées (modifiées dans Horilla) : 1", self.lancer())

    def test_forcer_une_reference_inconnue_est_refuse(self):
        with self.assertRaises(CommandError):
            self.lancer("--forcer", "FP-99")

    def test_forcer_ne_touche_pas_une_fiche_validee(self):
        self.lancer()
        rh = creer_employe("Rokhaya").employee_user_id
        gardien = FichePoste.objects.get(reference="FP-01")
        gardien.mission = "<p>Validée par les RH.</p>"
        gardien.save()
        gardien.valider(rh)
        sortie = self.lancer("--forcer", "FP-01")
        gardien.refresh_from_db()
        self.assertEqual(gardien.mission, "<p>Validée par les RH.</p>")
        self.assertIn("Fiche déjà validée, non modifiée : FP-01", sortie)

    def test_forcer_ne_touche_pas_une_fiche_archivee(self):
        self.lancer()
        charge = FichePoste.objects.get(reference="FP-03")
        charge.mission = "<p>Archivée telle quelle.</p>"
        charge.save()
        charge.archiver()
        sortie = self.lancer("--forcer", "FP-03")
        charge.refresh_from_db()
        self.assertEqual(charge.mission, "<p>Archivée telle quelle.</p>")
        self.assertEqual(charge.statut, FichePoste.ARCHIVEE)
        self.assertEqual(FichePoste.objects.filter(reference="FP-03").count(), 1)
        self.assertIn("Fiche archivée, non modifiée : FP-03", sortie)

    def test_un_brouillon_cree_a_la_main_avec_une_reference_du_document_est_protege(self):
        FichePoste.objects.create(
            reference="FP-01", intitule="Saisie à la main", societe=self.societe,
            mission="<p>Écrit par les RH.</p>",
        )
        sortie = self.lancer()
        fiche = FichePoste.objects.get(reference="FP-01")
        self.assertEqual(fiche.intitule, "Saisie à la main")
        self.assertEqual(fiche.mission, "<p>Écrit par les RH.</p>")
        self.assertIn("Brouillon modifié dans Horilla, non écrasé : FP-01", sortie)

    def test_un_rattachement_ajoute_a_la_main_reste_quand_l_import_reecrit_la_fiche(self):
        self.lancer()
        charge = FichePoste.objects.get(reference="FP-03")
        chauffeur = JobPosition.objects.create(
            job_position="Chauffeur", department_id=self.postes["comptable"].department_id
        )
        charge.definir_postes([chauffeur])
        charge.profil = "<p>Complété par les RH.</p>"
        charge.save()
        self.lancer("--forcer", "FP-03")
        charge.refresh_from_db()
        self.assertEqual(charge.profil, "")  # la fiche a bien été réécrite
        self.assertEqual(list(charge.postes_rattaches()), [chauffeur])

    def test_un_rattachement_ajoute_a_la_main_n_est_jamais_supprime(self):
        self.lancer()
        charge = FichePoste.objects.get(reference="FP-03")  # sans poste au manifeste
        chauffeur = JobPosition.objects.create(
            job_position="Chauffeur", department_id=self.postes["comptable"].department_id
        )
        charge.definir_postes([chauffeur])
        gardien = FichePoste.objects.get(reference="FP-01")
        # Passage normal, puis passage forcé : le rattachement manuel reste.
        self.lancer()
        self.assertEqual(list(charge.postes_rattaches()), [chauffeur])
        self.lancer("--forcer", "FP-03")
        self.assertEqual(list(charge.postes_rattaches()), [chauffeur])
        # Et les postes du manifeste sont toujours là.
        self.assertEqual(gardien.postes_rattaches().count(), 2)

    def test_une_fiche_validee_n_est_jamais_modifiee(self):
        self.lancer()
        rh = creer_employe("Rokhaya").employee_user_id
        gardien = FichePoste.objects.get(reference="FP-01")
        gardien.mission = "<p>Validée par les RH.</p>"
        gardien.save()
        gardien.valider(rh)
        revision = gardien.creer_revision()
        sortie = self.lancer()
        for fiche in (gardien, revision):
            fiche.refresh_from_db()
            self.assertEqual(fiche.mission, "<p>Validée par les RH.</p>")
        self.assertEqual(FichePoste.objects.count(), 4)
        self.assertIn("Fiches ignorées (déjà validées ou archivées) : 1", sortie)
        self.assertIn("Fiche déjà validée, non modifiée : FP-01", sortie)
        self.assertIn("Fiches mises à jour : 2", sortie)

    def test_une_fiche_archivee_n_est_pas_recreee(self):
        self.lancer()
        FichePoste.objects.get(reference="FP-03").archiver()
        sortie = self.lancer()
        self.assertEqual(FichePoste.objects.filter(reference="FP-03").count(), 1)
        self.assertIn("Fiche archivée, non modifiée : FP-03", sortie)

    def test_dry_run_n_ecrit_rien(self):
        sortie = self.lancer("--dry-run")
        self.assertEqual(FichePoste.objects.count(), 0)
        self.assertIn("Fiches créées : 3", sortie)
        self.assertIn("Essai à blanc", sortie)

    def test_postes_restes_sans_fiche_dans_le_rapport(self):
        JobPosition.objects.create(job_position="Chauffeur", department_id=self.postes["comptable"].department_id)
        sortie = self.lancer()
        self.assertIn("Postes Horilla sans fiche : 1", sortie)
        self.assertIn("Bureau : Chauffeur", sortie)

    def test_document_incoherent_refuse(self):
        self.chemin.write_text(DOCUMENT.replace("### FP-03 | Chargé de projet", "### Autre"), encoding="utf-8")
        with self.assertRaises(CommandError):
            self.lancer()
        self.assertEqual(FichePoste.objects.count(), 0)

    def test_un_poste_deja_couvert_par_une_autre_fiche_est_signale(self):
        from jed_fiches_poste.tests.outils import creer_fiche

        creer_fiche("Autre fiche", postes=[self.postes["comptable"]], reference="FP-90")
        sortie = self.lancer()
        self.assertIn("Poste déjà couvert par FP-90 : FP-02 | Bureau : Comptable", sortie)
        self.assertEqual(FichePoste.objects.get(reference="FP-02").postes_rattaches().count(), 0)

    def test_le_document_reel_donne_28_fiches_sans_doublon(self):
        sortie = self.lancer(source=DOCUMENT_REEL)
        self.assertEqual(FichePoste.objects.count(), 28)
        self.assertIn("Fiches créées : 28", sortie)
        self.assertIn("Fiches en erreur : 0", sortie)
        # Les postes du catalogue n'existent pas dans cette base : aucun n'est créé.
        self.assertEqual(JobPosition.objects.count(), 3)
        fp11 = FichePoste.objects.get(reference="FP-11")
        self.assertIn("Version du CREPE", fp11.contenu_integral)
        self.assertIn("Coordonner le comité local de gestion du projet.", fp11.contenu_integral)
        self.assertTrue(all(f.statut == FichePoste.BROUILLON for f in FichePoste.objects.all()))
        # L'import n'invente pas d'intitulé court : il signale celui qui manque.
        self.assertEqual(FichePoste.objects.get(reference="FP-25").intitule_court, "")
        self.assertIn("Intitulé court à renseigner : FP-25", sortie)
        sortie = self.lancer(source=DOCUMENT_REEL)
        self.assertEqual(FichePoste.objects.count(), 28)
        self.assertIn("Fiches créées : 0", sortie)
        self.assertIn("Fiches mises à jour : 28", sortie)
