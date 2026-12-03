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
from horilla.settings import INSTALLED_APPS, SIDEBARS

APPLICATIONS_JED = [
    "jed_fiches_poste",
    "jed_politiques",
]

# Les listes sont complétées sur place, sans en créer de nouvelles : des
# applications de Horilla (horilla_api, geofencing…) ajoutent elles-mêmes des
# entrées à ces listes au chargement, et une copie les perdrait.
INSTALLED_APPS += [app for app in APPLICATIONS_JED if app not in INSTALLED_APPS]

# Applications JED qui ajoutent une entrée au menu latéral.
SIDEBARS += [app for app in ["jed_fiches_poste"] if app not in SIDEBARS]

# Pendant les tests, les fichiers joints vont dans un dossier temporaire : le
# dossier media/ de ce répertoire est celui que sert l'application.
import sys  # noqa: E402

if sys.argv[1:2] == ["test"]:  # la sous-commande, pas un argument qui vaudrait « test »
    import atexit
    import shutil
    import tempfile

    MEDIA_ROOT = tempfile.mkdtemp(prefix="jed-tests-media-")
    atexit.register(shutil.rmtree, MEDIA_ROOT, ignore_errors=True)
