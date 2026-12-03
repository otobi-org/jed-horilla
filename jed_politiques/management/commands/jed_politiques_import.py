"""
Import du document « Éthique et discipline » dans Horilla.

    python manage.py jed_politiques_import --source data/referentiels/ethique-discipline-horilla.md --dry-run
    python manage.py jed_politiques_import --source data/referentiels/ethique-discipline-horilla.md
    python manage.py jed_politiques_import --source ... --publier

Sans « --publier », le document est un projet : les politiques sont chargées
sans « visible par tous » (dans les écrans de Horilla, seuls les titulaires du
droit de voir les politiques les lisent), les types d'actions disciplinaires sont créés, et la FAQ, qui n'a
pas de brouillon dans Horilla, n'est pas chargée. « --publier » rend visibles
de tous les politiques restées telles que l'import les a écrites, et charge la
FAQ. Une politique modifiée ou ciblée dans Horilla n'est pas publiée par
l'import. L'import ne dépublie jamais.

Limite du cœur de Horilla : son API (/api/v1/employee/policies/) renvoie toutes
les politiques, publiées ou non, à tout utilisateur connecté.

Rejouable : chaque élément est retrouvé par sa trace (ElementImporte).
- Un élément resté tel que l'import l'a écrit est mis à jour.
- Un élément modifié dans Horilla n'est pas écrasé ; un élément supprimé dans
  Horilla n'est pas recréé. « --forcer CODE » (répétable) passe outre.
- Une ligne de même intitulé créée à la main n'est ni doublée ni modifiée.
- Les passages « Proposition » et « À trancher » du document ne sont pas chargés.
- Les pièces jointes ne sont pas chargées : elles se joignent dans Horilla.
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from base.models import Company
from employee.models import Actiontype, Policy
from helpdesk.models import FAQ, FAQCategory
from jed_fiches_poste.models import tout
from jed_politiques import contenu
from jed_politiques.models import ElementImporte, empreinte

LIBELLES = {
    ElementImporte.POLITIQUE: ("Politiques", "Politique", "e"),
    ElementImporte.TYPE: ("Types d'action", "Type", ""),
    ElementImporte.QUESTION: ("Questions de la FAQ", "Question", "e"),
}


class Command(BaseCommand):
    help = "Charge les politiques, les types d'actions disciplinaires et la FAQ du document de référence."

    def add_arguments(self, parser):
        parser.add_argument("--source", required=True, help="Chemin du document Markdown.")
        parser.add_argument("--dry-run", action="store_true", help="Essai à blanc : rien n'est écrit.")
        parser.add_argument(
            "--publier",
            action="store_true",
            help="Document validé : politiques visibles de tous et FAQ chargée.",
        )
        parser.add_argument("--societe", help="Nom de la société (inutile s'il n'y en a qu'une).")
        parser.add_argument(
            "--forcer",
            action="append",
            default=[],
            metavar="CODE",
            help="Écrase ou recrée cet élément (P4, S-LICENCIEMENT, FAQ-03…) même modifié ou supprimé dans Horilla. Répétable.",
        )

    def handle(self, *args, **options):
        try:
            document = contenu.lire_document(Path(options["source"]).read_text(encoding="utf-8"))
        except OSError as erreur:
            raise CommandError(f"Document illisible : {erreur}")
        except contenu.DocumentIncoherent as erreur:
            raise CommandError(f"Document incohérent : {erreur}")

        self.societe = self._societe(options.get("societe"))
        self.forcer = {code.strip().upper() for code in options["forcer"]}
        inconnus = sorted(self.forcer - document.codes())
        if inconnus:
            raise CommandError("--forcer : code absent du document : " + ", ".join(inconnus))
        self.compteurs = {
            genre: {"creees": 0, "mises_a_jour": 0, "protegees": 0, "ignorees": 0} for genre in LIBELLES
        }
        self.messages = []
        publier = options["publier"]

        with transaction.atomic():
            for lue in document.politiques:
                self._charger(
                    ElementImporte.POLITIQUE,
                    lue.code,
                    Policy,
                    {"title": lue.titre, "body": lue.html},
                    creation={"is_visible_to_all": False},
                    apres_creation=lambda politique: politique.company_id.add(self.societe),
                )
            for lu in document.types:
                self._charger(
                    ElementImporte.TYPE,
                    lu.code,
                    Actiontype,
                    {"title": lu.intitule, "action_type": lu.type_horilla, "block_option": lu.blocage},
                )
            if publier:
                self._publier(document)
            if options["dry_run"]:
                transaction.set_rollback(True)

        self._rapport(document, publier, options["dry_run"])

    # ----------------------------------------------------------------------

    def _societe(self, nom):
        if nom:
            societe = tout(Company).filter(company=nom).first()
            if societe is None:
                raise CommandError(f"Société introuvable : {nom}")
            return societe
        if tout(Company).count() > 1:
            raise CommandError("Plusieurs sociétés existent : préciser --societe.")
        societe = tout(Company).first()
        if societe is None:
            raise CommandError("Aucune société dans la base.")
        return societe

    def _charger(self, genre, code, modele, champs, creation=None, apres_creation=None, filtre_existant=None):
        """Crée ou met à jour une ligne de Horilla, sans écraser ce qui y a été modifié."""
        compteurs = self.compteurs[genre]
        _pluriel, nom, accord = LIBELLES[genre]
        cle = next(iter(champs))  # le premier champ est l'intitulé : titre ou question
        trace = ElementImporte.objects.filter(code=code).first()
        objet = tout(modele).filter(pk=trace.objet_id).first() if trace else None
        force = code in self.forcer

        if trace is None:
            existants = tout(modele).filter(**{cle: champs[cle]}, **(filtre_existant or {}))
            if existants.exists():
                compteurs["ignorees"] += 1
                self.messages.append(f"{nom} existant{accord}, non modifié{accord} : {champs[cle]}")
                if force:
                    self.messages.append(f"--forcer n'agit pas sur une ligne créée à la main : {code}")
                return None
        elif objet is None:
            if not force:
                compteurs["ignorees"] += 1
                self.messages.append(
                    f"{nom} supprimé{accord} dans Horilla, non recréé{accord} : {code} (--forcer {code} pour recréer)"
                )
                return None
        elif self._empreinte(objet, champs) != trace.empreinte:
            if not force:
                compteurs["protegees"] += 1
                self.messages.append(
                    f"{nom} modifié{accord} dans Horilla, non écrasé{accord} : {code} (--forcer {code} pour écraser)"
                )
                return objet
            self.messages.append(f"{nom} modifié{accord} dans Horilla, écrasé{accord} (--forcer) : {code}")

        if objet is None:
            objet = modele(**champs, **(creation or {}))
            objet.save()
            if apres_creation:
                apres_creation(objet)
            compteurs["creees"] += 1
        else:
            for champ, valeur in champs.items():
                setattr(objet, champ, valeur)
            objet.save()
            compteurs["mises_a_jour"] += 1
        ElementImporte.objects.update_or_create(
            code=code,
            defaults={"genre": genre, "objet_id": objet.pk, "empreinte": self._empreinte(objet, champs)},
        )
        return objet

    @staticmethod
    def _empreinte(objet, champs):
        return empreinte(*(getattr(objet, champ) for champ in champs))

    def _publier(self, document):
        self.publiees = 0
        for trace in ElementImporte.objects.filter(genre=ElementImporte.POLITIQUE):
            politique = tout(Policy).filter(pk=trace.objet_id).first()
            if politique is None or politique.is_visible_to_all:
                continue
            # Le document validé est celui que l'import a écrit : un texte revu ou un
            # ciblage posé par les RH dans Horilla restent leur décision.
            if empreinte(politique.title, politique.body) != trace.empreinte:
                self.messages.append(f"Politique modifiée dans Horilla, non publiée : {trace.code}")
            elif politique.employees.exists() or politique.department.exists() or politique.job_position.exists():
                self.messages.append(f"Politique ciblée dans Horilla, non publiée : {trace.code}")
            else:
                politique.is_visible_to_all = True
                politique.save()
                self.publiees += 1
        if not document.questions:
            return
        categorie = tout(FAQCategory).filter(title=document.categorie_faq, company_id=self.societe).first()
        if categorie is None:
            categorie = FAQCategory(title=document.categorie_faq, company_id=self.societe)
            categorie.save()
        for lue in document.questions:
            self._charger(
                ElementImporte.QUESTION,
                lue.code,
                FAQ,
                {"question": lue.question, "answer": lue.reponse},
                creation={"category": categorie, "company_id": self.societe},
                filtre_existant={"category": categorie},
            )

    def _rapport(self, document, publier, essai):
        ecrire = self.stdout.write
        if essai:
            ecrire("Essai à blanc : rien n'a été écrit dans la base.")
        ecrire(
            f"Document lu : {len(document.politiques)} politiques, {len(document.types)} types d'action, "
            f"{len(document.questions)} questions de FAQ ({len(document.questions_ecartees)} écartée(s))."
        )
        for genre, (pluriel, _nom, accord) in LIBELLES.items():
            if genre == ElementImporte.QUESTION and not publier:
                continue
            compteurs = self.compteurs[genre]
            ecrire(f"{pluriel} créé{accord}s : {compteurs['creees']}")
            ecrire(f"{pluriel} mis{'es' if accord else ''} à jour : {compteurs['mises_a_jour']}")
            ecrire(f"{pluriel} protégé{accord}s (modifié{accord}s dans Horilla) : {compteurs['protegees']}")
            ecrire(f"{pluriel} ignoré{accord}s (existant{accord}s ou supprimé{accord}s) : {compteurs['ignorees']}")
        if publier:
            ecrire(f"Politiques rendues visibles de tous : {self.publiees}")
            if document.ecartes:
                ecrire(
                    "Attention : le document contient encore des passages à valider ou à trancher, "
                    "laissés de côté (liste ci-dessous)."
                )
        else:
            ecrire("Politiques : chargées sans « visible par tous » (projet à valider).")
            ecrire(
                f"FAQ : non chargée ({len(document.questions)} questions en attente de validation ; "
                "--publier la charge)."
            )
        jointes = [lue.code for lue in document.politiques if lue.pieces_jointes]
        if jointes:
            ecrire("Pièces jointes à charger à la main : " + ", ".join(jointes))
        if document.ecartes:
            ecrire("\nPassages du document laissés de côté :")
            for ligne in document.ecartes:
                ecrire(f"  {ligne}")
        if self.messages:
            ecrire("\nÀ regarder :")
            for ligne in self.messages:
                ecrire(f"  {ligne}")
