"""Entrée « Dossier JED » du menu latéral de Horilla."""

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

MENU = _("JED records")
IMG_SRC = "images/ui/employees.svg"
ACCESSIBILITY = "jed_socle.droits.menu_accessible"

SUBMENUS = [
    {
        "menu": _("Contract alerts"),
        "redirect": reverse("jed-socle-alertes"),
        "accessibility": "jed_socle.droits.menu_accessible",
    },
]
