"""Import du document « Éthique et discipline » : politiques, types de sanction, FAQ.

Les cas viennent du document lui-même (data/referentiels/ethique-discipline-horilla.md),
qui ne contient aucune donnée personnelle.
"""

from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from base.models import Company, Department
from employee.models import Actiontype, Policy
from helpdesk.models import FAQ, FAQCategory
from jed_politiques import contenu
from jed_politiques.models import ElementImporte

SOURCE = Path(settings.BASE_DIR) / "data" / "referentiels" / "ethique-discipline-horilla.md"


def importer(*options):
    sortie = StringIO()
    call_command("jed_politiques_import", "--source", str(SOURCE), *options, stdout=sortie)
    return sortie.getvalue()


def politiques():
    return Policy.objects.entire() if hasattr(Policy.objects, "entire") else Policy.objects.all()


def politique(code):
    return politiques().get(pk=ElementImporte.objects.get(code=code).objet_id)


class LectureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.document = contenu.lire_document(SOURCE.read_text(encoding="utf-8"))

    def test_dix_politiques_cinq_types_vingt_deux_questions(self):
        self.assertEqual([p.code for p in self.document.politiques], [f"P{n}" for n in range(1, 11)])
        self.assertEqual(len(self.document.types), 5)
        self.assertEqual(len(self.document.questions) + len(self.document.questions_ecartees), 22)

    def test_les_titres_tiennent_dans_cinquante_caracteres(self):
        for lue in self.document.politiques:
            self.assertLessEqual(len(lue.titre), 50, lue.titre)
        titres = {p.code: p.titre for p in self.document.politiques}
        self.assertEqual(titres["P1"], "P1 | Charte d'éthique de l'ONG JED")
        self.assertEqual(titres["P5"], "P5 | Intégrité et relations avec les partenaires")

    def test_un_titre_trop_long_sans_titre_court_est_refuse(self):
        texte = SOURCE.read_text(encoding="utf-8").replace(
            "| P5 | P5 \\| Intégrité et relations avec les partenaires |\n", ""
        )
        with self.assertRaises(contenu.DocumentIncoherent):
            contenu.lire_document(texte)

    def test_les_propositions_ne_sont_pas_dans_le_texte_des_politiques(self):
        for lue in self.document.politiques:
            self.assertNotIn("Proposition", lue.html, lue.code)
            self.assertNotIn("À trancher", lue.html, lue.code)
            self.assertNotIn("Pièce", lue.html, lue.code)
        p10 = next(p for p in self.document.politiques if p.code == "P10")
        self.assertIn("<td>Le N+1 et/ou les RH</td>", p10.html)
        self.assertNotIn("Directeur exécutif pour une mise à pied", p10.html)

    def test_ce_qui_est_ecarte_est_liste(self):
        ecartes = "\n".join(self.document.ecartes)
        self.assertIn("P9", ecartes)
        self.assertIn("P10", ecartes)
        self.assertIn("FAQ-05", ecartes)
        self.assertIn("FAQ-21", ecartes)

    def test_les_pieces_jointes_sont_signalees_pas_chargees(self):
        self.assertEqual([p.code for p in self.document.politiques if p.pieces_jointes], ["P1", "P9", "P10"])

    def test_le_tableau_de_la_procedure_est_un_tableau(self):
        p10 = next(p for p in self.document.politiques if p.code == "P10")
        self.assertIn("<table>", p10.html)
        self.assertIn("Demande d'explication", p10.html)

    def test_types_de_sanction(self):
        types = [(t.intitule, t.type_horilla, t.blocage) for t in self.document.types]
        self.assertEqual(
            types,
            [
                ("Réprimande", "warning", False),
                ("Avertissement écrit", "warning", False),
                ("Mise à pied de 1 à 3 jours", "suspension", False),
                ("Mise à pied de 4 à 8 jours", "suspension", False),
                ("Licenciement", "dismissal", True),
            ],
        )

    def test_un_marqueur_sous_une_autre_forme_fait_refuser_le_document(self):
        texte = SOURCE.read_text(encoding="utf-8")
        for ajout in ("[Proposition à valider] Règle nouvelle.", "Règle nouvelle [à valider].", "À trancher : le délai."):
            with self.assertRaises(contenu.DocumentIncoherent, msg=ajout):
                contenu.lire_document(texte.replace("[Charte XV]\n", f"[Charte XV]\n\n{ajout}\n", 1))

    def test_une_note_a_trancher_sur_plusieurs_lignes_est_retiree_en_entier(self):
        texte = SOURCE.read_text(encoding="utf-8").replace(
            "le modèle de lettre parle d'un certificat médical à remettre sous 48 heures (section 5).",
            "le modèle de lettre parle d'un certificat médical\n> à remettre sous 48 heures (section 5).",
        )
        p9 = next(p for p in contenu.lire_document(texte).politiques if p.code == "P9")
        self.assertNotIn("48 heures", p9.html)

    def test_le_code_d_un_type_vient_de_son_intitule_pas_de_son_rang(self):
        self.assertEqual(
            [t.code for t in self.document.types],
            [
                "S-REPRIMANDE",
                "S-AVERTISSEMENT-ECRIT",
                "S-MISE-A-PIED-DE-1-A-3-JOURS",
                "S-MISE-A-PIED-DE-4-A-8-JOURS",
                "S-LICENCIEMENT",
            ],
        )

    def test_faq_sans_les_propositions(self):
        codes = [q.code for q in self.document.questions]
        self.assertEqual(len(codes), 21)
        self.assertNotIn("FAQ-21", codes)
        self.assertEqual(self.document.categorie_faq, "Éthique et discipline")
        cadeau = next(q for q in self.document.questions if q.code == "FAQ-05")
        self.assertEqual(cadeau.question, "Un fournisseur m'offre un cadeau. Puis-je l'accepter ?")
        self.assertEqual(
            cadeau.reponse, "La charte demande une vigilance particulière sur les cadeaux et invitations."
        )


class ImportTests(TestCase):
    def setUp(self):
        self.societe = Company.objects.create(
            company="ONG Fictive", address="Rue 1", country="Sénégal", state="Thiès", city="Mboro", zip="00000"
        )

    def test_l_essai_a_blanc_n_ecrit_rien(self):
        rapport = importer("--dry-run")
        self.assertIn("rien n'a été écrit", rapport)
        self.assertEqual(politiques().count(), 0)
        self.assertEqual(Actiontype.objects.count(), 0)
        self.assertEqual(ElementImporte.objects.count(), 0)

    def test_l_import_charge_les_politiques_non_publiees_et_les_types(self):
        rapport = importer()
        self.assertEqual(politiques().count(), 10)
        self.assertFalse(politiques().filter(is_visible_to_all=True).exists())
        for une in politiques():
            self.assertEqual(list(une.company_id.all()), [self.societe])
        self.assertEqual(Actiontype.objects.count(), 5)
        self.assertEqual(list(Actiontype.objects.filter(block_option=True).values_list("title", flat=True)), ["Licenciement"])
        self.assertEqual(FAQ.objects.count(), 0)
        self.assertIn("FAQ : non chargée", rapport)
        self.assertIn("Pièces jointes à charger à la main : P1, P9, P10", rapport)

    def test_rejouer_ne_cree_pas_de_doublon(self):
        importer()
        rapport = importer()
        self.assertEqual(politiques().count(), 10)
        self.assertEqual(Actiontype.objects.count(), 5)
        self.assertIn("Politiques mises à jour : 10", rapport)

    def test_une_politique_modifiee_dans_horilla_n_est_pas_ecrasee(self):
        importer()
        p4 = politique("P4")
        p4.body = "<p>Texte revu par les RH.</p>"
        p4.save()
        rapport = importer()
        self.assertEqual(politique("P4").body, "<p>Texte revu par les RH.</p>")
        self.assertIn("P4", rapport)
        self.assertIn("Politiques protégées (modifiées dans Horilla) : 1", rapport)

    def test_forcer_ecrase_une_politique_modifiee(self):
        importer()
        p4 = politique("P4")
        p4.body = "<p>Texte revu par les RH.</p>"
        p4.save()
        importer("--forcer", "P4")
        self.assertIn("protection des enfants", politique("P4").body)

    def test_forcer_une_reference_inconnue_est_refuse(self):
        with self.assertRaises(CommandError):
            importer("--forcer", "P99")

    def test_une_politique_supprimee_dans_horilla_n_est_pas_recreee(self):
        importer()
        # Par une requête, comme l'écran de Horilla ; Policy.delete() du cœur échoue hors de cet écran.
        politiques().filter(pk=politique("P7").pk).delete()
        rapport = importer()
        self.assertEqual(politiques().count(), 9)
        self.assertIn("supprimée dans Horilla, non recréée : P7", rapport)
        importer("--forcer", "P7")
        self.assertEqual(politiques().count(), 10)

    def test_publier_rend_les_politiques_visibles_et_charge_la_faq(self):
        importer()
        importer("--publier")
        self.assertEqual(politiques().filter(is_visible_to_all=True).count(), 10)
        categorie = FAQCategory.objects.get()
        self.assertEqual(categorie.title, "Éthique et discipline")
        self.assertEqual(categorie.company_id, self.societe)
        self.assertEqual(FAQ.objects.count(), 21)
        self.assertFalse(FAQ.objects.filter(answer__contains="Proposition").exists())
        self.assertFalse(FAQ.objects.filter(question="Puis-je contester une sanction ?").exists())
        self.assertEqual(set(FAQ.objects.values_list("company_id", flat=True)), {self.societe.pk})

    def test_rejouer_sans_publier_ne_depublie_pas(self):
        importer("--publier")
        importer()
        self.assertEqual(politiques().filter(is_visible_to_all=True).count(), 10)
        self.assertEqual(FAQ.objects.count(), 21)

    def test_un_type_cree_a_la_main_avec_le_meme_intitule_n_est_ni_double_ni_modifie(self):
        Actiontype.objects.create(title="Licenciement", action_type="dismissal", block_option=False)
        rapport = importer()
        self.assertEqual(Actiontype.objects.filter(title="Licenciement").count(), 1)
        self.assertFalse(Actiontype.objects.get(title="Licenciement").block_option)
        self.assertIn("Type existant, non modifié : Licenciement", rapport)

    def test_un_type_modifie_dans_horilla_n_est_pas_ecrase(self):
        importer()
        Actiontype.objects.filter(title="Licenciement").update(block_option=False)
        importer()
        self.assertFalse(Actiontype.objects.get(title="Licenciement").block_option)

    def test_plusieurs_societes_sans_precision_est_refuse(self):
        Company.objects.create(
            company="Autre", address="Rue 2", country="Sénégal", state="Dakar", city="Dakar", zip="00001"
        )
        with self.assertRaises(CommandError):
            importer()

    def test_publier_ne_publie_pas_une_politique_modifiee_dans_horilla(self):
        importer()
        p4 = politique("P4")
        p4.body = "<p>Texte revu par les RH.</p>"
        p4.save()
        rapport = importer("--publier")
        self.assertFalse(politique("P4").is_visible_to_all)
        self.assertEqual(politiques().filter(is_visible_to_all=True).count(), 9)
        self.assertIn("Politique modifiée dans Horilla, non publiée : P4", rapport)

    def test_publier_ne_touche_pas_une_politique_ciblee_par_les_rh(self):
        importer()
        politique("P6").department.add(Department.objects.create(department="Bureau fictif"))
        rapport = importer("--publier")
        self.assertFalse(politique("P6").is_visible_to_all)
        self.assertIn("Politique ciblée dans Horilla, non publiée : P6", rapport)

    def test_publier_rappelle_les_passages_laisses_de_cote(self):
        self.assertIn("Attention : le document contient encore", importer("--publier"))

    def test_publier_a_blanc_n_ecrit_rien(self):
        importer()
        importer("--publier", "--dry-run")
        self.assertFalse(politiques().filter(is_visible_to_all=True).exists())
        self.assertEqual(FAQ.objects.count(), 0)

    def test_une_politique_homonyme_creee_a_la_main_n_est_ni_doublee_ni_publiee(self):
        Policy.objects.create(title="P8 | Signalement", body="<p>Saisie à la main.</p>", is_visible_to_all=False)
        rapport = importer("--publier", "--forcer", "P8")
        self.assertEqual(politiques().filter(title="P8 | Signalement").count(), 1)
        self.assertFalse(politiques().get(title="P8 | Signalement").is_visible_to_all)
        self.assertIn("--forcer n'agit pas sur une ligne créée à la main : P8", rapport)

    def test_rejouer_la_faq_ne_cree_pas_de_doublon_et_protege_une_reponse_modifiee(self):
        importer("--publier")
        FAQ.objects.filter(question="Où trouver la charte ?").update(answer="Réponse revue par les RH.")
        rapport = importer("--publier")
        self.assertEqual(FAQ.objects.count(), 21)
        self.assertEqual(FAQ.objects.get(question="Où trouver la charte ?").answer, "Réponse revue par les RH.")
        self.assertIn("Questions de la FAQ protégées (modifiées dans Horilla) : 1", rapport)

    def test_forcer_retablit_un_type_modifie(self):
        importer()
        Actiontype.objects.filter(title="Licenciement").update(block_option=False)
        importer("--forcer", "s-licenciement")
        self.assertTrue(Actiontype.objects.get(title="Licenciement").block_option)

    def test_la_societe_peut_etre_nommee(self):
        Company.objects.create(
            company="Autre", address="Rue 2", country="Sénégal", state="Dakar", city="Dakar", zip="00001"
        )
        importer("--societe", "ONG Fictive")
        self.assertEqual(list(politique("P1").company_id.all()), [self.societe])
