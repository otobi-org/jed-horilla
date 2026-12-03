from django.apps import AppConfig


class JedCongesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "jed_conges"
    verbose_name = "Congés JED"

    def ready(self):
        from jed_conges import circuit  # noqa: F401  (signaux du circuit de validation)
