"""
Réglages de JED : ceux de Horilla, plus les applications JED.

Le cœur de Horilla n'est pas modifié. Ce module s'utilise par la variable
d'environnement DJANGO_SETTINGS_MODULE, que manage.py, wsgi.py et asgi.py
respectent (ils ne posent « horilla.settings » que par défaut) :

    export DJANGO_SETTINGS_MODULE=jed_config.settings
    ./venv/bin/python manage.py check

ou, pour une seule commande : ``manage.py <commande> --settings=jed_config.settings``.
La mise en service (unités systemd, Docker) est décrite dans
docs/procedures/reglages-jed.md.
"""

from horilla.settings import *  # noqa: F401,F403
from horilla.settings import INSTALLED_APPS as _APPS_HORILLA
from horilla.settings import SIDEBARS as _MENUS_HORILLA

APPLICATIONS_JED = [
    "jed_fiches_poste",
]

INSTALLED_APPS = [*_APPS_HORILLA, *APPLICATIONS_JED]

# Applications JED qui ajoutent une entrée au menu latéral.
SIDEBARS = [*_MENUS_HORILLA, "jed_fiches_poste"]
