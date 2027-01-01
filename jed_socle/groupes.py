"""Droits de jed_socle donnés aux groupes « RH » et « Responsable RH »."""

CODES = [
    f"{action}_{modele}"
    for modele in ("dossiersocle", "contratsocle")
    for action in ("view", "add", "change")
] + [
    f"{action}_{modele}"
    for modele in ("typepiece", "convention", "categorie", "echelon", "typecontrat", "baremeparts", "limitescontrat")
    for action in ("view", "add", "change")
]
GROUPES = {"RH": CODES, "Responsable RH": CODES}


def creer_groupes(sender, **kwargs):
    """
    Après la migration : crée les groupes s'ils manquent et leur ajoute les
    droits de jed_socle. Ne retire jamais rien à un groupe existant.
    """
    from django.contrib.auth.management import create_permissions
    from django.contrib.auth.models import Group, Permission

    create_permissions(sender, verbosity=0)
    for nom, codes in GROUPES.items():
        groupe, _cree = Group.objects.get_or_create(name=nom)
        groupe.permissions.add(*Permission.objects.filter(content_type__app_label="jed_socle", codename__in=codes))
