"""Entrée « Fiches de poste » de la page Réglages, rubrique « Organisation ».

La rubrique appartient au cœur de Horilla (`base.sidebar.BaseSettings`). On y
ajoute une entrée au démarrage, sans modifier le fichier : déclarer une seconde
rubrique du même nom afficherait deux blocs « Organisation ».
Voir docs/decisions/2026-12-03-entree-reglages-organisation.md.
"""

import logging

from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

from jed_fiches_poste.droits import menu_accessible

journal = logging.getLogger("jed_fiches_poste")

# L'adresse passe par une vue relais : la colonne des réglages charge ses liens
# par htmx dans son propre panneau, où la liste des fiches ne tient pas.
NOM_ADRESSE = "jed-fiches-poste-reglages"


def declarer_entree():
    """Place l'entrée juste après « Postes ». Sans effet si elle y est déjà."""
    try:
        from base.sidebar import BaseSettings, job_position_accessibility

        entrees = BaseSettings.items
    except (ImportError, AttributeError):
        # Un lien de menu ne doit pas empêcher le site de démarrer après une
        # montée de version de Horilla.
        journal.warning(
            "Rubrique « Organisation » des réglages introuvable dans base.sidebar : "
            "l'entrée « Fiches de poste » n'est pas ajoutée."
        )
        return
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
