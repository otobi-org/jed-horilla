"""Contrôles purs de l'import complet du personnel (plan : docs/lots/L2/plan-import-personnel.md)."""

import copy
import tempfile
from datetime import date, timedelta
from pathlib import Path

from django.test import SimpleTestCase

from jed_reprise import personnel
from jed_reprise.complements import CategorieRef
from jed_reprise.tests import cas_reference

AUJOURD_HUI = date(2027, 1, 15)


def refs():
    return personnel.ReferencesPersonnel(
        postes={"Direction": {"Directrice", "Assistante de direction"},
                "Programmes": {"Chargé de programme", "Animateur"}},
        types_emploi={"Permanent", "Vacataire", "Stagiaire"},
        types_contrat={"cdi": ("CDI", False), "contrat à durée indéterminée": ("CDI", False),
                       "cdd": ("CDD", True), "stage": ("STAGE", False)},
        types_piece={"cni": "CNI", "passeport": "PASSEPORT"},
        categories={"c1": [CategorieRef(pk=1, cadre=False, echelons={"1": 11, "2": 12})],
                    "c5": [CategorieRef(pk=5, cadre=True, echelons={})]},
    )


def contenu():
    return cas_reference.feuilles(AUJOURD_HUI)


def lignes(feuille, contenu_):
    return contenu_[feuille][1]


def ligne_de(feuille, contenu_, badge, rang=0):
    return [l for l in lignes(feuille, contenu_) if l["Matricule"] == badge][rang]


def controler(contenu_):
    return personnel.controler_fichier(
        {f: [dict(l, **{personnel.RANG: i + 2}) for i, l in enumerate(lignes(f, contenu_))] for f in contenu_},
        refs(), AUJOURD_HUI)


def champs(anomalies):
    return {(badge, champ) for badge, champ, _motif in anomalies}


class LectureTests(SimpleTestCase):
    def test_lit_les_trois_feuilles_du_cas_de_reference(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = cas_reference.ecrire_classeur(Path(dossier) / "c.xlsx", contenu())
            lu = personnel.lire_classeur_personnel(chemin)
        self.assertEqual(set(lu), set(personnel.FEUILLES))
        self.assertEqual(len(lu["Agents"]), 5)
        self.assertEqual(len(lu["Contrats"]), 6)
        self.assertEqual(lu["Agents"][0][personnel.RANG], 2)

    def test_en_tetes_du_cas_de_reference_sont_ceux_de_l_outil(self):
        for feuille, (entetes, _l) in contenu().items():
            self.assertEqual(entetes, personnel.FEUILLES[feuille])

    def test_feuille_ou_colonne_absente_refusee(self):
        c = contenu()
        with tempfile.TemporaryDirectory() as dossier:
            sans_feuille = {k: v for k, v in c.items() if k != "Contrats"}
            with self.assertRaisesMessage(ValueError, "Contrats"):
                personnel.lire_classeur_personnel(cas_reference.ecrire_classeur(Path(dossier) / "a.xlsx", sans_feuille))
            entetes, l = c["Agents"]
            renomme = dict(c, Agents=([e if e != "Poste" else "Fonction" for e in entetes], l))
            with self.assertRaisesMessage(ValueError, "Poste"):
                personnel.lire_classeur_personnel(cas_reference.ecrire_classeur(Path(dossier) / "b.xlsx", renomme))

    def test_dates_relatives_resolues(self):
        self.assertEqual(cas_reference.resoudre("J-10", AUJOURD_HUI), "2027-01-05")
        self.assertEqual(cas_reference.resoudre("1975-04-12", AUJOURD_HUI), "1975-04-12")


class CasDeReferenceTests(SimpleTestCase):
    def test_fichier_de_reference_sans_anomalie(self):
        plan, anomalies, signalements = controler(contenu())
        self.assertEqual(anomalies, [])
        self.assertEqual(set(plan), {"T-S01", "T-S03", "T-S07", "T-S12", "T-S13"})

    def test_valeurs_normalisees(self):
        plan, _a, _s = controler(contenu())
        alpha = plan["T-S01"]
        self.assertEqual(alpha.agent["genre"], "female")
        self.assertEqual(alpha.agent["courriel"], "t-s01@exemple.test")
        self.assertEqual(alpha.agent["situation"], "married")
        self.assertEqual(alpha.agent["responsable"], None)
        self.assertEqual(alpha.agent["date_entree"], AUJOURD_HUI - timedelta(days=3650))
        self.assertEqual(alpha.agent["banque"]["account_number"], "SN-TEST-0001")
        self.assertEqual(alpha.dossier["ipres"], "IP-S01")
        self.assertEqual(alpha.dossier["classification"], {"categorie": 5, "echelon": None})
        self.assertEqual(alpha.dossier["conjoint_sans_revenu"], False)
        self.assertEqual(alpha.dossier["justificatifs_le"], AUJOURD_HUI - timedelta(days=30))
        # Fichier qui fait foi : une case vide donne une valeur vide, pas une absence.
        self.assertEqual(plan["T-S03"].agent["banque"], None)
        self.assertEqual(plan["T-S07"].dossier["ipres"], None)
        self.assertEqual(plan["T-S07"].agent["adresse"], "")

    def test_enfants_a_charge_lus_mais_en_attente(self):
        plan, _a, signalements = controler(contenu())
        self.assertNotIn("enfants_a_charge", plan["T-S01"].dossier)
        self.assertIn(("T-S01", "enfants_a_charge"), champs(signalements))

    def test_contrats_tries_et_en_attente(self):
        plan, _a, signalements = controler(contenu())
        charlie = plan["T-S03"].contrats
        self.assertEqual([c["debut"] for c in charlie],
                         [AUJOURD_HUI - timedelta(days=540), AUJOURD_HUI - timedelta(days=180)])
        self.assertEqual(charlie[0]["type"], "CDD")
        self.assertEqual(plan["T-S07"].contrats, [])
        self.assertEqual(plan["T-S07"].en_attente, 1)
        self.assertIn(("T-S07", "contrats"), champs(signalements))

    def test_responsable_vide_signale_sans_bloquer(self):
        _p, anomalies, signalements = controler(contenu())
        self.assertIn(("T-S01", "responsable"), champs(signalements))


class AnomaliesTests(SimpleTestCase):
    def modifier(self, feuille, badge, rang=0, **valeurs):
        c = copy.deepcopy(contenu())
        ligne_de(feuille, c, badge, rang).update(valeurs)
        return c

    def anomalies(self, c):
        return champs(controler(c)[1])

    def test_s16_fichier_fautif_une_anomalie_par_defaut_sans_valeur(self):
        c = copy.deepcopy(contenu())
        lignes("Agents", c).append(dict(ligne_de("Agents", c, "T-S03")))
        ligne_de("Agents", c, "T-S01")["Date de naissance"] = "32/13/1975"
        ligne_de("Agents", c, "T-S12")["Responsable (matricule)"] = "T-INCONNU"
        ligne_de("Contrats", c, "T-S03", 1)["Fin"] = ""
        plan, anomalies, _s = controler(c)
        self.assertTrue({("T-S03", "matricule"), ("T-S01", "date_naissance"), ("T-S12", "responsable"),
                         ("T-S03", "contrats")} <= champs(anomalies))
        for _b, _c, motif in anomalies:
            for valeur in ("32/13/1975", "T-INCONNU", "Charlie"):
                self.assertNotIn(valeur, motif)

    def test_colonnes_obligatoires(self):
        for colonne, champ in (("Prénom", "prenom"), ("Courriel professionnel", "courriel"),
                               ("Date d'entrée", "date_entree"), ("Poste", "poste"),
                               ("Situation matrimoniale", "situation"), ("Type d'emploi", "type_emploi")):
            self.assertIn(("T-S03", champ), self.anomalies(self.modifier("Agents", "T-S03", **{colonne: ""})))

    def test_valeurs_hors_liste(self):
        self.assertIn(("T-S03", "genre"), self.anomalies(self.modifier("Agents", "T-S03", Genre="H")))
        self.assertIn(("T-S03", "poste"), self.anomalies(self.modifier("Agents", "T-S03", Poste="Directrice")))
        self.assertIn(("T-S03", "type_emploi"),
                      self.anomalies(self.modifier("Agents", "T-S03", **{"Type d'emploi": "Intérimaire"})))
        self.assertIn(("T-S03", "courriel"),
                      self.anomalies(self.modifier("Agents", "T-S03", **{"Courriel professionnel": "pas-un-courriel"})))
        self.assertIn(("T-S03", "contrats"),
                      self.anomalies(self.modifier("Contrats", "T-S03", **{"Type de contrat": "Intérim"})))

    def test_doublons_entre_agents(self):
        courriel = self.modifier("Agents", "T-S03", **{"Courriel professionnel": "T-S01@exemple.test"})
        self.assertIn(("T-S03", "courriel"), self.anomalies(courriel))
        ipres = self.modifier("Dossier JED", "T-S03", **{"N° IPRES": "ip-s01"})
        self.assertIn(("T-S03", "ipres"), self.anomalies(ipres))

    def test_matricule_des_autres_feuilles_doit_etre_dans_agents(self):
        c = copy.deepcopy(contenu())
        lignes("Contrats", c).append(dict(ligne_de("Contrats", c, "T-S01"), Matricule="T-S99"))
        self.assertIn(("T-S99", "matricule"), self.anomalies(c))

    def test_agent_sans_dossier_ou_sans_contrat(self):
        c = copy.deepcopy(contenu())
        c["Dossier JED"] = (c["Dossier JED"][0], [l for l in lignes("Dossier JED", c) if l["Matricule"] != "T-S12"])
        c["Contrats"] = (c["Contrats"][0], [l for l in lignes("Contrats", c) if l["Matricule"] != "T-S13"])
        anomalies = self.anomalies(c)
        self.assertIn(("T-S12", "dossier"), anomalies)
        self.assertIn(("T-S13", "contrats"), anomalies)

    def test_responsable_hors_fichier_lui_meme_ou_cycle(self):
        self.assertIn(("T-S03", "responsable"),
                      self.anomalies(self.modifier("Agents", "T-S03", **{"Responsable (matricule)": "T-S03"})))
        cycle = self.modifier("Agents", "T-S01", **{"Responsable (matricule)": "T-S03"})
        self.assertIn(("T-S01", "responsable"), self.anomalies(cycle))

    def test_contrats_incoherents(self):
        jour = lambda n: (AUJOURD_HUI + timedelta(days=n)).isoformat()  # noqa: E731
        cas = [
            ("fin avant le début", "T-S12", self.modifier("Contrats", "T-S12", Fin=jour(-900))),
            ("CDI avec fin", "T-S12", self.modifier("Contrats", "T-S12", Fin=jour(9))),
            ("essai hors contrat", "T-S12",
             self.modifier("Contrats", "T-S12", **{"Fin de la période d'essai": jour(-801)})),
            ("chevauchement", "T-S03", self.modifier("Contrats", "T-S03", 1, Début=jour(-200))),
            ("dépôt dans le futur", "T-S13",
             self.modifier("Contrats", "T-S13", **{"Déposé à l'inspection le": jour(3)})),
            ("début absent", "T-S13", self.modifier("Contrats", "T-S13", Début="")),
        ]
        for nom, badge, c in cas:
            with self.subTest(nom):
                self.assertIn((badge, "contrats"), self.anomalies(c))

    def test_contrat_anterieur_sans_fin(self):
        # Un CDI sans fin suivi d'un CDD : la règle « contrat antérieur sans fin », pas « CDD sans fin ».
        jour = lambda n: (AUJOURD_HUI + timedelta(days=n)).isoformat()  # noqa: E731
        c = copy.deepcopy(contenu())
        lignes("Contrats", c).append({"Matricule": "T-S12", "Type de contrat": "CDD", "Début": jour(-100),
                                      "Fin": jour(100)})
        anomalies = controler(c)[1]
        self.assertIn(("T-S12", "contrats", "ligne 6 : contrat antérieur sans fin"), anomalies)


    def test_signalements_non_bloquants(self):
        c = self.modifier("Agents", "T-S13", **{"Date d'entrée": (AUJOURD_HUI - timedelta(days=500)).isoformat()})
        plan, anomalies, signalements = controler(c)
        self.assertEqual(anomalies, [])
        self.assertIn(("T-S13", "date_entree"), champs(signalements))


class RelectureTests(SimpleTestCase):
    """Points de la relecture du 1er janvier 2027."""

    def test_matricule_de_forme_invalide_refuse_par_sa_ligne(self):
        for feuille in ("Agents", "Dossier JED", "Contrats"):
            with self.subTest(feuille):
                c = copy.deepcopy(contenu())
                rang = [l["Matricule"] for l in lignes(feuille, c)].index("T-S13") + 2
                ligne_de(feuille, c, "T-S13")["Matricule"] = "Nom Décalé"
                plan, anomalies, signalements = controler(c)
                self.assertNotIn("Nom Décalé", plan)
                self.assertIn((f"{feuille} ligne {rang}", "matricule"), champs(anomalies))
                for badge, _champ, motif in anomalies + signalements:
                    self.assertNotIn("Nom Décalé", badge + motif)

    def test_age_minimum_a_la_date_d_entree(self):
        c = copy.deepcopy(contenu())
        ligne_de("Agents", c, "T-S03")["Date d'entrée"] = "1995-01-01"  # né en 1990
        self.assertIn(("T-S03", "date_entree"), champs(controler(c)[1]))

    def test_dernier_contrat_futur_accepte_et_signale(self):
        jour = lambda n: (AUJOURD_HUI + timedelta(days=n)).isoformat()  # noqa: E731
        c = copy.deepcopy(contenu())
        ligne_de("Contrats", c, "T-S03", 1).update({"Début": jour(30), "Fin": jour(300),
                                                     "Déposé à l'inspection le": ""})
        ligne_de("Contrats", c, "T-S03", 0)["Fin"] = jour(29)
        plan, anomalies, signalements = controler(c)
        self.assertEqual(anomalies, [])
        self.assertIn(("T-S03", "contrats"), champs(signalements))
        self.assertTrue(any("futur" in m for b, _c, m in signalements if b == "T-S03"))
