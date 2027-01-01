from django.apps import AppConfig
from django.db.models.signals import post_migrate


class JedSocleConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "jed_socle"
    verbose_name = "Dossier sénégalais JED"

    def ready(self):
        from django.urls import include, path

        from horilla.urls import urlpatterns
        from jed_socle import extensions  # noqa: F401
        from jed_socle.groupes import creer_groupes

        urlpatterns.append(path("dossier-jed/", include("jed_socle.urls")))
        post_migrate.connect(creer_groupes, sender=self)

        from jed_socle.models import brancher_suppressions

        brancher_suppressions()
