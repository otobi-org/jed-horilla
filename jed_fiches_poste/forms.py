from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from base.models import Company, JobPosition
from jed_fiches_poste.contenu import nettoyer_html
from jed_fiches_poste.models import FichePoste, tout

# Le texte intégral n'est pas dans le formulaire : c'est la référence telle qu'importée.
TEXTES_RICHES = ("mission", "taches", "competences", "profil", "conditions")


class FichePosteForm(forms.ModelForm):
    postes = forms.ModelMultipleChoiceField(
        queryset=JobPosition.objects.none(),
        required=False,
        label=_("Job positions"),
        help_text=_("A job position can have only one job description that is not archived."),
    )

    class Meta:
        model = FichePoste
        fields = [
            "intitule",
            "intitule_court",
            "societe",
            "categorie",
            "horaires",
            "rattachement_texte",
            "fiche_superieure",
            "mission",
            "taches",
            "competences",
            "profil",
            "conditions",
            "fichier_source",
        ]
        widgets = {
            champ: forms.Textarea(attrs={"data-summernote": "", "rows": 6}) for champ in TEXTES_RICHES
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["postes"].queryset = (
            tout(JobPosition)
            .select_related("department_id")
            .order_by("department_id__department", "job_position")
        )
        superieures = FichePoste.objects.exclude(statut=FichePoste.ARCHIVEE)
        if self.instance.pk:
            superieures = superieures.exclude(reference=self.instance.reference)
            self.fields["postes"].initial = list(
                self.instance.rattachements.values_list("poste_id", flat=True)
            )
        self.fields["fiche_superieure"].queryset = superieures
        for nom, champ in self.fields.items():
            if nom in TEXTES_RICHES:
                continue
            classe = "oh-select w-100" if isinstance(champ.widget, (forms.Select, forms.SelectMultiple)) else "oh-input w-100"
            champ.widget.attrs.setdefault("class", classe)

    def clean(self):
        donnees = super().clean()
        for champ in TEXTES_RICHES:
            donnees[champ] = nettoyer_html(donnees.get(champ))
            setattr(self.instance, champ, donnees[champ])
        postes = donnees.get("postes")
        if postes:
            conflits = self.instance.postes_en_conflit(postes)
            if conflits.exists():
                raise ValidationError(
                    {
                        "postes": [
                            _("%(poste)s already has a job description (%(reference)s).")
                            % {"poste": conflit.poste, "reference": conflit.fiche.reference}
                            for conflit in conflits
                        ]
                    }
                )
        return donnees

    def save(self, commit=True):
        fiche = super().save(commit=False)
        if fiche.societe_id is None and tout(Company).count() == 1:
            fiche.societe = tout(Company).first()
        # Tout ou rien : pas de fiche enregistrée sans ses postes.
        with transaction.atomic():
            fiche.save()
            fiche.definir_postes(self.cleaned_data.get("postes") or [])
        return fiche
