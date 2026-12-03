from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from employee.models import EmployeeWorkInformation
from jed_fiches_poste import droits
from jed_fiches_poste.models import FichePoste
from jed_fiches_poste.tests.outils import (
    creer_employe,
    creer_fiche,
    creer_organisation,
    mettre_dans_groupe,
)


class DroitsTests(TestCase):
    def setUp(self):
        self.societe, self.postes = creer_organisation()
        self.responsable_rh = creer_employe("Rokhaya").employee_user_id
        mettre_dans_groupe(self.responsable_rh, "Responsable RH")
        self.rh = creer_employe("Ramata").employee_user_id
        mettre_dans_groupe(self.rh, "RH")
        self.chef = creer_employe("Cheikh", self.postes["comptable"])
        self.gardien = creer_employe("Gora", self.postes["gardien_atelier"], responsable=self.chef)
        self.autre = creer_employe("Aminata", self.postes["gardien_bureau"])

        self.fiche_gardien = creer_fiche("Gardien", postes=[self.postes["gardien_atelier"]])
        self.fiche_gardien.valider(self.responsable_rh)
        self.fiche_comptable = creer_fiche("Comptable", postes=[self.postes["comptable"]])
        self.fiche_comptable.valider(self.responsable_rh)
        self.brouillon = creer_fiche("Gardien de bureau", postes=[self.postes["gardien_bureau"]])

    def adresse(self, nom, fiche):
        return reverse(nom, kwargs={"pk": fiche.pk})

    # --- Groupes -----------------------------------------------------------

    def test_le_groupe_rh_ne_recoit_pas_le_droit_de_creer_des_offres(self):
        for nom in ("RH", "Responsable RH"):
            self.assertFalse(
                Group.objects.get(name=nom).permissions.filter(codename="add_recruitment").exists(), nom
            )

    def test_les_deux_groupes_existent_avec_leurs_droits(self):
        codes = lambda nom: set(  # noqa: E731
            Group.objects.get(name=nom).permissions.filter(
                content_type__app_label="jed_fiches_poste"
            ).values_list("codename", flat=True)
        )
        self.assertEqual(codes("RH"), {"view_ficheposte", "add_ficheposte", "change_ficheposte"})
        self.assertEqual(
            codes("Responsable RH"),
            {"view_ficheposte", "add_ficheposte", "change_ficheposte", "valider_ficheposte"},
        )

    # --- Qui voit quoi -----------------------------------------------------

    def test_un_agent_voit_sa_fiche_et_pas_celle_d_un_autre_poste(self):
        utilisateur = self.gardien.employee_user_id
        self.assertEqual(list(droits.fiches_visibles(utilisateur)), [self.fiche_gardien])
        self.client.force_login(utilisateur)
        self.assertEqual(
            self.client.get(self.adresse("jed-fiches-poste-detail", self.fiche_gardien)).status_code, 200
        )
        self.assertEqual(
            self.client.get(self.adresse("jed-fiches-poste-detail", self.fiche_comptable)).status_code, 403
        )
        self.assertEqual(
            self.client.get(self.adresse("jed-fiches-poste-pdf", self.fiche_comptable)).status_code, 403
        )

    def test_un_agent_ne_voit_pas_une_fiche_en_brouillon(self):
        utilisateur = self.autre.employee_user_id
        self.assertEqual(droits.fiches_visibles(utilisateur).count(), 0)
        self.client.force_login(utilisateur)
        self.assertEqual(
            self.client.get(self.adresse("jed-fiches-poste-detail", self.brouillon)).status_code, 403
        )

    def test_un_responsable_voit_les_fiches_des_postes_de_son_equipe(self):
        visibles = set(droits.fiches_visibles(self.chef.employee_user_id))
        self.assertEqual(visibles, {self.fiche_comptable, self.fiche_gardien})

    def test_un_responsable_voit_tous_les_niveaux_en_dessous_en_lecture_seule(self):
        # Cheikh dirige Gora ; Directrice dirige Cheikh : deux niveaux sous elle.
        directrice = creer_employe("Directrice")
        info = EmployeeWorkInformation.objects.get(employee_id=self.chef)
        info.reporting_manager_id = directrice
        info.save()
        utilisateur = directrice.employee_user_id
        self.assertEqual(droits.equipe(directrice), {self.chef.pk, self.gardien.pk})
        self.assertEqual(
            set(droits.fiches_visibles(utilisateur)), {self.fiche_comptable, self.fiche_gardien}
        )
        self.client.force_login(utilisateur)
        detail = self.client.get(self.adresse("jed-fiches-poste-detail", self.fiche_gardien))
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(list(detail.context["agents"]), [self.gardien])
        onglet = self.client.get(reverse("jed-fiches-poste-onglet", kwargs={"pk": self.gardien.pk}))
        self.assertEqual(onglet.status_code, 200)
        # Lecture seule.
        self.assertEqual(
            self.client.get(self.adresse("jed-fiches-poste-modifier", self.fiche_gardien)).status_code, 403
        )
        for nom in ("valider", "archiver", "dupliquer", "reviser", "offre"):
            reponse = self.client.post(self.adresse(f"jed-fiches-poste-{nom}", self.fiche_gardien))
            self.assertEqual(reponse.status_code, 403, nom)
        # Hors de sa ligne hiérarchique : rien.
        self.assertEqual(
            self.client.get(reverse("jed-fiches-poste-onglet", kwargs={"pk": self.autre.pk})).status_code, 403
        )

    def test_une_boucle_dans_la_hierarchie_ne_bloque_pas(self):
        info = EmployeeWorkInformation.objects.get(employee_id=self.chef)
        info.reporting_manager_id = self.gardien  # Gora dirige Cheikh, qui dirige Gora
        info.save()
        self.assertEqual(droits.equipe(self.chef), {self.gardien.pk})
        self.assertEqual(droits.equipe(self.gardien), {self.chef.pk})

    def test_fichier_officiel_joint(self):
        from django.core.files.base import ContentFile

        self.fiche_gardien.fichier_source.save("fiche-gardien.pdf", ContentFile(b"%PDF-fictif"))
        self.addCleanup(self.fiche_gardien.fichier_source.delete, save=False)
        adresse = self.adresse("jed-fiches-poste-fichier", self.fiche_gardien)
        # L'agent télécharge le fichier officiel de sa propre fiche validée.
        self.client.force_login(self.gardien.employee_user_id)
        reponse = self.client.get(adresse)
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(b"".join(reponse.streaming_content), b"%PDF-fictif")
        self.assertContains(
            self.client.get(reverse("jed-fiches-poste-onglet", kwargs={"pk": self.gardien.pk})), adresse
        )
        # Un agent d'un autre poste, non.
        self.client.force_login(self.autre.employee_user_id)
        self.assertEqual(self.client.get(adresse).status_code, 403)
        # Sans fichier joint : introuvable.
        self.client.force_login(self.chef.employee_user_id)
        self.assertEqual(
            self.client.get(self.adresse("jed-fiches-poste-fichier", self.fiche_comptable)).status_code, 404
        )

    def test_les_rh_voient_tout(self):
        self.assertEqual(droits.fiches_visibles(self.rh).count(), 3)
        self.client.force_login(self.rh)
        reponse = self.client.get(reverse("jed-fiches-poste-liste"))
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, self.brouillon.reference)

    def test_la_liste_d_un_agent_ne_contient_que_sa_fiche(self):
        self.client.force_login(self.gardien.employee_user_id)
        reponse = self.client.get(reverse("jed-fiches-poste-liste"))
        self.assertContains(reponse, self.fiche_gardien.reference)
        self.assertNotContains(reponse, self.fiche_comptable.reference)

    # --- Qui crée, modifie et valide --------------------------------------

    def test_un_agent_ne_cree_ni_ne_modifie_ni_ne_valide(self):
        self.client.force_login(self.gardien.employee_user_id)
        self.assertEqual(self.client.get(reverse("jed-fiches-poste-creer")).status_code, 403)
        self.assertEqual(
            self.client.get(self.adresse("jed-fiches-poste-modifier", self.brouillon)).status_code, 403
        )
        for nom in ("valider", "archiver", "dupliquer", "reviser", "offre"):
            reponse = self.client.post(self.adresse(f"jed-fiches-poste-{nom}", self.fiche_gardien))
            self.assertEqual(reponse.status_code, 403, nom)
        self.assertEqual(self.client.get(reverse("jed-fiches-poste-sans-fiche")).status_code, 403)
        self.assertEqual(FichePoste.objects.count(), 3)

    def test_le_groupe_rh_cree_et_modifie(self):
        self.client.force_login(self.rh)
        reponse = self.client.post(
            reverse("jed-fiches-poste-creer"),
            {"intitule": "Chauffeur", "mission": "<p>Conduire.</p>", "postes": []},
        )
        self.assertEqual(reponse.status_code, 302)
        fiche = FichePoste.objects.get(intitule="Chauffeur")
        self.assertEqual(fiche.statut, FichePoste.BROUILLON)
        reponse = self.client.post(
            self.adresse("jed-fiches-poste-modifier", fiche),
            {"intitule": "Chauffeur", "mission": "<p>Conduire prudemment.</p>", "categorie": "5e"},
        )
        self.assertEqual(reponse.status_code, 302)
        fiche.refresh_from_db()
        self.assertEqual(fiche.categorie, "5e")

    def test_le_groupe_rh_ne_valide_pas(self):
        self.client.force_login(self.rh)
        reponse = self.client.post(self.adresse("jed-fiches-poste-valider", self.brouillon))
        self.assertEqual(reponse.status_code, 403)
        self.brouillon.refresh_from_db()
        self.assertEqual(self.brouillon.statut, FichePoste.BROUILLON)

    def test_le_responsable_rh_valide_et_archive(self):
        self.client.force_login(self.responsable_rh)
        self.client.post(self.adresse("jed-fiches-poste-valider", self.brouillon))
        self.brouillon.refresh_from_db()
        self.assertEqual(self.brouillon.statut, FichePoste.VALIDEE)
        self.assertEqual(self.brouillon.validee_par, self.responsable_rh)
        self.client.post(self.adresse("jed-fiches-poste-archiver", self.brouillon))
        self.brouillon.refresh_from_db()
        self.assertEqual(self.brouillon.statut, FichePoste.ARCHIVEE)

    def test_une_fiche_validee_ne_se_modifie_pas_directement(self):
        self.client.force_login(self.rh)
        reponse = self.client.post(
            self.adresse("jed-fiches-poste-modifier", self.fiche_gardien),
            {"intitule": "Gardien", "mission": "<p>Autre.</p>"},
        )
        self.assertEqual(reponse.status_code, 302)
        self.fiche_gardien.refresh_from_db()
        self.assertEqual(self.fiche_gardien.mission, "<p>Mission fictive.</p>")
        # « Nouvelle version » crée le brouillon de révision.
        self.client.post(self.adresse("jed-fiches-poste-reviser", self.fiche_gardien))
        revision = FichePoste.objects.get(version_precedente=self.fiche_gardien)
        self.assertEqual((revision.statut, revision.version), (FichePoste.BROUILLON, 2))

    def test_le_formulaire_refuse_un_poste_deja_couvert(self):
        self.client.force_login(self.rh)
        reponse = self.client.post(
            reverse("jed-fiches-poste-creer"),
            {"intitule": "Comptable bis", "postes": [self.postes["comptable"].pk]},
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertFalse(FichePoste.objects.filter(intitule="Comptable bis").exists())

    def test_le_texte_riche_saisi_est_nettoye(self):
        self.client.force_login(self.rh)
        self.client.post(
            reverse("jed-fiches-poste-creer"),
            {"intitule": "Chauffeur", "taches": '<ul><li>Conduire</li></ul><iframe src="x"></iframe>'},
        )
        fiche = FichePoste.objects.get(intitule="Chauffeur")
        self.assertNotIn("iframe", fiche.taches)
        self.assertIn("<li>Conduire</li>", fiche.taches)

    def test_l_agent_exporte_le_pdf_de_sa_propre_fiche(self):
        self.client.force_login(self.gardien.employee_user_id)
        reponse = self.client.get(self.adresse("jed-fiches-poste-pdf", self.fiche_gardien))
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "application/pdf")

    def test_un_responsable_ne_voit_que_les_agents_de_son_equipe(self):
        # Un second gardien du même poste, hors de l'équipe du chef.
        from jed_fiches_poste.tests.outils import creer_employe as creer

        creer("Horsequipe", self.postes["gardien_atelier"])
        self.client.force_login(self.chef.employee_user_id)
        agents = self.client.get(self.adresse("jed-fiches-poste-detail", self.fiche_gardien)).context["agents"]
        self.assertEqual(list(agents), [self.gardien])
        # L'agent, lui, ne reçoit aucune liste.
        self.client.force_login(self.gardien.employee_user_id)
        reponse = self.client.get(self.adresse("jed-fiches-poste-detail", self.fiche_gardien))
        self.assertIsNone(reponse.context["agents"])
        # Les RH voient les deux.
        self.client.force_login(self.rh)
        reponse = self.client.get(self.adresse("jed-fiches-poste-detail", self.fiche_gardien))
        self.assertEqual(reponse.context["agents"].count(), 2)

    def test_le_texte_integral_n_est_pas_modifiable_par_le_formulaire(self):
        self.brouillon.contenu_integral = "<p>Texte importé.</p>"
        self.brouillon.save()
        self.client.force_login(self.rh)
        self.client.post(
            self.adresse("jed-fiches-poste-modifier", self.brouillon),
            {"intitule": "Gardien de bureau", "contenu_integral": "<p>Réécrit.</p>"},
        )
        self.brouillon.refresh_from_db()
        self.assertEqual(self.brouillon.contenu_integral, "<p>Texte importé.</p>")

    def test_un_visiteur_non_connecte_est_renvoye_a_la_connexion(self):
        reponse = self.client.get(reverse("jed-fiches-poste-liste"))
        self.assertEqual(reponse.status_code, 302)
