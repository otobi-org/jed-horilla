from functools import wraps
from io import BytesIO

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.utils.translation import gettext as _

from base.models import Department
from employee.models import Employee, EmployeeWorkInformation
from horilla.decorators import login_required
from jed_fiches_poste import droits, offres
from jed_fiches_poste.contenu import nettoyer_html
from jed_fiches_poste.forms import FichePosteForm
from jed_fiches_poste.models import FichePoste, tout

GABARITS = "jed_fiches_poste/"


def connexion_requise(vue):
    """
    Le login_required de Horilla, plus un vrai refus 403.

    Celui de Horilla transforme toute exception en page « erreur » 404 : un
    refus d'accès doit rester un 403, rendu ici avant qu'il ne l'intercepte.
    """

    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        try:
            return vue(request, *args, **kwargs)
        except PermissionDenied:
            return render(request, "403.html", status=403)

    return login_required(enveloppe)


def _exiger(utilisateur, *permissions):
    if not all(utilisateur.has_perm(permission) for permission in permissions):
        raise PermissionDenied


def _fiche_visible(request, pk):
    fiche = get_object_or_404(FichePoste, pk=pk)
    if not droits.peut_voir(request.user, fiche):
        raise PermissionDenied
    return fiche


def _erreurs(erreur):
    return " ".join(str(message) for message in erreur.messages)


def _rubriques(fiche):
    return [
        (fiche._meta.get_field(champ).verbose_name, getattr(fiche, champ))
        for champ in FichePoste.RUBRIQUES
    ]


# --- Listes -----------------------------------------------------------------


@never_cache
@connexion_requise
def depuis_reglages(request):
    """Relais de l'entrée des Réglages vers la liste des fiches.

    La colonne des réglages charge ses liens par htmx et ne garde de la réponse
    que le panneau des réglages : la liste n'en a pas. On demande donc au
    navigateur d'aller à la liste.
    """
    if request.headers.get("HX-Request") and request.headers.get("Sec-Fetch-Mode") != "navigate":
        reponse = HttpResponse()
        reponse["HX-Redirect"] = reverse("jed-fiches-poste-liste")
        return reponse
    return redirect("jed-fiches-poste-liste")


@connexion_requise
def liste(request):
    fiches = droits.fiches_visibles(request.user)
    statut = request.GET.get("statut", "")
    if statut in dict(FichePoste.STATUTS):
        fiches = fiches.filter(statut=statut)
    else:
        fiches = fiches.exclude(statut=FichePoste.ARCHIVEE)
    recherche = request.GET.get("q", "").strip()
    if recherche:
        fiches = fiches.filter(
            Q(intitule__icontains=recherche)
            | Q(intitule_court__icontains=recherche)
            | Q(reference__icontains=recherche)
        )
    departement = request.GET.get("departement", "")
    if departement.isdigit():
        fiches = fiches.filter(rattachements__poste__department_id=int(departement))
    lignes = [
        {
            "fiche": fiche,
            "nb_postes": fiche.rattachements.count(),
            "nb_agents": len(droits.agents_visibles(request.user, fiche) or []),
        }
        for fiche in fiches.distinct().order_by("reference", "-version")
    ]
    return render(
        request,
        GABARITS + "liste.html",
        {
            "lignes": lignes,
            "statuts": FichePoste.STATUTS,
            "statut": statut,
            "recherche": recherche,
            "departement": departement,
            "departements": tout(Department).order_by("department"),
            "peut_ajouter": request.user.has_perm(droits.AJOUTER),
            "peut_tout_voir": droits.peut_tout_voir(request.user),
        },
    )


@connexion_requise
def postes_sans_fiche(request):
    _exiger(request.user, droits.VOIR)
    return render(
        request,
        GABARITS + "postes_sans_fiche.html",
        {"postes": FichePoste.postes_sans_fiche()},
    )


# --- Fiche ------------------------------------------------------------------


@connexion_requise
def detail(request, pk):
    fiche = _fiche_visible(request, pk)
    rh = droits.peut_tout_voir(request.user)
    journal = []
    if rh:
        from auditlog.models import LogEntry

        journal = [
            {
                "date": entree.timestamp,
                "auteur": entree.actor,
                "action": entree.get_action_display(),
                "champs": ", ".join(sorted(entree.changes_dict.keys())),
            }
            for entree in LogEntry.objects.get_for_object(fiche).select_related("actor")[:50]
        ]
    return render(
        request,
        GABARITS + "detail.html",
        {
            "fiche": fiche,
            "rubriques": _rubriques(fiche),
            "postes": fiche.postes_rattaches().select_related("department_id"),
            "agents": droits.agents_visibles(request.user, fiche),
            "versions": fiche.versions() if rh else None,
            "journal": journal,
            "revision": fiche.revisions.filter(statut=FichePoste.BROUILLON).first() if rh else None,
            "peut_modifier": request.user.has_perm(droits.MODIFIER),
            "peut_ajouter": request.user.has_perm(droits.AJOUTER),
            "peut_valider": request.user.has_perm(droits.VALIDER),
            "peut_creer_offre": request.user.has_perm(droits.VALIDER)
            and request.user.has_perm(droits.CREER_OFFRE),
        },
    )


def _formulaire(request, fiche, titre):
    formulaire = FichePosteForm(request.POST or None, request.FILES or None, instance=fiche)
    if request.method == "POST" and formulaire.is_valid():
        try:
            fiche = formulaire.save()
        except ValidationError as erreur:
            formulaire.add_error(None, erreur)
        except IntegrityError:
            formulaire.add_error(
                None,
                _("The action could not be completed: the job description changed meanwhile. Try again."),
            )
        else:
            messages.success(request, _("Job description saved."))
            return redirect(fiche)
    return render(
        request, GABARITS + "formulaire.html", {"formulaire": formulaire, "fiche": fiche, "titre": titre}
    )


@connexion_requise
def creer(request):
    _exiger(request.user, droits.AJOUTER)
    return _formulaire(request, None, _("New job description"))


@connexion_requise
def modifier(request, pk):
    _exiger(request.user, droits.MODIFIER)
    fiche = get_object_or_404(FichePoste, pk=pk)
    if fiche.statut == FichePoste.VALIDEE:
        messages.info(
            request,
            _("A validated job description is not edited directly: create a new version."),
        )
        return redirect(fiche)
    if fiche.statut == FichePoste.ARCHIVEE:
        messages.error(request, _("An archived job description cannot be changed."))
        return redirect(fiche)
    return _formulaire(request, fiche, _("Edit job description"))


def _action(request, pk, permissions, traitement):
    """Une action en POST sur une fiche : droits, puis traitement, puis retour à la fiche."""
    _exiger(request.user, *permissions)
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    fiche = get_object_or_404(FichePoste, pk=pk)
    try:
        suite = traitement(fiche)
    except ValidationError as erreur:
        messages.error(request, _erreurs(erreur))
        suite = None
    except IntegrityError:
        messages.error(
            request,
            _("The action could not be completed: the job description changed meanwhile. Try again."),
        )
        suite = None
    return suite or redirect(fiche)


@connexion_requise
def reviser(request, pk):
    def traitement(fiche):
        revision = fiche.creer_revision()
        messages.success(request, _("New version created as a draft."))
        return redirect("jed-fiches-poste-modifier", pk=revision.pk)

    return _action(request, pk, [droits.MODIFIER], traitement)


@connexion_requise
def dupliquer(request, pk):
    def traitement(fiche):
        copie = fiche.dupliquer()
        messages.success(request, _("Job description duplicated as a draft."))
        return redirect("jed-fiches-poste-modifier", pk=copie.pk)

    return _action(request, pk, [droits.AJOUTER], traitement)


@connexion_requise
def valider(request, pk):
    def traitement(fiche):
        fiche.valider(request.user)
        messages.success(request, _("Job description validated."))

    return _action(request, pk, [droits.VALIDER], traitement)


@connexion_requise
def archiver(request, pk):
    def traitement(fiche):
        fiche.archiver()
        messages.success(request, _("Job description archived."))

    return _action(request, pk, [droits.VALIDER], traitement)


@connexion_requise
def creer_offre(request, pk):
    def traitement(fiche):
        offre = offres.creer_offre(fiche, request.user)
        messages.success(
            request,
            _("Unpublished job offer “%(titre)s” created: complete it in Recruitment, then publish it.")
            % {"titre": offre.title},
        )

    # Double exigence : valider les fiches et créer des offres dans le Recrutement.
    return _action(request, pk, [droits.VALIDER, droits.CREER_OFFRE], traitement)


@connexion_requise
def pdf(request, pk):
    from xhtml2pdf import pisa

    fiche = _fiche_visible(request, pk)
    html = render_to_string(
        GABARITS + "pdf.html",
        {
            "fiche": fiche,
            # Nettoyage strict : le moteur PDF ne doit charger aucune ressource distante.
            "rubriques": [(titre, nettoyer_html(texte)) for titre, texte in _rubriques(fiche)],
            "postes": fiche.postes_rattaches().select_related("department_id"),
        },
    )
    sortie = BytesIO()
    resultat = pisa.CreatePDF(html, dest=sortie, encoding="utf-8")
    if resultat.err:
        return HttpResponse(_("The PDF could not be generated."), status=500)
    reponse = HttpResponse(sortie.getvalue(), content_type="application/pdf")
    reponse["Content-Disposition"] = (
        f'attachment; filename="fiche-de-poste-{fiche.reference}-v{fiche.version}.pdf"'
    )
    return reponse


@connexion_requise
def fichier(request, pk):
    """
    Le fichier officiel joint à la fiche, pour qui peut voir la fiche. L'adresse
    directe du fichier reste protégée par Horilla (droit de voir toutes les fiches).
    """
    fiche = _fiche_visible(request, pk)
    if not fiche.fichier_source:
        raise Http404
    return FileResponse(
        fiche.fichier_source.open("rb"),
        as_attachment=True,
        filename=fiche.fichier_source.name.rsplit("/", 1)[-1],
    )


# --- Onglet de la fiche employé ----------------------------------------------


@connexion_requise
def onglet_employe(request, pk, *args, **kwargs):
    employe = get_object_or_404(tout(Employee), pk=pk)
    if not droits.peut_voir_onglet(request.user, employe):
        raise PermissionDenied
    info = tout(EmployeeWorkInformation).filter(employee_id=employe).first()
    poste = info.job_position_id if info else None
    fiche = FichePoste.pour_poste(
        poste, validee_seulement=not droits.peut_tout_voir(request.user)
    )
    return render(
        request,
        GABARITS + "onglet_employe.html",
        {
            "employe": employe,
            "poste": poste,
            "fiche": fiche,
            "rubriques": _rubriques(fiche) if fiche else [],
        },
    )
