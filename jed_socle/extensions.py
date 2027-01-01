"""Branchements sur Horilla, sans modification du cœur : importé par apps.ready()."""

from django.utils.translation import gettext_lazy as _

from employee.cbv.employee_profile import EmployeeProfileView
from jed_socle import views

# Onglet « Dossier JED » de la fiche employé.
EmployeeProfileView.add_tab(
    tabs=[
        {
            "title": _("JED record"),
            "view": views.onglet_socle,
            "accessibility": "jed_socle.droits.onglet_accessible",
        },
    ]
)
