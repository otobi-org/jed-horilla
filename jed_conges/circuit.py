"""
Circuit de validation d'une demande de congé (section 5, décision D5).

Horilla ne sait déclencher une validation à plusieurs niveaux que par
département et par nombre de jours. JED la déclenche par type de congé : ce
module écrit lui-même les lignes de validation de Horilla
(leave.LeaveRequestConditionApproval), que les écrans de Horilla lisent.
"""

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.utils.translation import gettext as _

from employee.models import Employee
from jed_conges.controles import situation
from jed_conges.middleware import approbation_en_lot_par_l_api
from jed_conges.models import RegleTypeConge
from jed_fiches_poste.models import tout
from leave.models import LeaveRequest, LeaveRequestConditionApproval


def titulaires(intitule):
    """Les agents actifs qui occupent un poste de cet intitulé, le plus ancien dossier d'abord."""
    return tout(Employee).filter(is_active=True, employee_work_info__job_position_id__job_position=intitule).order_by("pk")


def _titulaire(niveau, employe):
    if niveau == "N1":
        responsable = getattr(situation(employe), "reporting_manager_id", None)
        return responsable if responsable and responsable.is_active else None
    poste = settings.JED_CONGES_POSTE_RH if niveau == "RH" else settings.JED_CONGES_POSTE_DIRECTEUR
    return titulaires(poste).first()


def approbateurs(demande, regle):
    """Les approbateurs dans l'ordre. Nul ne valide sa propre demande ni ne valide deux fois."""
    long = (demande.requested_days or 0) > settings.JED_CONGES_SEUIL_DIRECTEUR
    resultat = []
    for niveau in regle.niveaux(long=long):
        personne = _titulaire(niveau, demande.employee_id)
        if personne and personne != demande.employee_id and personne not in resultat:
            resultat.append(personne)
    return resultat


CHAMPS_DE_LA_DEMANDE = ("leave_type_id_id", "start_date", "end_date", "start_date_breakdown", "end_date_breakdown")


@receiver(pre_save, sender=LeaveRequest, dispatch_uid="jed_conges_demande_modifiee")
def reperer_une_demande_modifiee(sender, instance, raw=False, **_kwargs):
    """Une validation vaut pour le type et les dates validés : s'ils changent, le circuit repart."""
    instance._jed_modifiee = False
    if raw or not instance.pk or instance.status != "requested":
        return
    avant = sender._base_manager.filter(pk=instance.pk).first()
    instance._jed_modifiee = avant is not None and any(
        getattr(avant, champ) != getattr(instance, champ) for champ in CHAMPS_DE_LA_DEMANDE
    )


@receiver(post_save, sender=LeaveRequest, dispatch_uid="jed_conges_circuit")
def construire_le_circuit(sender, instance, raw=False, **_kwargs):
    if raw or instance.status not in ("requested", "rejected"):
        return
    regle = RegleTypeConge.objects.filter(type_conge_id=instance.leave_type_id_id).first()
    if regle is None:
        return  # type hors paramétrage JED : validation habituelle de Horilla
    if instance.status == "rejected":
        # Les validations d'une demande refusée ne valent plus : sans cela, un
        # chemin qui approuve sans regarder les niveaux la ferait repasser.
        LeaveRequestConditionApproval.objects.filter(leave_request_id=instance).update(is_approved=False)
        instance.__dict__.pop("_multiple_approvals_cache", None)
        return
    lignes = LeaveRequestConditionApproval.objects.filter(leave_request_id=instance)
    attendus = approbateurs(instance, regle)
    en_place = list(lignes.order_by("sequence").values_list("manager_id", flat=True))
    if en_place == [personne.pk for personne in attendus] and not getattr(instance, "_jed_modifiee", False):
        return
    # Demande nouvelle, ou modifiée : les validations déjà données valaient
    # pour une autre demande. Le circuit repart du premier niveau.
    lignes.delete()
    for rang, personne in enumerate(attendus, start=1):
        LeaveRequestConditionApproval.objects.create(sequence=rang, leave_request_id=instance, manager_id=personne)
    instance._jed_modifiee = False
    instance.__dict__.pop("_multiple_approvals_cache", None)


@receiver(pre_save, sender=LeaveRequestConditionApproval, dispatch_uid="jed_conges_ordre")
def valider_dans_l_ordre(sender, instance, raw=False, **_kwargs):
    """
    Horilla laisse un niveau valider avant le précédent, et laisse valider une
    demande déjà refusée. Pour un type paramétré par JED, un niveau ne valide
    qu'une demande en attente, et après les niveaux précédents.
    """
    if raw or not instance.pk or not instance.is_approved:
        return
    if sender.objects.filter(pk=instance.pk, is_approved=True).exists():
        return
    demande = LeaveRequest._base_manager.filter(pk=instance.leave_request_id_id).first()
    if demande is None or not RegleTypeConge.objects.filter(type_conge_id=demande.leave_type_id_id).exists():
        return
    if demande.status != "requested":
        raise PermissionDenied(_("This leave request is no longer awaiting validation."))
    en_attente = sender.objects.filter(leave_request_id=demande, sequence__lt=instance.sequence, is_approved=False)
    if en_attente.exists():
        raise PermissionDenied(_("The previous approval level has not validated this leave request yet."))


def _niveaux_en_attente(demande):
    return LeaveRequestConditionApproval.objects.filter(leave_request_id=demande, is_approved=False)


@receiver(pre_save, sender=LeaveRequest, dispatch_uid="jed_conges_cloture_prematuree")
def refuser_une_cloture_prematuree(sender, instance, raw=False, **_kwargs):
    """
    Certains chemins de Horilla approuvent sans regarder les niveaux :
    l'approbation en lot de l'API, ou l'approbation d'une demande déjà refusée.
    Pour un type paramétré par JED, une demande ne passe à « approuvée » que
    tous niveaux validés. Ce refus annule aussi ce que la vue a déjà écrit,
    solde compris (voir jed_conges/middleware.py).
    (Un administrateur valide d'abord tous les niveaux : il n'est pas bloqué.)
    """
    if raw or not instance.pk or instance.status != "approved":
        return
    avant = sender._base_manager.filter(pk=instance.pk).values_list("status", flat=True).first()
    if avant == "cancel_requested" and approbation_en_lot_par_l_api.get():
        # Le lot de l'API « approuverait » de nouveau un congé dont l'annulation
        # est demandée, et débiterait le solde une seconde fois. Horilla le
        # refuse sur ses autres chemins : l'annulation se décide d'abord.
        raise PermissionDenied(_("Decide on the pending cancellation request instead."))
    if avant in ("approved", "cancel_requested"):
        return  # déjà approuvée (ou annulation refusée) : rien ne change
    if not RegleTypeConge.objects.filter(type_conge_id=instance.leave_type_id_id).exists():
        return
    if _niveaux_en_attente(instance).exists():
        raise PermissionDenied(_("Every approval level must validate this leave request before it is approved."))
