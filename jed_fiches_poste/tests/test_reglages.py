"""Entrée « Fiches de poste » de la page Réglages, rubrique « Organisation »."""

from unittest import mock

from django.test import RequestFactory, TestCase
from django.urls import reverse

from horilla.menu import get_settings_menu
from jed_fiches_poste.tests.outils import creer_employe, creer_organisation, mettre_dans_groupe


class EntreeReglagesTests(TestCase):
    def setUp(self):
        self.societe, self.postes = creer_organisation()
        self.rh = creer_employe("Rokhaya").employee_user_id
        mettre_dans_groupe(self.rh, "RH")
        self.chef = creer_employe("Cheikh", self.postes["comptable"])
        self.agent = creer_employe(
            "Gora", self.postes["gardien_atelier"], responsable=self.chef
        ).employee_user_id

    def organisation(self, utilisateur):
        requete = RequestFactory().get(reverse("settings"))
        requete.user = utilisateur
        rubriques = [r for r in get_settings_menu(requete) if str(r["title"]) == "Organization"]
        self.assertLessEqual(len(rubriques), 1)
        return [(str(e["label"]), str(e["url"])) for r in rubriques for e in r["items"]]

    def test_l_entree_est_declaree_une_seule_fois_apres_les_postes(self):
        from base.sidebar import BaseSettings

        libelles = [str(entree["label"]) for entree in BaseSettings.items]
        self.assertEqual(libelles.count("Job descriptions"), 1)
        self.assertEqual(libelles.index("Job descriptions"), libelles.index("Job Positions") + 1)

    def test_declarer_deux_fois_n_ajoute_rien(self):
        from base.sidebar import BaseSettings
        from jed_fiches_poste.reglages import declarer_entree

        avant = len(BaseSettings.items)
        declarer_entree()
        self.assertEqual(len(BaseSettings.items), avant)

    def test_si_la_rubrique_du_coeur_a_change_le_site_demarre_quand_meme(self):
        import base.sidebar
        from jed_fiches_poste.reglages import declarer_entree

        with mock.patch.dict(vars(base.sidebar)):
            del base.sidebar.BaseSettings
            with self.assertLogs("jed_fiches_poste", level="WARNING"):
                declarer_entree()

    def test_les_rh_voient_l_entree_dans_organisation(self):
        self.assertIn(("Job descriptions", reverse("jed-fiches-poste-reglages")), self.organisation(self.rh))

    def test_un_responsable_qui_n_est_pas_rh_voit_l_entree(self):
        self.assertEqual(
            self.organisation(self.chef.employee_user_id),
            [("Job descriptions", reverse("jed-fiches-poste-reglages"))],
        )

    def test_un_agent_ne_voit_pas_l_entree(self):
        self.assertNotIn("Job descriptions", [libelle for libelle, _ in self.organisation(self.agent)])

    def test_la_page_des_reglages_montre_le_lien_aux_rh(self):
        self.client.force_login(self.rh)
        reponse = self.client.get(reverse("settings"), follow=True)
        self.assertEqual(reponse.status_code, 200)
        # L'identifiant est celui que le gabarit des réglages donne à l'entrée :
        # le menu latéral, lui, ne le porte pas.
        self.assertContains(reponse, 'id="job-descriptions"')
        self.assertContains(reponse, f'href="{reverse("jed-fiches-poste-reglages")}"')

    def test_le_clic_depuis_les_reglages_quitte_la_page_des_reglages(self):
        # La colonne des réglages charge ses liens par htmx dans son panneau :
        # la liste n'y tient pas, on demande donc au navigateur d'y aller.
        self.client.force_login(self.rh)
        reponse = self.client.get(reverse("jed-fiches-poste-reglages"), headers={"HX-Request": "true"})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse.headers["HX-Redirect"], reverse("jed-fiches-poste-liste"))

    def test_une_vraie_navigation_est_redirigee_meme_avec_l_en_tete_htmx(self):
        # Certains navigateurs renvoient HX-Request sur une visite directe :
        # une réponse vide y donnerait une page blanche.
        self.client.force_login(self.rh)
        reponse = self.client.get(
            reverse("jed-fiches-poste-reglages"), headers={"HX-Request": "true", "Sec-Fetch-Mode": "navigate"}
        )
        self.assertRedirects(reponse, reverse("jed-fiches-poste-liste"), fetch_redirect_response=False)

    def test_la_reponse_du_relais_n_est_pas_mise_en_cache(self):
        self.client.force_login(self.rh)
        reponse = self.client.get(reverse("jed-fiches-poste-reglages"), headers={"HX-Request": "true"})
        self.assertIn("no-store", reponse.headers["Cache-Control"])

    def test_l_adresse_ouverte_directement_mene_a_la_liste(self):
        self.client.force_login(self.rh)
        self.assertRedirects(
            self.client.get(reverse("jed-fiches-poste-reglages")),
            reverse("jed-fiches-poste-liste"),
            fetch_redirect_response=False,
        )
