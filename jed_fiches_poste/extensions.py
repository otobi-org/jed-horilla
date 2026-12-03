"""Branchements sur Horilla, sans modification du cœur : importé par apps.ready()."""

from django.utils.translation import gettext_lazy as _

from base.cbv.job_position import JobPositionDetailView
from employee.cbv.employee_profile import EmployeeProfileView
from horilla.inherit import HorillaViewInheritMixin
from jed_fiches_poste import views

# Onglet « Fiche de poste » de la fiche employé.
EmployeeProfileView.add_tab(
    tabs=[
        {
            "title": _("Job description"),
            "view": views.onglet_employe,
            "accessibility": "jed_fiches_poste.droits.onglet_accessible",
        },
    ]
)


class PageDuPosteAvecFiche(HorillaViewInheritMixin, JobPositionDetailView):
    """Ajoute le bloc « Fiche de poste » à la page de détail d'un poste."""

    _inherit = True

    body = [
        *JobPositionDetailView.body,
        (_("Job description"), "fiche_de_poste_col", True),
    ]
