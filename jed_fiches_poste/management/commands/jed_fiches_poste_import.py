"""
Import initial des fiches de poste à partir du document de référence.

    python manage.py jed_fiches_poste_import --source data/referentiels/fiches-de-poste-horilla.md --dry-run
    python manage.py jed_fiches_poste_import --source data/referentiels/fiches-de-poste-horilla.md

Rejouable : une fiche est retrouvée par sa référence. Un brouillon est mis à
jour ; une fiche déjà validée n'est jamais modifiée. Aucun poste n'est créé.
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from base.models import Company, JobPosition
from jed_fiches_poste import contenu
from jed_fiches_poste.models import LONGUEUR_TITRE_OFFRE, FichePoste, RattachementPoste, tout


class Command(BaseCommand):
    help = "Charge les fiches de poste du document de référence, en brouillon."

    def add_arguments(self, parser):
        parser.add_argument("--source", required=True, help="Chemin du document Markdown.")
        parser.add_argument("--dry-run", action="store_true", help="Essai à blanc : rien n'est écrit.")
        parser.add_argument("--societe", help="Nom de la société (inutile s'il n'y en a qu'une).")

    def handle(self, *args, **options):
        try:
            texte = Path(options["source"]).read_text(encoding="utf-8")
            fiches = contenu.lire_document(texte)
        except OSError as erreur:
            raise CommandError(f"Document illisible : {erreur}")
        except contenu.DocumentIncoherent as erreur:
            raise CommandError(f"Document incohérent : {erreur}")

        self.societe = self._societe(options.get("societe"))
        self.postes = {
            (self._cle(poste.department_id.department), self._cle(poste.job_position)): poste
            for poste in tout(JobPosition).select_related("department_id")
        }
        self.compteurs = {"creees": 0, "mises_a_jour": 0, "ignorees": 0, "erreurs": 0}
        self.messages, self.rubriques = [], []

        with transaction.atomic():
            for fiche in fiches:
                try:
                    with transaction.atomic():
                        self._charger(fiche)
                except Exception as erreur:  # une fiche en erreur n'arrête pas les autres
                    self.compteurs["erreurs"] += 1
                    self.messages.append(f"Erreur : {fiche.reference} | {erreur}")
            sans_fiche = list(FichePoste.postes_sans_fiche())
            if options["dry_run"]:
                transaction.set_rollback(True)

        self._rapport(len(fiches), sans_fiche, options["dry_run"])

    # ----------------------------------------------------------------------

    @staticmethod
    def _cle(texte):
        return " ".join((texte or "").replace("’", "'").split()).lower()

    def _societe(self, nom):
        if nom:
            societe = tout(Company).filter(company=nom).first()
            if societe is None:
                raise CommandError(f"Société introuvable : {nom}")
            return societe
        if tout(Company).count() > 1:
            raise CommandError("Plusieurs sociétés existent : préciser --societe.")
        return tout(Company).first()

    def _charger(self, lue):
        existantes = FichePoste.objects.filter(reference=lue.reference)
        if existantes.exclude(statut=FichePoste.BROUILLON).exists():
            self.compteurs["ignorees"] += 1
            if existantes.filter(statut=FichePoste.VALIDEE).exists():
                self.messages.append(f"Fiche déjà validée, non modifiée : {lue.reference}")
            else:
                self.messages.append(f"Fiche archivée, non modifiée : {lue.reference}")
            return
        fiche = existantes.first()
        creation = fiche is None
        if creation:
            fiche = FichePoste(reference=lue.reference)

        fiche.intitule = lue.intitule
        fiche.categorie = lue.categorie
        fiche.horaires = lue.horaires
        fiche.rattachement_texte = lue.superieur
        fiche.societe = self.societe
        fiche.contenu_integral = contenu.markdown_en_html(lue.texte)
        for rubrique in contenu.RUBRIQUES:
            setattr(fiche, rubrique, contenu.markdown_en_html(lue.rubriques[rubrique]))
        fiche.save()

        postes = []
        for departement, intitule in lue.postes:
            poste = self.postes.get((self._cle(departement), self._cle(intitule)))
            if poste is None:
                self.messages.append(
                    f"Poste introuvable : {lue.reference} | {departement} : {intitule}"
                )
                continue
            autre = (
                RattachementPoste.objects.filter(poste=poste, en_vigueur=True)
                .exclude(fiche=fiche)
                .select_related("fiche")
                .first()
            )
            if autre is not None:
                self.messages.append(
                    f"Poste déjà couvert par {autre.fiche.reference} : "
                    f"{lue.reference} | {departement} : {intitule}"
                )
                continue
            postes.append(poste)
        fiche.definir_postes(postes)

        if len(fiche.intitule) > LONGUEUR_TITRE_OFFRE and not fiche.intitule_court:
            self.messages.append(f"Intitulé court à renseigner : {lue.reference}")
        remplies = [r for r in contenu.RUBRIQUES if getattr(fiche, r)]
        vides = [r for r in contenu.RUBRIQUES if not getattr(fiche, r)]
        self.rubriques.append(
            f"{lue.reference} : remplies {', '.join(remplies) or 'aucune'} ; "
            f"vides {', '.join(vides) or 'aucune'}"
        )
        self.compteurs["creees" if creation else "mises_a_jour"] += 1

    def _rapport(self, lues, sans_fiche, essai):
        ecrire = self.stdout.write
        if essai:
            ecrire("Essai à blanc : rien n'a été écrit dans la base.")
        ecrire(f"Références lues : {lues}")
        ecrire(f"Fiches créées : {self.compteurs['creees']}")
        ecrire(f"Fiches mises à jour : {self.compteurs['mises_a_jour']}")
        ecrire(f"Fiches ignorées (déjà validées ou archivées) : {self.compteurs['ignorees']}")
        ecrire(f"Fiches en erreur : {self.compteurs['erreurs']}")
        if self.messages:
            ecrire("")
            ecrire("Anomalies :")
            for message in self.messages:
                ecrire(f"  {message}")
        ecrire("")
        ecrire("Rubriques par fiche :")
        for ligne in self.rubriques:
            ecrire(f"  {ligne}")
        ecrire("")
        ecrire(f"Postes Horilla sans fiche : {len(sans_fiche)}")
        for poste in sans_fiche:
            ecrire(f"  {poste.department_id.department} : {poste.job_position}")
