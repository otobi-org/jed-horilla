from django import forms
from django.utils.translation import gettext_lazy as _

from jed_socle.models import Categorie, ContratSocle, DossierSocle, Echelon, TypeContrat, TypePiece


def _actifs(champ, modele, actuel):
    """Valeurs actives, plus la valeur actuelle même si elle est devenue inactive."""
    filtre = modele.objects.filter(actif=True)
    if actuel is not None:
        filtre = filtre | modele.objects.filter(pk=actuel)
    champ.queryset = filtre.distinct()


class DossierForm(forms.ModelForm):
    class Meta:
        model = DossierSocle
        exclude = ["employe_id"]
        widgets = {"justificatifs_le": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        i = self.instance
        _actifs(self.fields["type_piece"], TypePiece, i.type_piece_id)
        _actifs(self.fields["categorie"], Categorie, i.categorie_id)
        _actifs(self.fields["echelon"], Echelon, i.echelon_id)
        for champ in self.fields.values():
            css = "oh-switch__checkbox" if isinstance(champ.widget, forms.CheckboxInput) else "oh-input w-100"
            champ.widget.attrs.setdefault("class", css)


class ContratForm(forms.ModelForm):
    contrat_precedent = forms.TypedChoiceField(label=ContratSocle._meta.get_field("contrat_precedent_id").verbose_name,
                                               coerce=int, required=False, empty_value=None)

    class Meta:
        model = ContratSocle
        exclude = ["contrat_id", "contrat_precedent_id"]
        widgets = {
            "fin_essai": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "depose_inspection_le": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    field_order = ["type_contrat", "fin_essai", "contrat_precedent", "depose_inspection_le"]

    def __init__(self, *args, contrat, **kwargs):
        super().__init__(*args, **kwargs)
        from payroll.models.models import Contract

        self.instance.contrat = contrat
        _actifs(self.fields["type_contrat"], TypeContrat, self.instance.type_contrat_id)
        autres = (Contract.objects.entire().filter(employee_id=contrat.employee_id).exclude(pk=contrat.pk)
                  .order_by("-contract_start_date"))
        self.fields["contrat_precedent"].choices = [("", "---------")] + [(c.pk, str(c)) for c in autres]
        self.initial.setdefault("contrat_precedent", self.instance.contrat_precedent_id)
        for champ in self.fields.values():
            champ.widget.attrs.setdefault("class", "oh-input w-100")

    def clean(self):
        donnees = super().clean()
        precedent = donnees.get("contrat_precedent")
        self.instance.contrat_precedent_id = precedent
        # Le champ du modèle est exclu du formulaire : Django n'en contrôle pas
        # l'unicité ici, on le fait pour rendre un message au lieu d'une erreur.
        if precedent and ContratSocle.objects.filter(contrat_precedent_id=precedent).exclude(
                pk=self.instance.pk).exists():
            self.add_error("contrat_precedent", _("This contract is already the previous contract of another contract."))
        return donnees
