from django.test import TestCase
from django.urls import reverse

from jed_fiches_poste.models import FichePoste
from jed_fiches_poste.tests.outils import (
    creer_employe,
    creer_fiche,
    creer_organisation,
    donner_droits,
    mettre_dans_groupe,
)
from recruitment.models import Recruitment


class OngletEmployeTests(TestCase):
    def setUp(self):
        self.societe, self.postes = creer_organisation()
        self.responsable_rh = creer_employe("Rokhaya").employee_user_id
        mettre_dans_groupe(self.responsable_rh, "Responsable RH")
        self.chef = creer_employe("Cheikh", self.postes["comptable"])
        self.gardien = creer_employe("Gora", self.postes["gardien_atelier"], responsable=self.chef)
        self.sans_fiche = creer_employe("Aminata", self.postes["gardien_bureau"])
        self.fiche = creer_fiche(
            "Gardien", postes=[self.postes["gardien_atelier"]], mission="<p>Veiller sur le centre.</p>"
        )
        self.fiche.valider(self.responsable_rh)

    def onglet(self, employe):
        return self.client.get(reverse("jed-fiches-poste-onglet", kwargs={"pk": employe.pk}))

    def test_l_onglet_est_declare_sur_la_fiche_employe(self):
        from employee.cbv.employee_profile import EmployeeProfileView

        vues = [onglet["view"].__name__ for onglet in EmployeeProfileView.tabs if hasattr(onglet["view"], "__name__")]
        self.assertIn("onglet_employe", vues)

    def test_l_agent_voit_la_fiche_de_son_poste(self):
        self.client.force_login(self.gardien.employee_user_id)
        reponse = self.onglet(self.gardien)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Veiller sur le centre.")
        self.assertContains(reponse, self.fiche.reference)

    def test_aucune_fiche(self):
        self.client.force_login(self.sans_fiche.employee_user_id)
        reponse = self.onglet(self.sans_fiche)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "No validated job description")
        self.assertNotContains(reponse, "Veiller sur le centre.")

    def test_un_brouillon_n_est_pas_montre_a_l_agent(self):
        creer_fiche("Gardien de bureau", postes=[self.postes["gardien_bureau"]], mission="<p>Secret.</p>")
        self.client.force_login(self.sans_fiche.employee_user_id)
        self.assertNotContains(self.onglet(self.sans_fiche), "Secret.")
        self.client.force_login(self.responsable_rh)
        self.assertContains(self.onglet(self.sans_fiche), "Secret.")

    def test_pendant_une_revision_l_agent_voit_la_derniere_version_validee(self):
        revision = self.fiche.creer_revision()
        revision.mission = "<p>Texte de la future version.</p>"
        revision.save()
        self.client.force_login(self.gardien.employee_user_id)
        reponse = self.onglet(self.gardien)
        self.assertContains(reponse, "Veiller sur le centre.")
        self.assertNotContains(reponse, "Texte de la future version.")
        self.assertEqual(reponse.context["fiche"], self.fiche)
        # Le brouillon de révision lui est fermé, la version validée ouverte.
        self.assertEqual(
            self.client.get(reverse("jed-fiches-poste-detail", kwargs={"pk": revision.pk})).status_code, 403
        )
        self.assertEqual(
            self.client.get(reverse("jed-fiches-poste-pdf", kwargs={"pk": self.fiche.pk})).status_code, 200
        )
        # Après validation, il voit la nouvelle version.
        revision.valider(self.responsable_rh)
        self.assertContains(self.onglet(self.gardien), "Texte de la future version.")

    def test_le_responsable_voit_l_onglet_de_son_equipe(self):
        self.client.force_login(self.chef.employee_user_id)
        self.assertContains(self.onglet(self.gardien), "Veiller sur le centre.")

    def test_un_collegue_ne_voit_pas_l_onglet_d_un_autre(self):
        self.client.force_login(self.sans_fiche.employee_user_id)
        self.assertEqual(self.onglet(self.gardien).status_code, 403)


class PagePosteTests(TestCase):
    def bloc(self, poste, utilisateur):
        """Le bloc de la page du poste tel que le voit cet utilisateur."""
        from types import SimpleNamespace

        from horilla.horilla_middlewares import _thread_locals

        ancien = getattr(_thread_locals, "request", None)
        _thread_locals.request = SimpleNamespace(user=utilisateur) if utilisateur else None
        try:
            return str(poste.fiche_de_poste_col())
        finally:
            _thread_locals.request = ancien

    def test_un_brouillon_n_est_montre_qu_aux_rh_sur_la_page_du_poste(self):
        societe, postes = creer_organisation()
        rh = creer_employe("Rokhaya").employee_user_id
        mettre_dans_groupe(rh, "Responsable RH")
        agent = creer_employe("Gora", postes["comptable"]).employee_user_id
        poste = postes["comptable"]

        self.assertIn("No job description", self.bloc(poste, rh))
        self.assertIn("No validated job description", self.bloc(poste, agent))

        fiche = creer_fiche("Comptable", postes=[poste])
        # Brouillon : référence et statut pour les RH seulement.
        self.assertIn(fiche.reference, self.bloc(poste, rh))
        self.assertIn("Draft", self.bloc(poste, rh))
        for vu in (self.bloc(poste, agent), self.bloc(poste, None)):
            self.assertNotIn(fiche.reference, vu)
            self.assertNotIn("Draft", vu)
            self.assertIn("No validated job description", vu)

        # Validée : tout le monde la voit ; l'agent du poste a le lien.
        fiche.valider(rh)
        self.assertIn(fiche.reference, self.bloc(poste, agent))
        self.assertIn(fiche.get_absolute_url(), self.bloc(poste, agent))

        # En révision : les autres voient toujours la version validée, pas le brouillon.
        revision = fiche.creer_revision()
        vu = self.bloc(poste, agent)
        self.assertIn(fiche.get_absolute_url(), vu)
        self.assertNotIn(revision.get_absolute_url(), vu)
        self.assertIn("Validated", vu)
        self.assertNotIn("Draft", vu)

    def test_la_page_du_poste_affiche_le_bloc(self):
        from base.cbv.job_position import JobPositionDetailView

        # L'extension remplace la vue de Horilla à l'instanciation.
        vue = JobPositionDetailView()
        self.assertIn("fiche_de_poste_col", [ligne[1] for ligne in vue.body])


class CreerOffreTests(TestCase):
    def setUp(self):
        self.societe, self.postes = creer_organisation()
        self.rh = creer_employe("Rokhaya").employee_user_id
        mettre_dans_groupe(self.rh, "Responsable RH")
        donner_droits(self.rh, "add_recruitment", application="recruitment")
        self.fiche = creer_fiche(
            "Gardien",
            postes=[self.postes["gardien_atelier"], self.postes["gardien_bureau"]],
            mission="<p>Veiller sur le centre.</p>",
            taches="<ul><li>Faire des rondes</li></ul>",
            competences="<p>Ponctualité.</p>",
            profil="<p>Trois ans d'expérience.</p>",
            societe=self.societe,
        )
        self.client.force_login(self.rh)

    def creer_offre(self, fiche):
        return self.client.post(reverse("jed-fiches-poste-offre", kwargs={"pk": fiche.pk}))

    def test_une_fiche_en_brouillon_ne_donne_pas_d_offre(self):
        self.creer_offre(self.fiche)
        self.assertEqual(Recruitment.default.count(), 0)

    def test_l_offre_est_creee_non_publiee_avec_les_postes_de_la_fiche(self):
        self.fiche.valider(self.rh)
        reponse = self.creer_offre(self.fiche)
        self.assertEqual(reponse.status_code, 302)
        offre = Recruitment.default.get()
        self.assertEqual(offre.title, "Gardien")
        self.assertFalse(offre.is_published)
        self.assertFalse(offre.closed)
        self.assertEqual(offre.company_id, self.societe)
        self.assertEqual(
            set(offre.open_positions.all()),
            {self.postes["gardien_atelier"], self.postes["gardien_bureau"]},
        )
        for texte in ("Veiller sur le centre.", "Faire des rondes", "Ponctualité.", "Trois ans"):
            self.assertIn(texte, offre.description)

    def test_l_offre_est_absente_de_la_page_publique(self):
        self.fiche.valider(self.rh)
        self.creer_offre(self.fiche)
        self.client.logout()
        reponse = self.client.get(reverse("open-recruitments"))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(len(reponse.context["recruitments"]), 0)

    def test_le_titre_de_l_offre_est_l_intitule_court(self):
        longue = creer_fiche(
            "Responsable des installations solaires et de la formation photovoltaïque",
            intitule_court="Responsable des installations solaires",
        )
        longue.valider(self.rh)
        self.creer_offre(longue)
        self.assertEqual(Recruitment.default.get().title, "Responsable des installations solaires")

    def test_sans_le_droit_de_valider_pas_d_offre(self):
        # Groupe « RH » avec le droit Horilla de créer une offre : il manque le droit de valider.
        autre = creer_employe("Ramata").employee_user_id
        mettre_dans_groupe(autre, "RH")
        donner_droits(autre, "add_recruitment", application="recruitment")
        self.fiche.valider(self.rh)
        self.client.force_login(autre)
        self.assertEqual(self.creer_offre(self.fiche).status_code, 403)
        self.assertEqual(Recruitment.default.count(), 0)
        detail = self.client.get(reverse("jed-fiches-poste-detail", kwargs={"pk": self.fiche.pk}))
        self.assertFalse(detail.context["peut_creer_offre"])

    def test_sans_le_droit_du_recrutement_pas_d_offre(self):
        autre = creer_employe("Ramata").employee_user_id
        mettre_dans_groupe(autre, "Responsable RH")
        self.fiche.valider(self.rh)
        self.client.force_login(autre)
        self.assertEqual(self.creer_offre(self.fiche).status_code, 403)
        self.assertEqual(Recruitment.default.count(), 0)


class ExportPdfTests(TestCase):
    def test_la_fiche_s_exporte_en_pdf(self):
        societe, postes = creer_organisation()
        rh = creer_employe("Rokhaya").employee_user_id
        mettre_dans_groupe(rh, "RH")
        fiche = creer_fiche("Gardien", taches="<ul><li>Faire des rondes</li></ul>")
        self.client.force_login(rh)
        reponse = self.client.get(reverse("jed-fiches-poste-pdf", kwargs={"pk": fiche.pk}))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/pdf")
        self.assertTrue(reponse.content.startswith(b"%PDF"))


class ListesTests(TestCase):
    def setUp(self):
        self.societe, self.postes = creer_organisation()
        self.rh = creer_employe("Rokhaya").employee_user_id
        mettre_dans_groupe(self.rh, "RH")
        self.client.force_login(self.rh)
        self.fiche = creer_fiche("Gardien", postes=[self.postes["gardien_atelier"]])
        creer_fiche("Comptable", postes=[self.postes["comptable"]]).archiver()

    def test_filtres_de_la_liste(self):
        adresse = reverse("jed-fiches-poste-liste")
        self.assertContains(self.client.get(adresse), "Gardien")
        creer_fiche("Chauffeur")  # FP-03, non archivée
        chauffeurs = self.client.get(adresse, {"q": "chauff"})
        self.assertContains(chauffeurs, "FP-03")
        self.assertNotContains(chauffeurs, "FP-01")
        archivees = self.client.get(adresse, {"statut": FichePoste.ARCHIVEE})
        self.assertContains(archivees, "FP-02")
        self.assertNotContains(archivees, "FP-01")
        bureau = self.client.get(adresse, {"departement": self.postes["comptable"].department_id.pk})
        self.assertNotContains(bureau, "FP-01")

    def test_postes_sans_fiche(self):
        reponse = self.client.get(reverse("jed-fiches-poste-sans-fiche"))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            set(reponse.context["postes"]),
            {self.postes["gardien_bureau"], self.postes["comptable"]},
        )
