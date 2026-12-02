"""
Réglages des tests de jed_reprise : base SQLite jetable.

Le compte PostgreSQL de l'application n'a pas le droit de créer une base de
test ; SQLite évite de lui donner ce droit sur le serveur.

    python manage.py test jed_reprise --settings=jed_reprise.settings_tests
"""

from jed_reprise.settings import *  # noqa: F401,F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
