"""Contrôles de JED à la demande de congé, en plus de ceux de Horilla."""

from datetime import date

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _

from employee.models import EmployeeWorkInformation
from horilla import horilla_middlewares
from jed_fiches_poste.models import tout
from jed_conges.models import RegleTypeConge

DROIT_DE_PASSER_OUTRE = "leave.change_leaverequest"


def situation(employe):
    """
    La situation professionnelle de l'agent, relue dans la base : l'objet
    employé peut en garder en mémoire une version antérieure.
    """
    return tout(EmployeeWorkInformation).filter(employee_id=employe).first()


def date_d_entree(employe):
    return getattr(situation(employe), "date_joining", None)


def a_l_anciennete(employe, mois, au):
    """Vrai, faux, ou None si la date d'entrée n'est pas connue."""
    entree = date_d_entree(employe)
    if entree is None:
        return None
    return entree + relativedelta(months=mois) <= au


def _saisie_par_les_rh():
    requete = getattr(horilla_middlewares._thread_locals, "request", None)
    utilisateur = getattr(requete, "user", None)
    if utilisateur is None:
        return False
    return bool(utilisateur.is_superuser or utilisateur.has_perm(DROIT_DE_PASSER_OUTRE))


def controler_demande(demande):
    if not demande.leave_type_id_id or not demande.employee_id_id or not demande.start_date:
        return
    regle = RegleTypeConge.objects.filter(type_conge_id=demande.leave_type_id_id).first()
    if regle is None:
        return
    employe = demande.employee_id

    if regle.anciennete_mois:
        _exiger_l_anciennete(employe, regle.anciennete_mois, demande.start_date, "jed_anciennete")
    if regle.jouissance_mois and getattr(settings, "JED_CONGES_PRISE_ANTICIPEE", "oui") == "non":
        _exiger_l_anciennete(employe, regle.jouissance_mois, demande.start_date, "jed_prise_anticipee")

    if demande._state.adding:
        from jed_conges.reliquats import restant_a_poser

        reste = restant_a_poser(employe, regle.code)
        if reste > 0:
            raise ValidationError(
                _(
                    "%(jours)s day(s) of carry-over remain: request them first, "
                    "with the carry-over leave type, before this leave type."
                )
                % {"jours": f"{reste:g}"},
                code="jed_reliquat_d_abord",
            )

    delai = getattr(settings, "JED_CONGES_DELAI_DEMANDE", 0)
    if regle.delai_demande and delai and demande._state.adding and not _saisie_par_les_rh():
        if (demande.start_date - date.today()).days < delai:
            raise ValidationError(
                _("This leave must be requested at least %(jours)s days before it starts. Please contact HR.")
                % {"jours": delai},
                code="jed_delai",
            )


def _exiger_l_anciennete(employe, mois, au, code):
    acquise = a_l_anciennete(employe, mois, au)
    if acquise is None:
        raise ValidationError(
            _("The joining date of this employee is not recorded: the seniority cannot be checked. Please contact HR."),
            code="jed_anciennete_inconnue",
        )
    if not acquise:
        raise ValidationError(
            _("This leave type requires %(mois)s months of seniority at the start date.") % {"mois": mois},
            code=code,
        )
