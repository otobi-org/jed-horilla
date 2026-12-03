"""Entrée « Fiches de poste » de la page Réglages, rubrique « Organisation ».

La rubrique appartient au cœur de Horilla (`base.sidebar.BaseSettings`). On y
ajoute une entrée au démarrage, sans modifier le fichier : déclarer une seconde
rubrique du même nom afficherait deux blocs « Organisation ».
"""

from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

from jed_fiches_poste.droits import menu_accessible

NOM_ADRESSE = "jed-fiches-poste-liste"


def declarer_entree():
    """Place l'entrée juste après « Postes ». Sans effet si elle y est déjà."""
    from base.sidebar import BaseSettings, job_position_accessibility

    entrees = BaseSettings.items
    if any(entree.get("jed") == NOM_ADRESSE for entree in entrees):
        return
    apres_postes = next(
        (rang + 1 for rang, entree in enumerate(entrees) if entree.get("accessibility") is job_position_accessibility),
        len(entrees),
    )
    entrees.insert(
        apres_postes,
        {
            "label": _("Job descriptions"),
            "url": reverse_lazy(NOM_ADRESSE),
            "accessibility": menu_accessible,
            "jed": NOM_ADRESSE,
        },
    )
