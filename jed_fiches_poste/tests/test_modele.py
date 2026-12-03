from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from jed_fiches_poste.models import FichePoste, RattachementPoste
from jed_fiches_poste.tests.outils import creer_employe, creer_fiche, creer_organisation


class RattachementTests(TestCase):
    def setUp(self):
        self.societe, self.postes = creer_organisation()

    def test_une_fiche_peut_couvrir_plusieurs_postes(self):
        fiche = creer_fiche(postes=[self.postes["gardien_atelier"], self.postes["gardien_bureau"]])
        self.assertEqual(fiche.postes_rattaches().count(), 2)
        self.assertEqual(FichePoste.pour_poste(self.postes["gardien_bureau"]), fiche)

    def test_un_poste_ne_peut_pas_avoir_deux_fiches_non_archivees(self):
        creer_fiche(postes=[self.postes["comptable"]])
        autre = creer_fiche(intitule="Comptable bis")
        with self.assertRaises(ValidationError):
            autre.definir_postes([self.postes["comptable"]])
        self.assertEqual(autre.postes_rattaches().count(), 0)

    def test_la_base_refuse_deux_fiches_en_vigueur_sur_un_poste(self):
        creer_fiche(postes=[self.postes["comptable"]])
        autre = creer_fiche(intitule="Comptable bis")
        with self.assertRaises(IntegrityError), transaction.atomic():
            RattachementPoste.objects.create(
                fiche=autre, poste=self.postes["comptable"], en_vigueur=True
            )

    def test_un_poste_se_libere_quand_sa_fiche_est_archivee(self):
        ancienne = creer_fiche(postes=[self.postes["comptable"]])
        ancienne.archiver()
        nouvelle = creer_fiche(intitule="Comptable bis")
        nouvelle.definir_postes([self.postes["comptable"]])
        self.assertEqual(FichePoste.pour_poste(self.postes["comptable"]), nouvelle)

    def test_postes_sans_fiche(self):
        creer_fiche(postes=[self.postes["comptable"]])
        sans_fiche = set(FichePoste.postes_sans_fiche())
        self.assertEqual(
            sans_fiche, {self.postes["gardien_atelier"], self.postes["gardien_bureau"]}
        )

    def test_agents_concernes(self):
        fiche = creer_fiche(postes=[self.postes["gardien_atelier"], self.postes["gardien_bureau"]])
        creer_employe("Awa", self.postes["gardien_atelier"])
        creer_employe("Binta", self.postes["gardien_bureau"])
        creer_employe("Codou", self.postes["comptable"])
        self.assertEqual(fiche.agents().count(), 2)


class ReferenceEtIntituleTests(TestCase):
    def test_reference_attribuee_automatiquement(self):
        premiere = FichePoste.objects.create(intitule="Un")
        FichePoste.objects.create(intitule="Importée", reference="FP-28")
        suivante = FichePoste.objects.create(intitule="Deux")
        self.assertEqual(premiere.reference, "FP-01")
        self.assertEqual(suivante.reference, "FP-29")

    def test_nouvelle_fiche_en_brouillon_version_1(self):
        fiche = FichePoste.objects.create(intitule="Un")
        self.assertEqual((fiche.statut, fiche.version), (FichePoste.BROUILLON, 1))

    def test_intitule_court_obligatoire_au_dela_de_50_caracteres(self):
        long = "Responsable des installations solaires et de la formation photovoltaïque"
        fiche = FichePoste(intitule=long)
        with self.assertRaises(ValidationError) as contexte:
            fiche.full_clean()
        self.assertIn("intitule_court", contexte.exception.message_dict)
        fiche.intitule_court = "Responsable des installations solaires"
        fiche.full_clean()
        self.assertEqual(fiche.titre_offre, "Responsable des installations solaires")

    def test_titre_offre_sans_intitule_court(self):
        self.assertEqual(FichePoste(intitule="Gardien").titre_offre, "Gardien")


class ValidationTests(TestCase):
    def setUp(self):
        self.societe, self.postes = creer_organisation()
        self.rh = creer_employe("Responsable").employee_user_id

    def test_valider_renseigne_statut_version_auteur_et_date(self):
        fiche = creer_fiche(postes=[self.postes["comptable"]])
        fiche.valider(self.rh)
        fiche.refresh_from_db()
        self.assertEqual(fiche.statut, FichePoste.VALIDEE)
        self.assertEqual(fiche.version, 1)
        self.assertEqual(fiche.validee_par, self.rh)
        self.assertEqual(fiche.date_validation, timezone.localdate())

    def test_valider_refuse_un_intitule_long_sans_intitule_court(self):
        fiche = creer_fiche(intitule="x" * 60)
        with self.assertRaises(ValidationError):
            fiche.valider(self.rh)
        fiche.refresh_from_db()
        self.assertEqual(fiche.statut, FichePoste.BROUILLON)

    def test_modifier_une_fiche_validee_cree_une_nouvelle_version_en_brouillon(self):
        fiche = creer_fiche(postes=[self.postes["comptable"]])
        fiche.valider(self.rh)
        revision = fiche.creer_revision()
        self.assertEqual(revision.reference, fiche.reference)
        self.assertEqual((revision.statut, revision.version), (FichePoste.BROUILLON, 2))
        self.assertEqual(revision.version_precedente, fiche)
        self.assertEqual(revision.mission, fiche.mission)
        self.assertIsNone(revision.validee_par)
        # Une seule révision en cours par fiche.
        self.assertEqual(fiche.creer_revision(), revision)
        # Tant que la révision n'est pas validée, la version 1 reste en vigueur.
        self.assertEqual(FichePoste.pour_poste(self.postes["comptable"]), fiche)
        self.assertEqual(list(revision.postes_rattaches()), [self.postes["comptable"]])

    def test_valider_la_nouvelle_version_archive_la_precedente(self):
        fiche = creer_fiche(postes=[self.postes["comptable"]])
        fiche.valider(self.rh)
        revision = fiche.creer_revision()
        revision.mission = "<p>Mission révisée.</p>"
        revision.save()
        revision.valider(self.rh)
        fiche.refresh_from_db()
        revision.refresh_from_db()
        self.assertEqual(fiche.statut, FichePoste.ARCHIVEE)
        self.assertEqual((revision.statut, revision.version), (FichePoste.VALIDEE, 2))
        self.assertEqual(FichePoste.pour_poste(self.postes["comptable"]), revision)

    def test_la_fiche_superieure_suit_la_nouvelle_version(self):
        chef = creer_fiche(intitule="Chef")
        chef.valider(self.rh)
        subordonne = creer_fiche(intitule="Subordonné", fiche_superieure=chef)
        revision = chef.creer_revision()
        revision.valider(self.rh)
        subordonne.refresh_from_db()
        self.assertEqual(subordonne.fiche_superieure, revision)

    def test_une_revision_abandonnee_n_empeche_pas_la_suivante(self):
        fiche = creer_fiche(postes=[self.postes["comptable"]])
        fiche.valider(self.rh)
        fiche.creer_revision().archiver()
        suivante = fiche.creer_revision()
        self.assertEqual((suivante.statut, suivante.version), (FichePoste.BROUILLON, 3))
        self.assertEqual(FichePoste.pour_poste(self.postes["comptable"]), fiche)

    def test_une_revision_peut_changer_les_postes(self):
        fiche = creer_fiche(postes=[self.postes["gardien_atelier"], self.postes["comptable"]])
        fiche.valider(self.rh)
        revision = fiche.creer_revision()
        revision.definir_postes([self.postes["gardien_atelier"], self.postes["gardien_bureau"]])
        # Rien ne change tant que la révision n'est pas validée.
        self.assertEqual(FichePoste.pour_poste(self.postes["comptable"]), fiche)
        self.assertIsNone(FichePoste.pour_poste(self.postes["gardien_bureau"]))
        revision.valider(self.rh)
        self.assertEqual(FichePoste.pour_poste(self.postes["gardien_atelier"]), revision)
        self.assertEqual(FichePoste.pour_poste(self.postes["gardien_bureau"]), revision)
        self.assertIsNone(FichePoste.pour_poste(self.postes["comptable"]))

    def test_archiver_une_fiche_validee_laisse_ses_postes_a_sa_revision(self):
        fiche = creer_fiche(postes=[self.postes["comptable"]])
        fiche.valider(self.rh)
        revision = fiche.creer_revision()
        fiche.archiver()
        self.assertEqual(FichePoste.pour_poste(self.postes["comptable"]), revision)
        self.assertEqual(set(FichePoste.postes_sans_fiche()) & {self.postes["comptable"]}, set())

    def test_une_fiche_validee_ne_se_modifie_plus_par_save(self):
        fiche = creer_fiche(postes=[self.postes["comptable"]])
        fiche.valider(self.rh)
        fiche.mission = "<p>Changée en douce.</p>"
        with self.assertRaises(ValidationError):
            fiche.save()
        with self.assertRaises(ValidationError):
            fiche.definir_postes([])
        fiche.refresh_from_db()
        self.assertEqual(fiche.mission, "<p>Mission fictive.</p>")
        self.assertEqual(fiche.postes_rattaches().count(), 1)

    def test_une_fiche_archivee_ne_revient_pas(self):
        fiche = creer_fiche()
        fiche.archiver()
        fiche.statut = FichePoste.BROUILLON
        with self.assertRaises(ValidationError):
            fiche.save()

    def test_un_seul_brouillon_et_une_seule_validee_par_reference(self):
        fiche = creer_fiche()
        with self.assertRaises(IntegrityError), transaction.atomic():
            FichePoste.objects.create(intitule="Doublon", reference=fiche.reference, version=2)
        fiche.valider(self.rh)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FichePoste.objects.create(
                intitule="Doublon", reference=fiche.reference, version=2, statut=FichePoste.VALIDEE
            )

    def test_les_bascules_de_postes_sont_tracees(self):
        from auditlog.models import LogEntry

        fiche = creer_fiche(postes=[self.postes["comptable"]])
        lien = fiche.rattachements.get()
        fiche.archiver()
        self.assertIn("en_vigueur", LogEntry.objects.get_for_object(lien).first().changes_dict)

    def test_seul_un_brouillon_se_valide(self):
        fiche = creer_fiche()
        fiche.valider(self.rh)
        with self.assertRaises(ValidationError):
            fiche.valider(self.rh)

    def test_seule_une_fiche_validee_se_revise(self):
        with self.assertRaises(ValidationError):
            creer_fiche().creer_revision()

    def test_dupliquer_cree_un_brouillon_sans_poste(self):
        fiche = creer_fiche(postes=[self.postes["comptable"]], categorie="7B")
        fiche.valider(self.rh)
        copie = fiche.dupliquer()
        self.assertNotEqual(copie.reference, fiche.reference)
        self.assertEqual((copie.statut, copie.version), (FichePoste.BROUILLON, 1))
        self.assertEqual((copie.mission, copie.categorie), (fiche.mission, "7B"))
        self.assertEqual(copie.postes_rattaches().count(), 0)
        self.assertIsNone(copie.validee_par)

    def test_dupliquer_recopie_le_texte_et_rien_d_autre(self):
        from django.core.files.base import ContentFile

        chef = creer_fiche(intitule="Chef")
        fiche = creer_fiche(
            intitule="Comptable",
            postes=[self.postes["comptable"]],
            taches="<p>Tâches.</p>",
            competences="<p>Compétences.</p>",
            profil="<p>Profil.</p>",
            conditions="<p>Conditions.</p>",
            contenu_integral="<p>Texte intégral.</p>",
            fiche_superieure=chef,
            societe=self.societe,
        )
        fiche.fichier_source.save("fiche.pdf", ContentFile(b"%PDF-fictif"))
        self.addCleanup(fiche.fichier_source.delete, save=False)
        fiche.valider(self.rh)
        fiche.creer_revision().valider(self.rh)  # la fiche d'origine est en version 2
        origine = FichePoste.objects.get(reference=fiche.reference, statut=FichePoste.VALIDEE)
        copie = origine.dupliquer()
        copie.refresh_from_db()
        # Recopié : les rubriques et le texte intégral.
        for champ in ("mission", "taches", "competences", "profil", "conditions", "contenu_integral"):
            self.assertEqual(getattr(copie, champ), getattr(origine, champ), champ)
        # Neuf : référence et intitulé.
        self.assertNotEqual(copie.reference, origine.reference)
        self.assertEqual(copie.intitule, "Copy of Comptable")
        # Non recopié.
        self.assertIsNone(copie.fiche_superieure)
        self.assertEqual(copie.postes_rattaches().count(), 0)
        self.assertEqual((copie.statut, copie.version), (FichePoste.BROUILLON, 1))
        self.assertIsNone(copie.version_precedente)
        self.assertIsNone(copie.validee_par)
        self.assertIsNone(copie.date_validation)
        self.assertFalse(copie.fichier_source)

    def test_dupliquer_un_intitule_long_reste_dans_la_limite(self):
        copie = creer_fiche(intitule="x" * 100).dupliquer()
        self.assertEqual(len(copie.intitule), 100)

    def test_les_modifications_sont_tracees_par_auditlog(self):
        from auditlog.models import LogEntry

        fiche = creer_fiche()
        fiche.mission = "<p>Autre mission.</p>"
        fiche.save()
        actions = LogEntry.objects.get_for_object(fiche)
        self.assertGreaterEqual(actions.count(), 2)
        self.assertIn("mission", actions.first().changes_dict)
