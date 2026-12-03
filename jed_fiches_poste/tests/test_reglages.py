"""Entrée « Fiches de poste » de la page Réglages, rubrique « Organisation »."""

from django.test import RequestFactory, TestCase
from django.urls import reverse

from horilla.menu import get_settings_menu
from jed_fiches_poste.tests.outils import creer_employe, creer_organisation, mettre_dans_groupe


class EntreeReglagesTests(TestCase):
    def setUp(self):
        self.societe, self.postes = creer_organisation()
        self.rh = creer_employe("Rokhaya").employee_user_id
        mettre_dans_groupe(self.rh, "RH")
        self.agent = creer_employe("Gora", self.postes["gardien_atelier"]).employee_user_id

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

    def test_les_rh_voient_l_entree_dans_organisation(self):
        self.assertIn(("Job descriptions", reverse("jed-fiches-poste-liste")), self.organisation(self.rh))

    def test_un_agent_ne_voit_pas_l_entree(self):
        self.assertNotIn("Job descriptions", [libelle for libelle, _ in self.organisation(self.agent)])

    def test_la_page_des_reglages_montre_le_lien_aux_rh(self):
        self.client.force_login(self.rh)
        reponse = self.client.get(reverse("settings"), follow=True)
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, f'href="{reverse("jed-fiches-poste-liste")}"')
