"""
Fiches de poste rattachées aux postes de Horilla (JobPosition).

Une fiche a un statut (brouillon, validée, archivée) et une version. Modifier
une fiche validée crée une nouvelle ligne : la version suivante, en brouillon.
La version validée reste en vigueur jusqu'à la validation de la nouvelle, qui
l'archive.
"""

import hashlib
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, models, transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from base.models import Company, JobPosition
from horilla.models import HorillaModel, upload_path

LONGUEUR_TITRE_OFFRE = 50  # longueur du titre d'une offre du module Recrutement


def tout(modele):
    """
    Toutes les lignes d'un modèle de Horilla. Le gestionnaire par défaut de
    Horilla filtre selon la société choisie dans la session et selon l'état
    actif : les règles des fiches de poste ne doivent pas en dépendre.
    """
    gestionnaire = modele.objects
    return gestionnaire.entire() if hasattr(gestionnaire, "entire") else gestionnaire.all()


class FichePoste(HorillaModel):
    BROUILLON = "brouillon"
    VALIDEE = "validee"
    ARCHIVEE = "archivee"
    STATUTS = [
        # Avec un contexte : Horilla traduit déjà ces mots au masculin.
        (BROUILLON, pgettext_lazy("job description", "Draft")),
        (VALIDEE, pgettext_lazy("job description", "Validated")),
        (ARCHIVEE, pgettext_lazy("job description", "Archived")),
    ]
    RUBRIQUES = ("mission", "taches", "competences", "profil", "conditions")
    # Champs recopiés d'une fiche vers sa révision ou vers sa copie.
    CHAMPS_DE_CONTENU = (
        "intitule",
        "intitule_court",
        "mission",
        "taches",
        "competences",
        "profil",
        "conditions",
        "horaires",
        "categorie",
        "rattachement_texte",
        "fiche_superieure",
        "contenu_integral",
        "societe",
    )

    # Champs recopiés par « Dupliquer » : le texte de la fiche, rien d'autre.
    CHAMPS_DUPLIQUES = (
        "mission",
        "taches",
        "competences",
        "profil",
        "conditions",
        "horaires",
        "categorie",
        "rattachement_texte",
        "contenu_integral",
    )

    reference = models.CharField(
        max_length=20,
        blank=True,
        verbose_name=_("Reference"),
        help_text=_("Assigned automatically when left empty (FP-01, FP-02…)."),
    )
    intitule = models.CharField(max_length=100, verbose_name=_("Job title"))
    intitule_court = models.CharField(
        max_length=LONGUEUR_TITRE_OFFRE,
        blank=True,
        verbose_name=_("Short job title"),
        help_text=_(
            "Required when the job title is longer than 50 characters. Used as the title of job offers."
        ),
    )
    mission = models.TextField(blank=True, verbose_name=_("Mission"))
    taches = models.TextField(blank=True, verbose_name=_("Main tasks"))
    competences = models.TextField(blank=True, verbose_name=_("Required skills"))
    profil = models.TextField(
        blank=True,
        verbose_name=_("Profile"),
        help_text=_("Education, experience, driving licence, languages."),
    )
    conditions = models.TextField(
        blank=True,
        verbose_name=_("Conditions"),
        help_text=_("Place, type of contract, obligations, indicators, means provided."),
    )
    horaires = models.CharField(max_length=255, blank=True, verbose_name=_("Working hours"))
    categorie = models.CharField(
        max_length=50,
        blank=True,
        verbose_name=_("Category"),
        help_text=_("Category of the collective agreement (9A, 7B, 6e, 3e…)."),
    )
    rattachement_texte = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("Superior stated by the job description"),
    )
    fiche_superieure = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fiches_subordonnees",
        verbose_name=_("Superior job description"),
    )
    contenu_integral = models.TextField(
        blank=True,
        verbose_name=_("Full text"),
        help_text=_("Full text of the job description as imported."),
    )
    fichier_source = models.FileField(
        upload_to=upload_path,
        null=True,
        blank=True,
        verbose_name=_("Source file"),
        help_text=_("Signed Word or PDF version."),
    )
    statut = models.CharField(
        max_length=10,
        choices=STATUTS,
        default=BROUILLON,
        editable=False,
        verbose_name=_("Status"),
    )
    version = models.PositiveIntegerField(default=1, editable=False, verbose_name=_("Version"))
    version_precedente = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="revisions",
        verbose_name=_("Previous version"),
    )
    validee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="fiches_poste_validees",
        verbose_name=_("Validated by"),
    )
    date_validation = models.DateField(
        null=True, blank=True, editable=False, verbose_name=_("Validation date")
    )
    societe = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fiches_poste",
        verbose_name=_("Company"),
    )
    postes = models.ManyToManyField(
        JobPosition,
        through="RattachementPoste",
        related_name="fiches_poste",
        blank=True,
        verbose_name=_("Job positions"),
    )
    modifie_le = models.DateTimeField(auto_now=True, verbose_name=_("Modified at"))
    empreinte_import = models.CharField(
        max_length=64,
        blank=True,
        editable=False,
        verbose_name=_("Import fingerprint"),
        help_text=_("Fingerprint of the text written by the last import."),
    )

    class Meta:
        verbose_name = _("Job description")
        verbose_name_plural = _("Job descriptions")
        ordering = ["reference", "-version"]
        permissions = [("valider_ficheposte", "Can validate job description")]
        constraints = [
            models.UniqueConstraint(
                fields=["reference", "version"], name="jed_fp_reference_version_unique"
            ),
            models.UniqueConstraint(
                fields=["reference"],
                condition=Q(statut="brouillon"),
                name="jed_fp_un_brouillon_par_reference",
            ),
            models.UniqueConstraint(
                fields=["reference"],
                condition=Q(statut="validee"),
                name="jed_fp_une_validee_par_reference",
            ),
        ]

    def __str__(self):
        return f"{self.reference} — {self.intitule}"

    # --- Enregistrement ----------------------------------------------------

    @classmethod
    def prochaine_reference(cls):
        numeros = [
            int(trouve.group(1))
            for reference in cls.objects.values_list("reference", flat=True)
            if (trouve := re.fullmatch(r"FP-(\d+)", reference or ""))
        ]
        return f"FP-{max(numeros, default=0) + 1:02d}"

    # Champs figés dès que la fiche n'est plus un brouillon. Le fichier signé
    # peut être joint après la validation ; la fiche supérieure suit les
    # nouvelles versions (voir valider).
    CHAMPS_FIGES = (
        "reference",
        "version",
        "intitule",
        "intitule_court",
        "mission",
        "taches",
        "competences",
        "profil",
        "conditions",
        "horaires",
        "categorie",
        "rattachement_texte",
        "contenu_integral",
        "societe_id",
    )

    def _refuser_modification_hors_brouillon(self):
        """Une fiche validée ou archivée ne change plus : on crée une nouvelle version."""
        if not self.pk:
            return
        en_base = (
            FichePoste.objects.filter(pk=self.pk).values("statut", *self.CHAMPS_FIGES).first()
        )
        if en_base is None or en_base["statut"] == self.BROUILLON:
            return
        if en_base["statut"] == self.ARCHIVEE and self.statut != self.ARCHIVEE:
            raise ValidationError(_("An archived job description cannot be changed."))
        if any(en_base[champ] != getattr(self, champ) for champ in self.CHAMPS_FIGES):
            raise ValidationError(
                _("A validated job description is not edited directly: create a new version.")
            )

    def save(self, *args, **kwargs):
        self._refuser_modification_hors_brouillon()
        if self.reference:
            super().save(*args, **kwargs)
            return
        # Référence automatique : deux créations simultanées peuvent viser le
        # même numéro ; la contrainte d'unicité refuse la seconde, qui réessaie.
        for essai in range(3):
            self.reference = self.prochaine_reference()
            try:
                with transaction.atomic():
                    super().save(*args, **kwargs)
                return
            except IntegrityError:
                self.reference = ""
                if essai == 2:
                    raise

    def clean(self):
        super().clean()
        if len(self.intitule or "") > LONGUEUR_TITRE_OFFRE and not self.intitule_court:
            raise ValidationError(
                {
                    "intitule_court": _(
                        "The job title is longer than 50 characters: a short job title is required."
                    )
                }
            )
        if self.fiche_superieure_id and self.fiche_superieure_id == self.pk:
            raise ValidationError(
                {"fiche_superieure": _("A job description cannot be its own superior.")}
            )

    # Champs écrits par l'import : leur empreinte dit si le brouillon a été
    # modifié dans Horilla depuis.
    CHAMPS_IMPORTES = (
        "intitule",
        "categorie",
        "horaires",
        "rattachement_texte",
        "mission",
        "taches",
        "competences",
        "profil",
        "conditions",
        "contenu_integral",
    )

    def empreinte(self):
        texte = "\x1f".join(str(getattr(self, champ) or "") for champ in self.CHAMPS_IMPORTES)
        return hashlib.sha256(texte.encode("utf-8")).hexdigest()

    def modifiee_depuis_import(self):
        return self.empreinte() != self.empreinte_import

    @property
    def titre_offre(self):
        return self.intitule_court or self.intitule

    def get_absolute_url(self):
        return reverse("jed-fiches-poste-detail", kwargs={"pk": self.pk})

    # --- Postes rattachés --------------------------------------------------

    def _liens_en_vigueur(self):
        """
        Les rattachements d'une fiche comptent, sauf si elle est archivée ou si
        c'est le brouillon de révision d'une fiche validée, qui reste en vigueur.
        """
        if self.statut == self.ARCHIVEE:
            return False
        if (
            self.statut == self.BROUILLON
            and self.version_precedente_id
            and self.version_precedente.statut == self.VALIDEE
        ):
            return False
        return True

    def postes_rattaches(self):
        return tout(JobPosition).filter(rattachements_fiche__fiche=self)

    def postes_en_conflit(self, postes):
        """Rattachements en vigueur d'autres fiches sur ces postes."""
        conflits = RattachementPoste.objects.filter(poste__in=list(postes), en_vigueur=True)
        if self.pk:
            conflits = conflits.exclude(fiche=self)
        if self.version_precedente_id:
            conflits = conflits.exclude(fiche_id=self.version_precedente_id)
        return conflits.select_related("fiche", "poste", "poste__department_id")

    def definir_postes(self, postes):
        """Remplace les postes rattachés. Refuse un poste déjà couvert par une autre fiche."""
        postes = list(postes)
        if self.statut == self.ARCHIVEE:
            raise ValidationError(_("An archived job description cannot be changed."))
        if self.statut == self.VALIDEE:
            raise ValidationError(
                _("A validated job description is not edited directly: create a new version.")
            )
        conflits = self.postes_en_conflit(postes)
        if conflits.exists():
            raise ValidationError(
                [
                    _("%(poste)s already has a job description (%(reference)s).")
                    % {"poste": conflit.poste, "reference": conflit.fiche.reference}
                    for conflit in conflits
                ]
            )
        en_vigueur = self._liens_en_vigueur()
        with transaction.atomic():
            self.rattachements.exclude(poste__in=postes).delete()
            for poste in postes:
                RattachementPoste.objects.update_or_create(
                    fiche=self, poste=poste, defaults={"en_vigueur": en_vigueur}
                )

    @classmethod
    def pour_poste(cls, poste, validee_seulement=False):
        """La fiche en vigueur d'un poste, ou None."""
        if poste is None:
            return None
        fiches = cls.objects.filter(rattachements__poste=poste, rattachements__en_vigueur=True)
        if validee_seulement:
            fiches = fiches.filter(statut=cls.VALIDEE)
        return fiches.first()

    @classmethod
    def postes_sans_fiche(cls):
        """Postes de Horilla sans aucune fiche non archivée."""
        return (
            tout(JobPosition)
            .exclude(rattachements_fiche__en_vigueur=True)
            .select_related("department_id")
            .order_by("department_id__department", "job_position")
        )

    def agents(self):
        """Employés actifs qui occupent un des postes rattachés."""
        from employee.models import Employee

        return tout(Employee).filter(
            is_active=True,
            employee_work_info__job_position_id__in=self.rattachements.values("poste_id"),
        ).distinct()

    def versions(self):
        return FichePoste.objects.filter(reference=self.reference).order_by("-version")

    def _basculer_liens(self, en_vigueur):
        """Enregistre chaque lien un à un, pour que l'historique garde la trace de la bascule."""
        for lien in self.rattachements.exclude(en_vigueur=en_vigueur):
            lien.en_vigueur = en_vigueur
            lien.save()

    # --- Cycle de vie ------------------------------------------------------

    def valider(self, utilisateur):
        """Valide un brouillon et archive la version validée qu'il remplace."""
        if self.statut != self.BROUILLON:
            raise ValidationError(_("Only a draft can be validated."))
        self.clean()
        conflits = self.postes_en_conflit(
            self.rattachements.values_list("poste_id", flat=True)
        )
        if conflits.exists():
            raise ValidationError(
                [
                    _("%(poste)s already has a job description (%(reference)s).")
                    % {"poste": conflit.poste, "reference": conflit.fiche.reference}
                    for conflit in conflits
                ]
            )
        with transaction.atomic():
            precedente = self.version_precedente
            if precedente is not None and precedente.statut == self.VALIDEE:
                precedente.statut = self.ARCHIVEE
                precedente.save()
                precedente._basculer_liens(False)
            if precedente is not None:
                # Les fiches subordonnées suivent la nouvelle version.
                FichePoste.objects.filter(fiche_superieure=precedente).exclude(pk=self.pk).update(
                    fiche_superieure=self
                )
            self.statut = self.VALIDEE
            self.validee_par = utilisateur
            self.date_validation = timezone.localdate()
            self.save()
            self._basculer_liens(True)

    def creer_revision(self):
        """Le brouillon de la version suivante d'une fiche validée (un seul à la fois)."""
        if self.statut != self.VALIDEE:
            raise ValidationError(_("Only a validated job description can be revised."))
        en_cours = self.revisions.filter(statut=self.BROUILLON).first()
        if en_cours is not None:
            return en_cours
        with transaction.atomic():
            revision = FichePoste(
                reference=self.reference,
                # Après la plus haute version de la référence : un brouillon
                # de révision abandonné (archivé) garde son numéro.
                version=max(self.versions().values_list("version", flat=True)) + 1,
                version_precedente=self,
                **{champ: getattr(self, champ) for champ in self.CHAMPS_DE_CONTENU},
            )
            revision.save()
            for poste_id in self.rattachements.values_list("poste_id", flat=True):
                RattachementPoste.objects.create(
                    fiche=revision, poste_id=poste_id, en_vigueur=False
                )
        return revision

    def archiver(self):
        if self.statut == self.ARCHIVEE:
            raise ValidationError(_("This job description is already archived."))
        with transaction.atomic():
            self.statut = self.ARCHIVEE
            self.save()
            self._basculer_liens(False)
            # Un brouillon de révision devient la seule fiche de ses postes.
            for revision in self.revisions.filter(statut=self.BROUILLON):
                for lien in revision.rattachements.all():
                    libre = not RattachementPoste.objects.filter(
                        poste_id=lien.poste_id, en_vigueur=True
                    ).exists()
                    if libre:
                        lien.en_vigueur = True
                        lien.save()

    def dupliquer(self):
        """
        Un brouillon neuf à partir de cette fiche : nouvelle référence, intitulé
        « Copie de … » et texte recopié. Ni fiche supérieure, ni postes, ni
        validation, ni fichier joint.
        """
        copie = FichePoste(
            intitule=(_("Copy of %(intitule)s") % {"intitule": self.intitule})[:100],
            societe=self.societe,
            **{champ: getattr(self, champ) for champ in self.CHAMPS_DUPLIQUES},
        )
        copie.save()
        return copie


class RattachementPoste(models.Model):
    """Lien entre une fiche et un poste de Horilla."""

    fiche = models.ForeignKey(FichePoste, on_delete=models.CASCADE, related_name="rattachements")
    poste = models.ForeignKey(
        JobPosition, on_delete=models.CASCADE, related_name="rattachements_fiche"
    )
    en_vigueur = models.BooleanField(default=True, verbose_name=_("In force"))

    class Meta:
        verbose_name = _("Job position link")
        verbose_name_plural = _("Job position links")
        constraints = [
            models.UniqueConstraint(fields=["fiche", "poste"], name="jed_fp_fiche_poste_unique"),
            # Un poste a au plus une fiche non archivée.
            models.UniqueConstraint(
                fields=["poste"],
                condition=Q(en_vigueur=True),
                name="jed_fp_une_fiche_en_vigueur_par_poste",
            ),
        ]

    def __str__(self):
        return f"{self.fiche.reference} ↔ {self.poste}"


class PosteAvecFiche(HorillaModel):
    """
    Ajoute à JobPosition, par le mécanisme d'extension de Horilla, la méthode
    qui présente la fiche du poste sur sa page. Aucun champ, aucune table.
    """

    _inherit = "base.JobPosition"

    def fiche_de_poste_col(self):
        from horilla.horilla_middlewares import _thread_locals
        from jed_fiches_poste import droits

        # Un brouillon (référence, statut) n'est montré qu'aux RH. Les autres
        # voient la dernière version validée, ou « aucune fiche validée ».
        request = getattr(_thread_locals, "request", None)
        utilisateur = getattr(request, "user", None)
        rh = utilisateur is not None and droits.peut_tout_voir(utilisateur)
        fiche = FichePoste.pour_poste(self, validee_seulement=not rh)
        if fiche is None:
            contenu = format_html(
                "<span>{}</span>",
                _("No job description") if rh else _("No validated job description"),
            )
        elif utilisateur is not None and droits.peut_voir(utilisateur, fiche):
            contenu = format_html(
                '<a href="{}" target="_blank">{} — {}</a> <span>({})</span>',
                fiche.get_absolute_url(),
                fiche.reference,
                fiche.intitule,
                fiche.get_statut_display(),
            )
        else:
            contenu = format_html(
                "<span>{} — {} ({})</span>",
                fiche.reference,
                fiche.intitule,
                fiche.get_statut_display(),
            )
        return format_html(
            '<div class="oh-timeoff-modal__stat">'
            '<span class="oh-timeoff-modal__stat-title">{}</span>'
            '<span class="oh-timeoff-modal__stat-count">{}</span></div>',
            _("Job description"),
            contenu,
        )
