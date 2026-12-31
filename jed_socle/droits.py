"""
Qui voit et modifie le dossier JED.

Pour cette première tâche, le dossier est réservé aux RH (groupes « RH » et
« Responsable RH », par leurs droits sur DossierSocle) : ni l'agent ni son
responsable ne le voient. La répartition plus fine viendra avec la tâche TR-04.
"""

VOIR = "jed_socle.view_dossiersocle"
MODIFIER = ("jed_socle.add_dossiersocle", "jed_socle.change_dossiersocle")
MODIFIER_CONTRAT = ("jed_socle.add_contratsocle", "jed_socle.change_contratsocle")


def peut_voir(utilisateur):
    return bool(getattr(utilisateur, "is_authenticated", False)) and utilisateur.has_perm(VOIR)


def peut_modifier(utilisateur):
    return peut_voir(utilisateur) and all(utilisateur.has_perm(p) for p in MODIFIER)


def peut_modifier_contrat(utilisateur):
    return peut_voir(utilisateur) and all(utilisateur.has_perm(p) for p in MODIFIER_CONTRAT)


def onglet_accessible(request, instance=None, user_perms=None, *args, **kwargs):
    """Fonction d'accès de l'onglet, au format attendu par EmployeeProfileView."""
    return peut_voir(request.user)


def menu_accessible(request, menu=None, user_perms=None, *args, **kwargs):
    return peut_voir(request.user)
