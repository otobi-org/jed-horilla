from django.test import SimpleTestCase

from jed_reprise.lecture import (
    FichierRepriseInvalide,
    controler_employes,
    controler_roles,
    lire_section,
)
from jed_reprise.tests.donnees_fictives import LIGNES, fichier


class LectureTests(SimpleTestCase):
    def test_lit_les_employes_de_la_section_6(self):
        lignes = lire_section(fichier(), "6")
        self.assertEqual(len(lignes), 5)
        self.assertEqual(lignes[2]["Job Role"], "Soudure")
        self.assertEqual(lignes[2]["Date Joining"], "")

    def test_lit_les_postes_vacants_de_la_section_5(self):
        postes = lire_section(fichier(), "5")
        self.assertEqual([p["Poste"] for p in postes], ["Adjoint de direction", "Magasinier"])

    def test_section_absente(self):
        with self.assertRaises(FichierRepriseInvalide):
            lire_section(fichier(), "9")

    def test_ligne_avec_une_colonne_en_trop(self):
        with self.assertRaises(FichierRepriseInvalide):
            lire_section(fichier(lignes=[LIGNES[0] + ",en trop"]), "6")


class ControleTests(SimpleTestCase):
    def controler(self, lignes):
        return controler_employes(lire_section(fichier(lignes=lignes), "6"), "Société Test")

    def test_fichier_fictif_sans_anomalie(self):
        self.assertEqual(self.controler(LIGNES), [])

    def test_matricule_et_adresse_en_double(self):
        anomalies = self.controler([LIGNES[0], LIGNES[0]])
        self.assertIn(("Matricule en double", "T-P-001"), anomalies)
        self.assertIn(("Adresse électronique en double", "T-P-001"), anomalies)

    def test_responsable_absent_du_fichier(self):
        self.assertEqual(
            self.controler([LIGNES[1]]), [("Responsable absent du fichier", "T-P-002")]
        )

    def test_responsable_homonyme(self):
        homonyme = LIGNES[0].replace("T-P-001", "T-P-009").replace("alpha.test", "autre")
        anomalies = self.controler([LIGNES[0], homonyme, LIGNES[1]])
        self.assertEqual(anomalies, [("Responsable homonyme de plusieurs agents", "T-P-002")])

    def test_longueur_du_poste(self):
        longue = LIGNES[0].replace("Directrice", "D" * 51)
        self.assertEqual(
            self.controler([longue]), [("Job Position de plus de 50 caractères", "T-P-001")]
        )

    def test_genre_et_societe(self):
        fausse = LIGNES[0].replace(",female,", ",femme,").replace("Société Test", "Autre")
        self.assertEqual(
            sorted(a for a, _ in self.controler([fausse])),
            ["Genre inconnu", "Société différente de la société attendue"],
        )

    def test_date_d_entree_illisible(self):
        for valeur in ("2015-13-45", "1er janvier 2010", "31-12-2015"):
            fausse = LIGNES[1].replace("2015-06-01", valeur)
            self.assertEqual(
                self.controler([LIGNES[0], fausse]),
                [("Date d'entrée illisible", "T-P-002")],
            )

    def test_fin_de_contrat_illisible(self):
        fausse = LIGNES[1].replace("2028-12-31", "31-12-2028")
        self.assertEqual(
            self.controler([LIGNES[0], fausse]),
            [("Fin de contrat illisible", "T-P-002")],
        )

    def test_dates_au_format_jour_mois_annee_acceptees(self):
        ligne = LIGNES[1].replace("2015-06-01", "01/06/2015").replace("2028-12-31", "31/12/2028")
        self.assertEqual(self.controler([LIGNES[0], ligne]), [])

    def test_matricule_numerique_refuse(self):
        # Horilla réécrit « 0012 » en « 12 » : l'employé ne serait plus retrouvé.
        for matricule in ("0012", "345", "12.0"):
            numerique = LIGNES[0].replace("T-P-001", matricule)
            self.assertEqual(
                self.controler([numerique]),
                [("Matricule numérique, réécrit par Horilla", matricule)],
            )

    def test_role_sur_poste_present_dans_deux_departements(self):
        autre = LIGNES[4].replace("Atelier,,", "Direction,Formateur,")
        lignes = lire_section(fichier(lignes=LIGNES[:4] + [autre]), "6")
        self.assertEqual(controler_roles(lignes), ["Formateur"])
        self.assertEqual(controler_roles(lire_section(fichier(), "6")), [])
