"""Import des colonnes du dossier JED par jed_reprise_complements, sur des agents fictifs."""

import openpyxl
from django.core.management.base import CommandError

from jed_reprise.complements import COLONNES_SOCLE
from jed_reprise.tests.test_complements_commande import PreparationComplements
from jed_socle import regles
from jed_socle.models import Categorie, Convention, DossierSocle, Echelon, TypePiece


class ImportDossierJedTests(PreparationComplements):
    def setUp(self):
        super().setUp()
        self.cni = TypePiece.objects.create(code="CNI", libelle="Carte nationale d'identité")
        TypePiece.objects.create(code="PASSEPORT", libelle="Passeport")
        self.modele()

    def dossier_jed(self, badge):
        return DossierSocle.objects.filter(employe_id=self.agent(badge).pk).first()

    def convention(self):
        convention = Convention.objects.create(code="CF", libelle="Convention fictive")
        self.c1 = Categorie.objects.create(convention=convention, code="C1", libelle="Catégorie un")
        self.c5 = Categorie.objects.create(convention=convention, code="C5", libelle="Catégorie cinq", cadre=True)
        self.e2 = Echelon.objects.create(categorie=self.c1, code="2", libelle="Échelon deux")

    def test_colonnes_du_classeur_inchangees(self):
        entetes = [c.value for c in openpyxl.load_workbook(self.classeur)["Agents"][1]]
        for colonne in COLONNES_SOCLE.values():
            self.assertIn(colonne, entetes)
        self.assertIn("Remarques des RH", entetes)
        self.assertEqual(entetes[-1], "Remarques des RH")

    def test_cree_le_dossier_et_complete(self):
        self.remplir({"T-P-002": {"matricule_registre": "R-1", "ipres": "ip 1", "css": "cs 1", "type_piece": "cni",
                                  "numero_piece": "N-1", "nationalite": "Fictive", "situation": "Marié(e)"}})
        sortie = self.importer()
        dossier = self.dossier_jed("T-P-002")
        self.assertEqual(
            (dossier.matricule_registre, dossier.numero_ipres, dossier.numero_css, dossier.type_piece_id,
             dossier.numero_piece, dossier.nationalite, dossier.situation),
            ("R-1", "IP1", "CS1", self.cni.pk, "N-1", "Fictive", regles.MARIE))
        self.assertEqual(self.agent("T-P-002").marital_status, "married")
        self.assertEqual(dossier.enfants_a_charge, 0)
        self.assertIn("ipres : 1 complété(s)", sortie)
        self.assertIsNone(self.dossier_jed("T-P-001"))
        for valeur in ("R-1", "IP1", "N-1", "Fictive"):
            self.assertNotIn(valeur, sortie)
        self.sans_nom(sortie)

    def test_nombre_d_enfants_ne_touche_pas_au_dossier(self):
        self.remplir({"T-P-002": {"enfants": "3"}})
        self.importer()
        self.assertEqual(self.agent("T-P-002").children, 3)
        self.assertIsNone(self.dossier_jed("T-P-002"))

    def test_ecart_non_ecrase_puis_remplacer(self):
        DossierSocle.objects.create(employe=self.agent("T-P-002"), numero_ipres="IP-A")
        self.remplir({"T-P-002": {"ipres": "IP-B"}})
        sortie = self.importer()
        self.assertEqual(self.dossier_jed("T-P-002").numero_ipres, "IP-A")
        self.assertIn("T-P-002 ipres", sortie)
        self.importer("--remplacer", "ipres")
        self.assertEqual(self.dossier_jed("T-P-002").numero_ipres, "IP-B")

    def test_meme_numero_ecrit_autrement_inchange(self):
        DossierSocle.objects.create(employe=self.agent("T-P-002"), numero_ipres="IP12")
        self.remplir({"T-P-002": {"ipres": "ip 12"}})
        self.assertIn("ipres : 0 complété(s), 1 inchangé(s), 0 écart(s)", self.importer())

    def test_numeros_uniques_contre_la_base_et_dans_le_fichier(self):
        DossierSocle.objects.create(employe=self.agent("T-P-001"), numero_css="CS9", matricule_registre="R-9")
        self.remplir({"T-P-002": {"css": "cs 9", "matricule_registre": "R-9"},
                      "T-P-003": {"ipres": "IP5"}, "T-V-001": {"ipres": "ip5"}})
        with self.assertRaises(CommandError) as erreur:
            self.importer()
        message = str(erreur.exception)
        self.assertIn("T-P-002 css", message)
        self.assertIn("T-P-002 matricule_registre", message)
        self.assertIn("ipres", message)
        self.assertNotIn("CS9", message)
        self.assertFalse(DossierSocle.objects.exclude(employe_id=self.agent("T-P-001").pk).exists())

    def test_celibataire_par_defaut_complete_veuf_non_ecrase(self):
        DossierSocle.objects.create(employe=self.agent("T-P-002"))  # célibataire par défaut
        DossierSocle.objects.create(employe=self.agent("T-P-003"), situation=regles.VEUF)
        self.remplir({"T-P-002": {"situation": "Divorcé(e)"}, "T-P-003": {"situation": "Divorcé(e)"}})
        sortie = self.importer()
        self.assertEqual(self.dossier_jed("T-P-002").situation, regles.DIVORCE)
        self.assertEqual(self.dossier_jed("T-P-003").situation, regles.VEUF)
        self.assertIn("T-P-003 situation_jed", sortie)

    def test_classification_table_vide_bloque_sauf_champs(self):
        self.remplir({"T-P-002": {"categorie": "C1", "ipres": "IP7"}})
        with self.assertRaises(CommandError):
            self.importer()
        self.assertIsNone(self.dossier_jed("T-P-002"))
        self.importer("--champs", "ipres")
        self.assertEqual(self.dossier_jed("T-P-002").numero_ipres, "IP7")
        self.assertIsNone(self.dossier_jed("T-P-002").categorie_id)

    def test_classification_importee_et_controle_cadre(self):
        self.convention()
        self.remplir({"T-P-002": {"categorie": "c1", "echelon": "2", "cadre": "non"},
                      "T-P-003": {"categorie": "Catégorie cinq", "cadre": "oui"}})
        self.importer()
        self.assertEqual((self.dossier_jed("T-P-002").categorie_id, self.dossier_jed("T-P-002").echelon_id),
                         (self.c1.pk, self.e2.pk))
        self.assertEqual(self.dossier_jed("T-P-003").categorie_id, self.c5.pk)
        self.remplir({"T-V-001": {"categorie": "C1", "cadre": "oui"}})
        with self.assertRaises(CommandError) as erreur:
            self.importer()
        self.assertIn("T-V-001 classification", str(erreur.exception))

    def test_echelon_ajoute_a_la_meme_categorie(self):
        self.convention()
        DossierSocle.objects.create(employe=self.agent("T-P-002"), categorie=self.c1)
        self.remplir({"T-P-002": {"categorie": "C1", "echelon": "2"}})
        self.assertIn("classification : 1 complété(s)", self.importer())
        self.assertEqual(self.dossier_jed("T-P-002").echelon_id, self.e2.pk)

    def test_piece_existante_differente_est_un_ecart(self):
        DossierSocle.objects.create(employe=self.agent("T-P-002"), type_piece=self.cni, numero_piece="N-1")
        self.remplir({"T-P-002": {"type_piece": "Passeport", "numero_piece": "P-1"}})
        sortie = self.importer()
        self.assertIn("T-P-002 piece", sortie)
        self.assertEqual(self.dossier_jed("T-P-002").numero_piece, "N-1")

    def test_essai_a_blanc_ne_cree_aucun_dossier(self):
        self.remplir({"T-P-002": {"ipres": "IP1"}})
        sortie = self.importer("--simuler")
        self.assertIn("ipres : 1 complété(s)", sortie)
        self.assertFalse(DossierSocle.objects.exists())

    def test_reimport_du_modele_pre_rempli_tout_inchange(self):
        self.convention()
        DossierSocle.objects.create(employe=self.agent("T-P-002"), numero_ipres="IP1", numero_css="CS1",
                                    matricule_registre="R-1", type_piece=self.cni, numero_piece="N-1",
                                    nationalite="Fictive", categorie=self.c1, echelon=self.e2,
                                    situation=regles.MARIE)
        self.modele()
        sortie = self.importer()
        for champ in ("matricule_registre", "ipres", "css", "piece", "nationalite", "classification",
                      "situation_jed"):
            self.assertIn(f"{champ} : 0 complété(s), 1 inchangé(s), 0 écart(s)", sortie)

    # --- relecture du 1er janvier 2027 ------------------------------------------

    def test_champs_non_retenus_signales_sans_bloquer(self):
        self.remplir({"T-P-002": {"ipres": "IP3", "date_entree": "pas une date", "responsable": "T-P-002"}})
        sortie = self.importer("--champs", "ipres")
        self.assertEqual(self.dossier_jed("T-P-002").numero_ipres, "IP3")
        self.assertIn("Anomalies : 0", sortie)
        self.assertIn("Anomalies non bloquantes (champ non retenu) : 2", sortie)
        self.assertIn("T-P-002 date_entree", sortie)
        self.assertIn("T-P-002 responsable", sortie)
        self.assertNotIn("pas une date", sortie)

    def test_reference_desactivee_non_pre_remplie(self):
        self.convention()
        DossierSocle.objects.create(employe=self.agent("T-P-002"), categorie=self.c1, type_piece=self.cni,
                                    numero_piece="N-1")
        Categorie.objects.filter(pk=self.c1.pk).update(actif=False)
        TypePiece.objects.filter(pk=self.cni.pk).update(actif=False)
        self.modele()
        sortie = self.importer()
        self.assertIn("Anomalies : 0", sortie)
        dossier = self.dossier_jed("T-P-002")
        self.assertEqual((dossier.categorie_id, dossier.type_piece_id), (self.c1.pk, self.cni.pk))

    def test_piece_incomplete_en_base_est_completee(self):
        DossierSocle.objects.create(employe=self.agent("T-P-002"), type_piece=self.cni)
        self.remplir({"T-P-002": {"type_piece": "CNI", "numero_piece": "N-5"}})
        self.assertIn("piece : 1 complété(s)", self.importer())
        self.assertEqual(self.dossier_jed("T-P-002").numero_piece, "N-5")

    def test_refus_du_dossier_dit_comme_tel(self):
        from unittest import mock

        from django.core.exceptions import ValidationError

        self.remplir({"T-P-002": {"ipres": "IP4"}})
        with mock.patch.object(DossierSocle, "full_clean", side_effect=ValidationError({"numero_ipres": "x"})):
            sortie = self.importer("--simuler")
        self.assertIn("T-P-002 enregistrement : dossier JED refusé à l'enregistrement (champs : numero_ipres)",
                      sortie)

    def test_piece_a_moitie_saisie_classeur_renvoye_tel_quel(self):
        DossierSocle.objects.create(employe=self.agent("T-P-002"), type_piece=self.cni)
        self.modele()
        self.assertIn("Anomalies : 0", self.importer())
        self.assertEqual(self.dossier_jed("T-P-002").numero_piece, "")

    def test_piece_incomplete_en_base_discordante_est_un_ecart(self):
        DossierSocle.objects.create(employe=self.agent("T-P-002"), type_piece=self.cni)
        DossierSocle.objects.create(employe=self.agent("T-P-003"), numero_piece="N6")
        self.remplir({"T-P-002": {"type_piece": "PASSEPORT", "numero_piece": "N5"},
                      "T-P-003": {"type_piece": "CNI", "numero_piece": "N5"}})
        sortie = self.importer()
        self.assertIn("T-P-002 piece", sortie)
        self.assertIn("T-P-003 piece", sortie)
        self.assertEqual(self.dossier_jed("T-P-002").numero_piece, "")
        self.assertEqual(self.dossier_jed("T-P-003").numero_piece, "N6")

    def test_echelon_desactive_non_pre_rempli_classification_intacte(self):
        self.convention()
        DossierSocle.objects.create(employe=self.agent("T-P-002"), categorie=self.c1, echelon=self.e2)
        Echelon.objects.filter(pk=self.e2.pk).update(actif=False)
        self.modele()
        self.assertIn("classification : 0 complété(s), 1 inchangé(s), 0 écart(s)", self.importer())
        self.assertEqual(self.dossier_jed("T-P-002").echelon_id, self.e2.pk)
