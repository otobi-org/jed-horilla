"""Écran des RH : saisie et historique des reliquats antérieurs au démarrage."""

from functools import wraps

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.cache import never_cache

from employee.models import Employee
from horilla.decorators import login_required
from jed_conges import reliquats
from jed_conges.models import SaisieReliquat
from jed_fiches_poste.models import tout
from leave.models import AvailableLeave

SAISIES_PAR_PAGE = 50


def reserve_aux_rh(vue):
    """Connexion exigée, puis un vrai refus 403 hors du groupe des RH."""

    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if not reliquats.peut_saisir(request.user):
            return render(request, "403.html", status=403)
        try:
            return vue(request, *args, **kwargs)
        except PermissionDenied:
            return render(request, "403.html", status=403)

    return login_required(enveloppe)


class SaisieReliquatForm(forms.Form):
    employe = forms.ModelChoiceField(queryset=Employee.objects.none(), label=gettext_lazy("Employee"))
    jours = forms.FloatField(
        min_value=0,
        label=gettext_lazy("Remaining carry-over (days)"),
        help_text=gettext_lazy(
            "Days earned and not taken, still to be taken today. This value replaces the current balance."
        ),
        widget=forms.NumberInput(attrs={"class": "oh-input w-100"}),  # le pas vient du réglage, dans __init__
    )
    piece = forms.FileField(label=gettext_lazy("Document validated by the employee"))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["employe"].queryset = (
            tout(Employee)
            .filter(
                is_active=True,
                employee_work_info__employee_type_id__employee_type__in=settings.JED_CONGES_TYPES_EMPLOI,
            )
            .order_by("employee_first_name", "employee_last_name")
        )
        self.fields["employe"].widget.attrs["class"] = "oh-select w-100"
        self.fields["jours"].widget.attrs["step"] = f"{settings.JED_CONGES_PAS_RELIQUAT:g}"
        self.fields["piece"].widget.attrs["accept"] = ",".join(
            f".{extension}" for extension in settings.JED_CONGES_PIECE_EXTENSIONS
        )


@never_cache
@reserve_aux_rh
def liste(request):
    regle = reliquats.regle_du_reliquat()
    formulaire = SaisieReliquatForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and formulaire.is_valid():
        try:
            reliquats.saisir(
                formulaire.cleaned_data["employe"],
                formulaire.cleaned_data["jours"],
                piece=formulaire.cleaned_data["piece"],
                auteur=request.user,
            )
        except ValidationError as erreur:
            formulaire.add_error(None, erreur)
        else:
            messages.success(request, _("Carry-over saved."))
            return redirect("jed-conges-reliquats")
    soldes = (
        tout(AvailableLeave).filter(leave_type_id=regle.type_conge, employee_id__is_active=True) if regle else []
    )
    saisies = SaisieReliquat.objects.select_related("employe", "auteur")
    agent = request.GET.get("agent", "")
    # isdigit() accepte des chiffres que int() refuse (« ² ») : ASCII seulement, et une taille de clé plausible.
    agent = int(agent) if agent.isascii() and agent.isdigit() and len(agent) <= 9 else None
    if agent is not None:
        saisies = saisies.filter(employe_id=agent)
    contexte = {
        "formulaire": formulaire,
        "regle": regle,
        "saisies": Paginator(saisies, SAISIES_PAR_PAGE).get_page(request.GET.get("page")),
        "agent": agent,
        "agents_de_l_historique": tout(Employee)
        .filter(saisies_reliquat__isnull=False)
        .distinct()
        .order_by("employee_first_name", "employee_last_name"),
        "agents_avec_reliquat": sum(1 for solde in soldes if solde.total_leave_days > 0),
        "agents_saisis": SaisieReliquat.objects.values("employe").distinct().count(),
    }
    return render(request, "jed_conges/reliquats.html", contexte)


@never_cache
@reserve_aux_rh
def piece(request, pk):
    saisie = get_object_or_404(SaisieReliquat, pk=pk)
    if not saisie.piece:
        raise Http404
    return FileResponse(saisie.piece.open("rb"), as_attachment=True, filename=saisie.piece.name.rsplit("/", 1)[-1])


def menu_accessible(request, menu=None, user_perms=None, *args, **kwargs):
    return reliquats.peut_saisir(request.user)
