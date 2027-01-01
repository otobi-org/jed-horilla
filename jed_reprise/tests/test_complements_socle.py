"""Contrôles des colonnes du dossier JED (plan : docs/lots/L2/plan-reprise-socle.md), sans base."""

from datetime import date

from django.test import SimpleTestCase

from jed_reprise.complements import (
    CHAMPS,
    COLONNES,
    COLONNES_SOCLE,
    CategorieRef,
    References,
    normaliser,
)
from jed_socle import regles

AUJOURD_HUI = date(2027, 1, 1)


def references(**autres):
    return References(
        actifs={"T-1", "T-2"},
        inactifs=set(),
        departement={},
        postes={},
        types_piece={"cni": "CNI", "carte nationale d'identité": "CNI", "passeport": "PASSEPORT"},
        categories={
            "c1": [CategorieRef(pk=11, cadre=False, echelons={"1": 111, "2": 112})],
            "c5": [CategorieRef(pk=12, cadre=True, echelons={"a": 121})],
            "c9": [CategorieRef(pk=91, cadre=False, echelons={}), CategorieRef(pk=92, cadre=False, echelons={})],
        },
        categories_libelle={
            "catégorie fictive cadre": [CategorieRef(pk=12, cadre=True, echelons={"a": 121})],
            # Le libellé d'une autre catégorie égale le code « C1 » : le code l'emporte.
            "c1": [CategorieRef(pk=13, cadre=False, echelons={})],
        },
        **autres,
    )


def ligne(**valeurs):
    entete = {colonne: "" for colonne in [*COLONNES.values(), *COLONNES_SOCLE.values()]}
    entete["Matricule"] = valeurs.pop("matricule", "T-2")
    for cle, valeur in valeurs.items():
        entete[COLONNES_SOCLE.get(cle) or COLONNES[cle]] = valeur
    return entete


class ColonnesSocleTests(SimpleTestCase):
    def controle(self, **valeurs):
        return normaliser(ligne(**valeurs), references(), AUJOURD_HUI)

    def champs_en_anomalie(self, **valeurs):
        return [champ for _b, champ, _m in self.controle(**valeurs)[1]]

    def test_champs_du_dossier_dans_la_liste_des_champs(self):
        for champ in ("situation_jed", "matricule_registre", "ipres", "css", "piece", "nationalite",
                      "classification"):
            self.assertIn(champ, CHAMPS)

    def test_cases_vides_rien_a_faire(self):
        self.assertEqual(self.controle(), ({}, []))

    def test_valeurs_lues_et_normalisees(self):
        valeurs, anomalies = self.controle(
            matricule_registre=" R-0042 ", ipres="ip 123 45", css=" cs-9 ", type_piece="cni",
            numero_piece=" 1 234 ", nationalite=" Sénégalaise ", categorie="C1", echelon="2", cadre="Non",
        )
        self.assertEqual(anomalies, [])
        self.assertEqual(valeurs["matricule_registre"], "R-0042")
        self.assertEqual(valeurs["ipres"], "IP12345")
        self.assertEqual(valeurs["css"], "CS-9")
        self.assertEqual(valeurs["piece"], {"type_piece": "CNI", "numero_piece": "1 234"})
        self.assertEqual(valeurs["nationalite"], "Sénégalaise")
        self.assertEqual(valeurs["classification"], {"categorie": 11, "echelon": 112})

    def test_type_de_piece_par_libelle(self):
        valeurs, anomalies = self.controle(type_piece="Carte nationale d'identité", numero_piece="9")
        self.assertEqual((valeurs["piece"]["type_piece"], anomalies), ("CNI", []))

    def test_situation_remplit_horilla_et_le_dossier(self):
        valeurs, anomalies = self.controle(situation="Divorcé(e)")
        self.assertEqual(anomalies, [])
        self.assertEqual(valeurs["situation"], "divorced")
        self.assertEqual(valeurs["situation_jed"], regles.DIVORCE)
        self.assertEqual(self.controle(situation="Célibataire")[0]["situation_jed"], regles.CELIBATAIRE)
        self.assertEqual(self.controle(situation="Marié(e)")[0]["situation_jed"], regles.MARIE)

    def test_situation_hors_liste_une_seule_anomalie(self):
        valeurs, anomalies = self.controle(situation="Veuf")
        self.assertNotIn("situation_jed", valeurs)
        self.assertEqual(len(anomalies), 1)

    def test_nombre_d_enfants_ne_remplit_pas_les_enfants_a_charge(self):
        valeurs, _a = self.controle(enfants="3")
        self.assertEqual(valeurs, {"enfants": 3})

    def test_longueurs(self):
        self.assertEqual(self.champs_en_anomalie(matricule_registre="R" * 31), ["matricule_registre"])
        self.assertEqual(self.champs_en_anomalie(ipres="1" * 31), ["ipres"])
        self.assertEqual(self.champs_en_anomalie(css="1 " * 31), ["css"])
        self.assertEqual(self.champs_en_anomalie(type_piece="CNI", numero_piece="9" * 51), ["piece"])
        self.assertEqual(self.champs_en_anomalie(nationalite="x" * 51), ["nationalite"])
        self.assertEqual(self.champs_en_anomalie(ipres="1" * 30, css="  " + "2" * 30), [])

    def test_piece_incomplete_ou_inconnue(self):
        self.assertEqual(self.champs_en_anomalie(type_piece="CNI"), ["piece"])
        self.assertEqual(self.champs_en_anomalie(numero_piece="123"), ["piece"])
        self.assertEqual(self.champs_en_anomalie(type_piece="Permis", numero_piece="123"), ["piece"])

    def test_classification_refusee(self):
        self.assertEqual(self.champs_en_anomalie(categorie="C7"), ["classification"])  # absente de la table
        self.assertEqual(self.champs_en_anomalie(categorie="C9"), ["classification"])  # ambiguë
        self.assertEqual(self.champs_en_anomalie(echelon="1"), ["classification"])  # sans catégorie
        self.assertEqual(self.champs_en_anomalie(categorie="C1", echelon="A"), ["classification"])
        self.assertEqual(self.champs_en_anomalie(categorie="C1", cadre="peut-être"), ["classification"])
        self.assertEqual(self.champs_en_anomalie(categorie="C1", cadre="oui"), ["classification"])
        self.assertEqual(self.champs_en_anomalie(categorie="catégorie fictive cadre", cadre="NON"),
                         ["classification"])

    def test_classification_acceptee(self):
        valeurs, anomalies = self.controle(categorie="Catégorie fictive cadre", cadre="Oui")
        self.assertEqual((valeurs["classification"], anomalies), ({"categorie": 12, "echelon": None}, []))
        # « Cadre » seul, sans catégorie : pas contrôlé, rien à importer.
        self.assertEqual(self.controle(cadre="oui"), ({}, []))

    def test_le_code_l_emporte_sur_le_libelle(self):
        valeurs, anomalies = self.controle(categorie="C1")
        self.assertEqual((valeurs["classification"]["categorie"], anomalies), (11, []))

    def test_table_des_categories_vide(self):
        refs = references()
        refs.categories, refs.categories_libelle = {}, {}
        _v, anomalies = normaliser(ligne(categorie="C1"), refs, AUJOURD_HUI)
        self.assertEqual([c for _b, c, _m in anomalies], ["classification"])

    def test_anomalies_sans_valeur(self):
        _v, anomalies = self.controle(ipres="SECRET-IPRES-" + "9" * 30, type_piece="Inconnu",
                                      numero_piece="SECRET-PIECE", categorie="SECRET-CAT")
        for _b, _c, motif in anomalies:
            self.assertNotIn("SECRET", motif)
