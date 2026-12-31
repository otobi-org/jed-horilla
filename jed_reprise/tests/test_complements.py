"""Contrôles du fichier de complétude, sans base : données fictives seulement."""

from datetime import date

from django.test import SimpleTestCase

from jed_reprise.complements import (
    COLONNES,
    References,
    lire_registre_naissances,
    normaliser,
)

AUJOURD_HUI = date(2026, 12, 31)


def references():
    return References(
        actifs={"T-1", "T-2", "T-3"},
        inactifs={"T-9"},
        departement={"T-1": "Direction", "T-2": "Atelier", "T-3": "Atelier"},
        postes={"Direction": {"Directrice"}, "Atelier": {"Formateur", "Chef d'atelier"}},
    )


def ligne(**valeurs):
    entete = {colonne: "" for colonne in COLONNES.values()}
    entete["Matricule"] = valeurs.pop("matricule", "T-2")
    for cle, valeur in valeurs.items():
        entete[COLONNES[cle]] = valeur
    return entete


class NormaliserTests(SimpleTestCase):
    def controle(self, **valeurs):
        return normaliser(ligne(**valeurs), references(), AUJOURD_HUI)

    def test_cases_vides_rien_a_faire(self):
        valeurs, anomalies = self.controle()
        self.assertEqual(valeurs, {})
        self.assertEqual(anomalies, [])

    def test_valeurs_lues_et_converties(self):
        valeurs, anomalies = self.controle(
            date_entree="2015-06-01", responsable="T-1", poste="Formateur",
            date_naissance="12/03/1980", adresse=" Quartier B ", situation="Marié(e)",
            enfants="3", banque="Banque Fictive", agence="Agence A", compte="SN000 0000", code_banque="SN000",
        )
        self.assertEqual(anomalies, [])
        self.assertEqual(valeurs["date_entree"], date(2015, 6, 1))
        self.assertEqual(valeurs["responsable"], "T-1")
        self.assertEqual(valeurs["poste"], "Formateur")
        self.assertEqual(valeurs["date_naissance"], date(1980, 3, 12))
        self.assertEqual(valeurs["adresse"], "Quartier B")
        self.assertEqual(valeurs["situation"], "married")
        self.assertEqual(valeurs["enfants"], 3)
        self.assertEqual(
            valeurs["banque"],
            {"bank_name": "Banque Fictive", "branch": "Agence A", "account_number": "SN000 0000",
             "any_other_code1": "SN000"},
        )

    def test_date_venue_du_tableur(self):
        valeurs, anomalies = self.controle(date_entree=date(2015, 6, 1))
        self.assertEqual((valeurs["date_entree"], anomalies), (date(2015, 6, 1), []))

    def motifs(self, **valeurs):
        return [(champ, motif) for _badge, champ, motif in self.controle(**valeurs)[1]]

    def test_anomalies(self):
        cas = [
            ({"matricule": "T-404"}, ("matricule", "inconnu")),
            ({"matricule": "T-9"}, ("matricule", "agent inactif")),
            ({"date_entree": "2015-13-01"}, ("date_entree", "date illisible")),
            ({"date_entree": "2027-01-02"}, ("date_entree", "date dans le futur")),
            ({"date_entree": "1959-12-31"}, ("date_entree", "date avant 1960")),
            ({"date_naissance": "2015-01-01"}, ("date_naissance", "âge hors de 14 à 80 ans")),
            ({"date_naissance": "1940-01-01"}, ("date_naissance", "âge hors de 14 à 80 ans")),
            ({"date_naissance": "2000-01-01", "date_entree": "2012-01-01"},
             ("date_entree", "moins de 14 ans à la date d'entrée")),
            ({"responsable": "T-404"}, ("responsable", "matricule inconnu")),
            ({"responsable": "T-9"}, ("responsable", "agent inactif")),
            ({"responsable": "T-2"}, ("responsable", "l'agent lui-même")),
            ({"poste": "Directrice"}, ("poste", "poste inconnu dans le département de l'agent")),
            ({"situation": "Pacsé"}, ("situation", "valeur hors liste")),
            ({"enfants": "2,5"}, ("enfants", "nombre entier attendu")),
            ({"enfants": "31"}, ("enfants", "hors de 0 à 30")),
            ({"compte": "SN000"}, ("banque", "numéro de compte sans nom de banque")),
            ({"banque": "Banque Fictive"}, ("banque", "nom de banque sans numéro de compte")),
        ]
        for valeurs, attendu in cas:
            with self.subTest(valeurs=valeurs):
                self.assertIn(attendu, self.motifs(**valeurs))

    def test_une_anomalie_ne_donne_pas_de_valeur(self):
        valeurs, _ = self.controle(enfants="beaucoup", adresse="Quartier B")
        self.assertNotIn("enfants", valeurs)
        self.assertEqual(valeurs["adresse"], "Quartier B")

    def test_les_anomalies_ne_citent_aucune_valeur(self):
        _, anomalies = self.controle(date_entree="31/02/2015", responsable="T-404", situation="Pacsé")
        for badge, champ, motif in anomalies:
            texte = f"{badge} {champ} {motif}"
            for valeur in ("31/02/2015", "T-404", "Pacsé"):
                self.assertNotIn(valeur, texte)


class CorrectionsDeRelectureTests(SimpleTestCase):
    def test_matricule_inconnu_cite_par_son_numero_de_ligne(self):
        _, anomalies = normaliser(ligne(matricule="Alpha TEST 771234567"), references(), AUJOURD_HUI, rang=7)
        self.assertEqual(anomalies, [("ligne 7", "matricule", "inconnu")])

    def test_saisies_qui_faisaient_planter(self):
        cas = [
            ({"enfants": "²"}, ("enfants", "nombre entier attendu")),
            ({"banque": "B" * 51, "compte": "1"}, ("banque", "trop long (50 caractères au plus)")),
            ({"banque": "B", "compte": "1" * 51}, ("banque", "trop long (50 caractères au plus)")),
            ({"adresse": "A" * 201}, ("adresse", "trop long (200 caractères au plus)")),
        ]
        for valeurs, attendu in cas:
            with self.subTest(valeurs=valeurs):
                valeurs_lues, anomalies = normaliser(ligne(**valeurs), references(), AUJOURD_HUI)
                self.assertIn(attendu, [(c, m) for _b, c, m in anomalies])

    def test_registre_sans_colonne_badge(self):
        texte = "## 7. Compléments JED\n\n```csv\nMatricule,Date de naissance\nT-1,1980-03-12\n```\n"
        with self.assertRaises(ValueError):
            lire_registre_naissances(texte)


class RegistreTests(SimpleTestCase):
    def test_dates_de_naissance_de_la_section_7(self):
        texte = (
            "# Fictif\n\n## 7. Compléments JED\n\n```csv\n"
            "Badge ID,Prénom,Nom,Date de naissance,Nationalité\n"
            "T-1,Alpha,TEST,1980-03-12,X\nT-2,Bravo,TEST,,X\n```\n\n## 8. Suite\n"
        )
        self.assertEqual(
            lire_registre_naissances(texte),
            [{"Matricule": "T-1", "Date de naissance": "1980-03-12"},
             {"Matricule": "T-2", "Date de naissance": ""}],
        )
