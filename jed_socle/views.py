from functools import wraps

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from employee.models import Employee
from horilla.decorators import login_required
from jed_socle import droits, regles
from jed_socle.forms import ContratForm, DossierForm
from jed_socle.models import ContratSocle, DossierSocle
from jed_socle.services import alertes_du_jour, parts_de

GABARITS = "jed_socle/"

LIBELLES_ALERTES = {
    regles.ECHEANCE_CDD: gettext_lazy("Fixed-term contract ending"),
    regles.FIN_ESSAI: gettext_lazy("End of probation"),
    regles.DUREE_CDD: gettext_lazy("Fixed-term contract longer than the legal maximum"),
    regles.RENOUVELLEMENTS: gettext_lazy("Too many renewals"),
    regles.CUMUL_CDD: gettext_lazy("Total of fixed-term contracts above the legal maximum"),
    regles.CDD_SANS_FIN: gettext_lazy("Active fixed-term contract without an end date"),
}


def connexion_requise(vue):
    """Le login_required de Horilla, plus un vrai refus 403 (voir jed_fiches_poste)."""

    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        try:
            return vue(request, *args, **kwargs)
        except PermissionDenied:
            return render(request, "403.html", status=403)

    return login_required(enveloppe)


def _employe(pk):
    return get_object_or_404(Employee.objects.entire(), pk=pk)


def _profil(employe):
    return reverse("employee-view-individual", kwargs={"obj_id": employe.pk})


def _historique(dossier):
    """Lignes d'historique, de la plus récente à la plus ancienne, avec les champs changés."""
    if dossier is None:
        return []
    lignes = list(dossier.history_set.select_related("history_user").order_by("-history_date"))
    noms = {f.name: f.verbose_name for f in DossierSocle._meta.fields}
    resultat = []
    for i, ligne in enumerate(lignes):
        precedente = lignes[i + 1] if i + 1 < len(lignes) else None
        if precedente is None:
            champs = [_("Record created")]
        else:
            champs = [str(noms.get(c.field, c.field)) for c in ligne.diff_against(precedente).changes]
        resultat.append({"date": ligne.history_date, "par": ligne.history_user, "champs": champs})
    return resultat


@connexion_requise
def onglet_socle(request, pk, *args, **kwargs):
    if not droits.peut_voir(request.user):
        raise PermissionDenied
    from payroll.models.models import Contract

    employe = _employe(pk)
    dossier = DossierSocle.objects.filter(employe=employe).select_related(
        "type_piece", "categorie__convention", "echelon").first()
    parts, erreur_bareme = None, None
    if dossier is not None:
        try:
            parts = parts_de(dossier)
        except regles.AucunBaremeApplicable as erreur:
            erreur_bareme = str(erreur)
    contrats = []
    for c in Contract.objects.entire().filter(employee_id=employe).order_by("-contract_start_date"):
        complement = ContratSocle.objects.filter(contrat=c).select_related("type_contrat").first()
        contrats.append({"contrat": c, "complement": complement,
                         "rang": complement.rang_renouvellement if complement else None})
    return render(request, GABARITS + "onglet.html", {
        "employe": employe,
        "dossier": dossier,
        "parts": parts,
        "erreur_bareme": erreur_bareme,
        "contrats": contrats,
        "historique": _historique(dossier),
        "peut_modifier": droits.peut_modifier(request.user),
        "peut_modifier_contrat": droits.peut_modifier_contrat(request.user),
    })


@connexion_requise
def modifier(request, pk):
    if not droits.peut_modifier(request.user):
        raise PermissionDenied
    employe = _employe(pk)
    dossier = DossierSocle.objects.filter(employe=employe).first() or DossierSocle(employe=employe)
    formulaire = DossierForm(request.POST or None, instance=dossier)
    if request.method == "POST" and formulaire.is_valid():
        formulaire.save()
        messages.success(request, _("JED record saved."))
        return redirect(_profil(employe))
    return render(request, GABARITS + "formulaire.html", {
        "titre": _("JED record") + f" — {employe}",
        "formulaire": formulaire,
        "retour": _profil(employe),
    })


@connexion_requise
def contrat(request, pk):
    if not droits.peut_modifier_contrat(request.user):
        raise PermissionDenied
    from payroll.models.models import Contract

    objet = get_object_or_404(Contract.objects.entire().select_related("employee_id"), pk=pk)
    complement = ContratSocle.objects.filter(contrat=objet).first()
    formulaire = ContratForm(request.POST or None, instance=complement, contrat=objet)
    if request.method == "POST" and formulaire.is_valid():
        formulaire.save()
        messages.success(request, _("Contract details saved."))
        return redirect(_profil(objet.employee_id))
    return render(request, GABARITS + "formulaire.html", {
        "titre": _("JED contract details") + f" — {objet}",
        "formulaire": formulaire,
        "retour": _profil(objet.employee_id),
    })


@connexion_requise
def alertes(request):
    if not droits.peut_voir(request.user):
        raise PermissionDenied
    try:
        resultat, erreur = alertes_du_jour(), None
    except regles.AucunBaremeApplicable as exc:
        resultat, erreur = None, str(exc)
    genre = request.GET.get("genre", "")
    lignes = []
    if resultat is not None:
        lignes = [{"alerte": a, "libelle": LIBELLES_ALERTES[a.genre]} for a in resultat.alertes
                  if not genre or a.genre == genre]
    return render(request, GABARITS + "alertes.html", {
        "resultat": resultat,
        "erreur": erreur,
        "lignes": lignes,
        "genres": list(LIBELLES_ALERTES.items()),
        "genre": genre,
    })
