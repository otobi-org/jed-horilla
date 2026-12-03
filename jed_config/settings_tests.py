"""
Réglages des tests rapides : mêmes réglages que jed_config.settings, sur une
base SQLite en mémoire. La base de référence reste PostgreSQL : avant toute
livraison, la suite est rejouée avec jed_config.settings.

    ./venv/bin/python manage.py test jed_fiches_poste --settings=jed_config.settings_tests
"""

from jed_config.settings import *  # noqa: F401,F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
