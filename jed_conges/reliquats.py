"""
Reliquat antérieur au démarrage des congés (section 8 du document de référence).

Le solde du type « saisi par les RH » (table des types, colonne saisie_rh) ne
s'écrit que par saisir() : auteur membre du groupe des RH, pièce validée par
l'agent, historique (SaisieReliquat). Les écrans de Horilla ne le modifient pas.
"""

import threading
from contextlib import contextmanager
from datetime import date

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils.translation import gettext as _

from jed_conges.controles import date_d_entree, situation
from jed_conges.models import RegleTypeConge, SaisieReliquat
from jed_fiches_poste.models import tout
from leave.models import AvailableLeave, LeaveRequest

_contexte = threading.local()
EN_ATTENTE = ("requested",)


def regle_du_reliquat():
    return RegleTypeConge.objects.filter(saisie_rh=True).select_related("type_conge").first()


def peut_saisir(utilisateur):
    """Les membres du groupe des RH (réglage JED_CONGES_GROUPE_RH) et les administrateurs."""
    if utilisateur is None or not getattr(utilisateur, "is_authenticated", False):
        return False
    if utilisateur.is_superuser:
        return True
    return utilisateur.groups.filter(name=settings.JED_CONGES_GROUPE_RH).exists()


@contextmanager
def _saisie_en_cours():
    _contexte.active = True
    try:
        yield
    finally:
        _contexte.active = False


def a_droit(employe, regle):
    """None si l'agent peut recevoir un reliquat, sinon la raison du refus."""
    info = situation(employe)
    emploi = getattr(getattr(info, "employee_type_id", None), "employee_type", None)
    if emploi not in settings.JED_CONGES_TYPES_EMPLOI:
        return _("This employee is not entitled to leave (employment type).")
    if regle.date_entree and date_d_entree(employe) is None:
        return _("The joining date of this employee is not recorded: the carry-over waits for it.")
    return None


def saisir(employe, jours, piece, auteur):
    """Fixe le reliquat restant de l'agent à « jours » et en garde la trace."""
    if not peut_saisir(auteur):
        raise PermissionDenied
    regle = regle_du_reliquat()
    if regle is None:
        raise ValidationError(_("No leave type is set up for carry-over: run jed_conges_parametrage."))
    if jours is None or jours < 0:
        raise ValidationError(_("The carry-over cannot be negative."))
    if not piece:
        raise ValidationError(_("The document validated by the employee is required."))
    refus = a_droit(employe, regle)
    if refus:
        raise ValidationError(refus)
    conge = regle.type_conge
    with transaction.atomic():
        solde = tout(AvailableLeave).select_for_update().filter(employee_id=employe, leave_type_id=conge).first()
        if solde is None:
            solde = AvailableLeave(
                employee_id=employe,
                leave_type_id=conge,
                available_days=0,
                assigned_date=max(date.today(), settings.JED_CONGES_DEMARRAGE),
            )
        avant = round((solde.available_days or 0) + (solde.carryforward_days or 0), 3)
        solde.available_days, solde.carryforward_days = jours, 0
        solde._change_reason = "Saisie du reliquat par les RH"
        with _saisie_en_cours():
            solde.save()
        return SaisieReliquat.objects.create(
            employe=employe, type_conge=conge, avant=avant, apres=jours, piece=piece, auteur=auteur
        )


def controler_solde(solde):
    """Refuse qu'un écran de Horilla change le solde d'un type saisi par les RH."""
    if getattr(_contexte, "active", False) or not solde.leave_type_id_id:
        return
    if not RegleTypeConge.objects.filter(type_conge_id=solde.leave_type_id_id, saisie_rh=True).exists():
        return
    en_base = tout(AvailableLeave).filter(pk=solde.pk).first() if solde.pk else None
    avant = (en_base.available_days, en_base.carryforward_days) if en_base else (0, 0)
    if (solde.available_days or 0, solde.carryforward_days or 0) != avant:
        raise ValidationError(
            _("This balance is only entered by HR, from the carry-over screen, with the validated document."),
            code="jed_reliquat_rh",
        )


def restant_a_poser(employe, code):
    """
    Jours des types à consommer avant le type « code » que l'agent n'a pas
    encore posés : solde, moins les demandes en attente.
    """
    reste = 0
    for regle in RegleTypeConge.objects.filter(consomme_avant=code).exclude(code=code):
        solde = tout(AvailableLeave).filter(employee_id=employe, leave_type_id=regle.type_conge_id).first()
        if solde is None:
            continue
        poses = (
            tout(LeaveRequest)
            .filter(employee_id=employe, leave_type_id=regle.type_conge_id, status__in=EN_ATTENTE)
            .aggregate(jours=Sum("requested_days"))["jours"]
            or 0
        )
        reste += max(round((solde.available_days or 0) + (solde.carryforward_days or 0) - poses, 3), 0)
    return reste
