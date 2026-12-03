"""
Circuit de validation d'une demande de congé (section 5, décision D5).

Horilla ne sait déclencher une validation à plusieurs niveaux que par
département et par nombre de jours. JED la déclenche par type de congé : ce
module écrit lui-même les lignes de validation de Horilla
(leave.LeaveRequestConditionApproval), que les écrans de Horilla lisent.
"""

import contextlib

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.urls import reverse
from django.utils.translation import gettext as _
from notifications.signals import notify

from employee.models import Employee
from jed_conges.controles import situation
from jed_conges.models import RegleTypeConge
from jed_fiches_poste.models import tout
from leave.models import AvailableLeave, LeaveRequest, LeaveRequestConditionApproval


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


@receiver(post_save, sender=LeaveRequest, dispatch_uid="jed_conges_circuit")
def construire_le_circuit(sender, instance, raw=False, **_kwargs):
    if raw or instance.status != "requested":
        return
    regle = RegleTypeConge.objects.filter(type_conge_id=instance.leave_type_id_id).first()
    if regle is None:
        return  # type hors paramétrage JED : validation habituelle de Horilla
    lignes = LeaveRequestConditionApproval.objects.filter(leave_request_id=instance)
    if lignes.filter(is_approved=True).exists() or lignes.filter(is_rejected=True).exists():
        return  # la validation a commencé : le circuit ne change plus
    attendus = approbateurs(instance, regle)
    if list(lignes.order_by("sequence").values_list("manager_id", flat=True)) == [e.pk for e in attendus]:
        return
    lignes.delete()
    for rang, personne in enumerate(attendus, start=1):
        LeaveRequestConditionApproval.objects.create(sequence=rang, leave_request_id=instance, manager_id=personne)
    instance.__dict__.pop("_multiple_approvals_cache", None)


@receiver(pre_save, sender=LeaveRequestConditionApproval, dispatch_uid="jed_conges_ordre")
def valider_dans_l_ordre(sender, instance, raw=False, **_kwargs):
    """
    Horilla laisse un niveau valider avant le précédent, et clôt la demande dès
    que le dernier niveau a validé. Pour un type paramétré par JED, un niveau
    ne valide qu'après les précédents.
    """
    if raw or not instance.pk or not instance.is_approved:
        return
    if sender.objects.filter(pk=instance.pk, is_approved=True).exists():
        return
    if not RegleTypeConge.objects.filter(type_conge_id=instance.leave_request_id.leave_type_id_id).exists():
        return
    en_attente = sender.objects.filter(
        leave_request_id=instance.leave_request_id, sequence__lt=instance.sequence, is_approved=False
    )
    if en_attente.exists():
        raise PermissionDenied(_("The previous approval level has not validated this leave request yet."))


def _niveaux_en_attente(demande):
    return LeaveRequestConditionApproval.objects.filter(leave_request_id=demande, is_approved=False)


@receiver(pre_save, sender=LeaveRequest, dispatch_uid="jed_conges_cloture_prematuree")
def refuser_une_cloture_prematuree(sender, instance, raw=False, **_kwargs):
    """
    Horilla clôt la demande quand « le dernier approbateur de la liste » valide,
    et lit cette liste sans la trier : selon l'ordre rendu par la base, un
    niveau intermédiaire peut être pris pour le dernier. Pour un type paramétré
    par JED, une demande ne passe à « approuvée » que tous niveaux validés.
    (Un administrateur valide d'abord tous les niveaux : il n'est pas bloqué.)
    """
    if raw or not instance.pk or instance.status != "approved":
        return
    if not sender._base_manager.filter(pk=instance.pk, status="requested").exists():
        return
    if not RegleTypeConge.objects.filter(type_conge_id=instance.leave_type_id_id).exists():
        return
    if _niveaux_en_attente(instance).exists():
        raise PermissionDenied(_("Every approval level must validate this leave request before it is approved."))


@receiver(post_save, sender=LeaveRequestConditionApproval, dispatch_uid="jed_conges_cloture")
def clore_apres_le_dernier_niveau(sender, instance, raw=False, **_kwargs):
    """
    Pendant du contrôle précédent : quand le dernier niveau a validé, la
    demande est approuvée et le solde débité ici, comme le fait Horilla
    (report d'abord, puis jours de l'année). Si Horilla clôt aussi la demande
    dans la même requête, il réécrit les mêmes valeurs : rien n'est débité
    deux fois.
    """
    if raw or not instance.is_approved:
        return
    demande = LeaveRequest._base_manager.filter(pk=instance.leave_request_id_id, status="requested").first()
    if demande is None or _niveaux_en_attente(demande).exists():
        return
    if not RegleTypeConge.objects.filter(type_conge_id=demande.leave_type_id_id).exists():
        return
    solde = AvailableLeave._base_manager.filter(
        employee_id=demande.employee_id_id, leave_type_id=demande.leave_type_id_id
    ).first()
    jours = demande.requested_days or 0
    if solde is None or solde.available_days + solde.carryforward_days < jours:
        return  # Horilla refuse lui aussi d'approuver sans solde suffisant
    if jours > solde.carryforward_days:
        reste = jours - solde.carryforward_days
        demande.approved_carryforward_days = solde.carryforward_days
        solde.carryforward_days = 0
        solde.available_days -= reste
        demande.approved_available_days = reste
    else:
        solde.carryforward_days -= jours
        demande.approved_carryforward_days = jours
    demande.status = "approved"
    demande.save()
    solde.save()
    with contextlib.suppress(Exception):
        notify.send(
            instance.manager_id,
            recipient=demande.employee_id.employee_user_id,
            verb="Your Leave request has been approved",
            icon="people-circle",
            redirect=reverse("user-request-view") + f"?id={demande.id}",
        )
