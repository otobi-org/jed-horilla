"""
Qui voit quelle fiche de poste.

- Avec le droit « voir » (groupes RH et Responsable RH) : toutes les fiches.
- Sinon : les fiches validées du poste de l'agent et des postes de son équipe,
  c'est-à-dire de tous les niveaux en dessous de lui, en lecture seule.
"""

from employee.models import Employee, EmployeeWorkInformation
from jed_fiches_poste.models import FichePoste, tout

VOIR = "jed_fiches_poste.view_ficheposte"
AJOUTER = "jed_fiches_poste.add_ficheposte"
MODIFIER = "jed_fiches_poste.change_ficheposte"
VALIDER = "jed_fiches_poste.valider_ficheposte"
CREER_OFFRE = "recruitment.add_recruitment"


def employe_de(utilisateur):
    if not getattr(utilisateur, "is_authenticated", False):
        return None
    return tout(Employee).filter(employee_user_id=utilisateur).first()


def peut_tout_voir(utilisateur):
    return utilisateur.has_perm(VOIR)


def equipe(employe):
    """
    Identifiants des agents actifs sous un responsable, à tous les niveaux :
    ses subordonnés directs, les leurs, et ainsi de suite.
    """
    if employe is None:
        return set()
    trouves, a_visiter = set(), {employe.pk}
    while a_visiter:
        suivants = set(
            tout(EmployeeWorkInformation)
            .filter(reporting_manager_id__in=a_visiter, employee_id__is_active=True)
            .values_list("employee_id", flat=True)
        )
        # Une boucle dans la hiérarchie ne doit ni tourner sans fin ni placer
        # le responsable dans sa propre équipe.
        a_visiter = suivants - trouves - {employe.pk}
        trouves |= a_visiter
    return trouves


def est_responsable(employe):
    return bool(equipe(employe))


def _postes_visibles(employe):
    """Le poste de l'agent et ceux des agents dont il est le responsable."""
    if employe is None:
        return []
    postes = set(
        tout(EmployeeWorkInformation)
        .filter(employee_id__in=equipe(employe))
        .values_list("job_position_id", flat=True)
    )
    postes.add(
        tout(EmployeeWorkInformation)
        .filter(employee_id=employe)
        .values_list("job_position_id", flat=True)
        .first()
    )
    postes.discard(None)
    return postes


def fiches_visibles(utilisateur):
    if peut_tout_voir(utilisateur):
        return FichePoste.objects.all()
    return FichePoste.objects.filter(
        statut=FichePoste.VALIDEE,
        rattachements__en_vigueur=True,
        rattachements__poste_id__in=_postes_visibles(employe_de(utilisateur)),
    ).distinct()


def peut_voir(utilisateur, fiche):
    return fiches_visibles(utilisateur).filter(pk=fiche.pk).exists()


def peut_voir_agents(utilisateur):
    """La liste des agents d'une fiche : RH et responsables seulement."""
    return peut_tout_voir(utilisateur) or est_responsable(employe_de(utilisateur))


def agents_visibles(utilisateur, fiche):
    """
    Les agents d'une fiche que l'utilisateur peut voir : tous pour les RH,
    ceux de son équipe pour un responsable, aucune liste pour un agent.
    """
    if peut_tout_voir(utilisateur):
        return fiche.agents()
    moi = employe_de(utilisateur)
    membres = equipe(moi)
    if not membres:
        return None
    return fiche.agents().filter(pk__in=membres)


def peut_voir_onglet(utilisateur, employe):
    """L'onglet de la fiche employé : l'agent lui-même, ses responsables à tous les niveaux, les RH."""
    if employe is None:
        return False
    if peut_tout_voir(utilisateur) or employe.employee_user_id_id == utilisateur.pk:
        return True
    moi = employe_de(utilisateur)
    return employe.pk in equipe(moi)


def onglet_accessible(request, instance=None, user_perms=None, *args, **kwargs):
    """Fonction d'accès de l'onglet, au format attendu par EmployeeProfileView."""
    return peut_voir_onglet(request.user, instance)


def menu_accessible(request, menu=None, user_perms=None, *args, **kwargs):
    """Le menu : RH et responsables. Un agent trouve sa fiche sur son profil."""
    return peut_voir_agents(request.user)


def menu_rh_accessible(request, menu=None, user_perms=None, *args, **kwargs):
    return peut_tout_voir(request.user)
