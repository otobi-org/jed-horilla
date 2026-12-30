from django.apps import AppConfig


class JedCongesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "jed_conges"
    verbose_name = "Congés JED"

    def ready(self):
        from django.urls import include, path

        from horilla.urls import urlpatterns
        from jed_conges import circuit  # noqa: F401  (signaux du circuit de validation)

        # Adresses : même branchement que les applications de Horilla.
        urlpatterns.append(path("conges/", include("jed_conges.urls")))
        from jed_conges import correctif_coeur

        correctif_coeur.appliquer()
