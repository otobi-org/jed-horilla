"""Entrée « Reliquats de congé » du menu latéral de Horilla, pour le groupe des RH."""

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

MENU = _("Leave carry-over")
IMG_SRC = "images/ui/leave.svg"
ACCESSIBILITY = "jed_conges.views.menu_accessible"

SUBMENUS = [
    {
        "menu": _("Carry-over before the start date"),
        "redirect": reverse("jed-conges-reliquats"),
        "accessibility": "jed_conges.views.menu_accessible",
    },
]
