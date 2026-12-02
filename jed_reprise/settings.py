"""
Réglages pour lancer les commandes de reprise sans modifier le cœur de Horilla.

    python manage.py jed_reprise_employes --settings=jed_reprise.settings ...

Reprend les réglages de Horilla tels quels et ajoute seulement ce module.
"""

from horilla.settings import *  # noqa: F401,F403
from horilla.settings import INSTALLED_APPS as _APPS_HORILLA

INSTALLED_APPS = [*_APPS_HORILLA, "jed_reprise"]
