"""Entrée « Fiches de poste » du menu latéral de Horilla."""

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

MENU = _("Job descriptions")
IMG_SRC = "images/ui/job-position.png"
ACCESSIBILITY = "jed_fiches_poste.droits.menu_accessible"

SUBMENUS = [
    {
        "menu": _("Job descriptions"),
        "redirect": reverse("jed-fiches-poste-liste"),
        "accessibility": "jed_fiches_poste.droits.menu_accessible",
    },
    {
        "menu": _("Job positions without a job description"),
        "redirect": reverse("jed-fiches-poste-sans-fiche"),
        "accessibility": "jed_fiches_poste.droits.menu_rh_accessible",
    },
]
