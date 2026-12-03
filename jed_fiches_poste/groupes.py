"""Groupes « RH » et « Responsable RH » et leurs droits sur les fiches de poste."""

GROUPES = {
    "RH": ["view_ficheposte", "add_ficheposte", "change_ficheposte"],
    "Responsable RH": [
        "view_ficheposte",
        "add_ficheposte",
        "change_ficheposte",
        "valider_ficheposte",
    ],
}


def creer_groupes(sender, **kwargs):
    """
    Après la migration : crée les deux groupes s'ils manquent et leur ajoute
    les droits de l'application. Ne retire jamais rien à un groupe existant.
    """
    from django.contrib.auth.management import create_permissions
    from django.contrib.auth.models import Group, Permission

    create_permissions(sender, verbosity=0)
    for nom, codes in GROUPES.items():
        groupe, _cree = Group.objects.get_or_create(name=nom)
        groupe.permissions.add(
            *Permission.objects.filter(
                content_type__app_label="jed_fiches_poste", codename__in=codes
            )
        )
