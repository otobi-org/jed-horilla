"""
Jours fériés du document de référence, écrits dans Horilla (Congés → Jours fériés).

    python manage.py jed_jours_feries --source data/referentiels/jours-feries-senegal-2026-2028.md --dry-run
    python manage.py jed_jours_feries --source data/referentiels/jours-feries-senegal-2026-2028.md

Rejouable. Un jour férié est identifié par son nom, sans la mention
« (estimé) » : quand une date est confirmée dans le document, la même ligne
est corrigée.
- Une ligne restée telle que la commande l'a écrite est mise à jour.
- Une ligne modifiée dans Horilla n'est pas écrasée ; une ligne supprimée dans
  Horilla n'est pas recréée. « --forcer CODE » (répétable) passe outre.
- Un jour férié saisi à la main sous le même nom n'est ni doublé ni modifié.
- Horilla n'accepte qu'un jour férié par plage de dates : une ligne saisie à
  la main aux mêmes dates sous un autre nom est signalée, pas remplacée.
- Une ligne retirée du document est signalée ; « --retirer » la supprime si
  elle est restée telle que la commande l'a écrite.
"""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from base.models import Company, Holidays
from jed_conges import feries
from jed_conges.models import ElementParametre, empreinte
from jed_fiches_poste.models import tout

CHAMPS = ("name", "start_date", "end_date", "recurring")


def societe_unique(nom=None):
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


def _empreinte(jour):
    return empreinte(*(getattr(jour, champ) for champ in CHAMPS))


class Command(BaseCommand):
    help = "Crée ou met à jour les jours fériés du document de référence."

    def add_arguments(self, parser):
        parser.add_argument("--source", required=True, help="Chemin du document Markdown.")
        parser.add_argument("--dry-run", action="store_true", help="Essai à blanc : rien n'est écrit.")
        parser.add_argument("--societe", help="Nom de la société (inutile s'il n'y en a qu'une).")
        parser.add_argument(
            "--forcer",
            action="append",
            default=[],
            metavar="CODE",
            help="Écrase ou recrée ce jour férié (F-KORITE-2027…) même modifié ou supprimé dans Horilla. Répétable.",
        )
        parser.add_argument(
            "--retirer",
            action="store_true",
            help="Supprime les jours fériés écrits par la commande et retirés du document.",
        )

    def handle(self, *args, **options):
        try:
            document = feries.lire_document(Path(options["source"]).read_text(encoding="utf-8"))
        except OSError as erreur:
            raise CommandError(f"Document illisible : {erreur}")
        except feries.DocumentIncoherent as erreur:
            raise CommandError(f"Document incohérent : {erreur}")

        self.societe = societe_unique(options.get("societe"))
        self.forcer = {code.strip().upper() for code in options["forcer"]}
        inconnus = sorted(self.forcer - document.codes())
        if inconnus:
            raise CommandError("--forcer : code absent du document : " + ", ".join(inconnus))
        self.compteurs = dict.fromkeys(("crees", "mis_a_jour", "inchanges", "proteges", "ignores", "retires"), 0)
        self.messages = []

        with transaction.atomic():
            for lu in document:
                self._charger(lu)
            self._retires(document, options["retirer"])
            if options["dry_run"]:
                transaction.set_rollback(True)

        self._rapport(document, options["dry_run"])

    # ----------------------------------------------------------------------

    def _jours(self):
        # Un jour férié saisi sans société vaut pour toutes : il compte aussi.
        return tout(Holidays).filter(Q(company_id=self.societe) | Q(company_id__isnull=True))

    def _charger(self, lu):
        valeurs = {"name": lu.nom, "start_date": lu.debut, "end_date": lu.fin, "recurring": lu.recurrent}
        trace = ElementParametre.objects.filter(code=lu.code, genre=ElementParametre.FERIE).first()
        jour = tout(Holidays).filter(pk=trace.objet_id).first() if trace else None
        force = lu.code in self.forcer

        if trace is None:
            saisi = next((j for j in self._jours() if feries.code_du_nom(j.name) == lu.code), None)
            if saisi is not None:
                if all(getattr(saisi, champ) == valeur for champ, valeur in valeurs.items()):
                    self._tracer(lu.code, saisi)
                    self.compteurs["inchanges"] += 1
                    return
                if not force:
                    self.compteurs["ignores"] += 1
                    self.messages.append(
                        f"Jour férié saisi à la main sous le même nom, non modifié : {saisi.name} "
                        f"(--forcer {lu.code} pour l'écraser)"
                    )
                    return
                self.messages.append(f"Jour férié saisi à la main, écrasé (--forcer) : {lu.code}")
                jour = saisi
        elif jour is None:
            if not force:
                self.compteurs["ignores"] += 1
                self.messages.append(
                    f"Jour férié supprimé dans Horilla, non recréé : {lu.code} (--forcer {lu.code} pour recréer)"
                )
                return
        elif _empreinte(jour) != trace.empreinte:
            if not force:
                self.compteurs["proteges"] += 1
                self.messages.append(
                    f"Jour férié modifié dans Horilla, non écrasé : {lu.code} (--forcer {lu.code} pour écraser)"
                )
                return
            self.messages.append(f"Jour férié modifié dans Horilla, écrasé (--forcer) : {lu.code}")

        if jour is not None and all(getattr(jour, champ) == valeur for champ, valeur in valeurs.items()):
            self._tracer(lu.code, jour)
            self.compteurs["inchanges"] += 1
            return
        autre = self._jours().filter(start_date=lu.debut, end_date=lu.fin)
        if jour is not None:
            autre = autre.exclude(pk=jour.pk)
        autre = autre.first()
        if autre is not None:
            self.compteurs["ignores"] += 1
            self.messages.append(
                f"Un autre jour férié occupe déjà les dates du {lu.debut:%d/%m/%Y} : « {autre.name} ». "
                f"{lu.code} n'est pas écrit : corriger ou supprimer cette ligne dans Horilla, puis rejouer."
            )
            return
        if jour is None:
            jour = Holidays(company_id=self.societe, **valeurs)
            jour.save()
            self.compteurs["crees"] += 1
        else:
            for champ, valeur in valeurs.items():
                setattr(jour, champ, valeur)
            jour.save()
            self.compteurs["mis_a_jour"] += 1
        self._tracer(lu.code, jour)

    @staticmethod
    def _tracer(code, jour):
        ElementParametre.objects.update_or_create(
            code=code,
            defaults={"genre": ElementParametre.FERIE, "objet_id": jour.pk, "empreinte": _empreinte(jour)},
        )

    def _retires(self, document, retirer):
        """Lignes écrites par la commande et absentes du document."""
        for trace in ElementParametre.objects.filter(genre=ElementParametre.FERIE).exclude(code__in=document.codes()):
            jour = tout(Holidays).filter(pk=trace.objet_id).first()
            if jour is None:
                if retirer:
                    trace.delete()
                continue
            if not retirer:
                self.messages.append(
                    f"Jour férié absent du document, laissé dans Horilla : {trace.code} (--retirer pour le supprimer)"
                )
            elif _empreinte(jour) != trace.empreinte:
                self.messages.append(f"Jour férié absent du document mais modifié dans Horilla, laissé : {trace.code}")
            else:
                jour.delete()
                trace.delete()
                self.compteurs["retires"] += 1

    def _rapport(self, document, essai):
        ecrire = self.stdout.write
        if essai:
            ecrire("Essai à blanc : rien n'a été écrit dans la base.")
        ecrire(f"Document lu : {document.lignes} lignes, {len(document)} jours fériés.")
        ecrire(f"Réglage : JED_FERIES_DATES_FIXES = {getattr(settings, 'JED_FERIES_DATES_FIXES', feries.PAR_ANNEE)}")
        ecrire(f"Jours fériés créés : {self.compteurs['crees']}")
        ecrire(f"Jours fériés mis à jour : {self.compteurs['mis_a_jour']}")
        ecrire(f"Jours fériés inchangés : {self.compteurs['inchanges']}")
        ecrire(f"Jours fériés protégés (modifiés dans Horilla) : {self.compteurs['proteges']}")
        ecrire(f"Jours fériés ignorés (saisis à la main, supprimés ou en conflit de dates) : {self.compteurs['ignores']}")
        if self.compteurs["retires"]:
            ecrire(f"Jours fériés retirés : {self.compteurs['retires']}")
        estimes = sum(1 for lu in document if lu.estime)
        if estimes:
            ecrire(f"Dates estimées, à corriger dès l'annonce de la CONACOC : {estimes}")
        if self.messages:
            ecrire("\nÀ regarder :")
            for ligne in self.messages:
                ecrire(f"  {ligne}")
