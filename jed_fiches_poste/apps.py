from django.apps import AppConfig
from django.db.models.signals import post_migrate


class JedFichesPosteConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "jed_fiches_poste"
    verbose_name = "Fiches de poste JED"

    def ready(self):
        from auditlog.registry import auditlog
        from django.urls import include, path

        from horilla.urls import urlpatterns
        from jed_fiches_poste import extensions  # noqa: F401
        from jed_fiches_poste.groupes import creer_groupes
        from jed_fiches_poste.models import FichePoste, RattachementPoste

        # Adresses : même branchement que les applications de Horilla.
        urlpatterns.append(path("fiches-poste/", include("jed_fiches_poste.urls")))

        # Trace « qui, quand, quoi » de chaque modification d'une fiche.
        for modele in (FichePoste, RattachementPoste):
            if not auditlog.contains(modele):
                auditlog.register(modele)

        # Entrée de la page Réglages, rubrique « Organisation ».
        from jed_fiches_poste.reglages import declarer_entree

        declarer_entree()

        post_migrate.connect(creer_groupes, sender=self)
