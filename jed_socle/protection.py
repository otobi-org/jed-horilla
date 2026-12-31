"""
Le dossier JED reste réservé aux RH dans l'export générique de Horilla.

L'export de Horilla (horilla_views.views.export_data, route « export-list »)
laisse le client choisir le modèle et les colonnes. Quand l'export par défaut
est ouvert (réglage « Default Export Access »), tout agent peut exporter : le
filtre ne porte que sur la société et sur une liste de segments de chemin
sensibles. Sans protection, un agent pourrait exporter les numéros IPRES ou la
situation familiale de tout le personnel, soit par Employee
(« dossier_socle__numero_ipres »), soit en demandant directement un modèle de
jed_socle.

D'autres écrans génériques prennent aussi un champ choisi par le client :
regroupement des listes (« field », « nested_fields »), tri (« orderby »),
regroupement de l'API (« groupby_field »)… ; un chemin comme
« dossier_socle__numero_ipres » y afficherait les valeurs en titres de groupe.

Protections, sans modifier les fichiers du cœur :
1. au démarrage, les relations vers jed_socle rejoignent la liste des segments
   sensibles de l'export, avec le droit de voir le dossier JED ;
2. un intergiciel refuse, à qui n'a pas ce droit, l'export de tout modèle de
   jed_socle (dont les historiques ; has_export_access de Horilla les refuse
   déjà, c'est un second verrou), et toute requête dont un nom ou une valeur
   de paramètre (GET ou POST) contient un segment qui mène au dossier JED.

Limite : l'API authentifiée par jeton n'est authentifiée qu'au niveau de la
vue ; pour l'intergiciel, l'utilisateur y est anonyme, et une telle requête
est donc refusée même pour les RH.
"""

import re

from django.shortcuts import render

from jed_socle import droits

RELATIONS = ("dossier_socle", "contrat_socle", "renouvele_par")
SEGMENT = re.compile(r"(?:^|__|[^A-Za-z0-9_])-?(" + "|".join(RELATIONS) + r")(?:__|$|[^A-Za-z0-9_])")
EXPORT = "export-list"  # nom de la route de horilla_views.views.export_data


def proteger_export():
    from horilla_views import views

    for relation in RELATIONS:
        views._EXPORT_SENSITIVE_PARTS[relation] = droits.VOIR


class ExportReserveAuxRH:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if droits.peut_voir(request.user):
            return None
        correspondance = getattr(request, "resolver_match", None)
        if correspondance is not None and correspondance.view_name == EXPORT:
            application = request.GET.get("model", "").split(".")[0].strip().lower()
            if application == "jed_socle":
                return render(request, "403.html", status=403)
        if cite_le_dossier(request):
            return render(request, "403.html", status=403)
        return None


def cite_le_dossier(request):
    """Vrai si un nom ou une valeur de paramètre contient un segment qui mène au dossier JED."""
    for parametres in (request.GET, request.POST if request.method == "POST" else {}):
        for cle in parametres:
            if SEGMENT.search(cle):
                return True
            if any(SEGMENT.search(valeur) for valeur in parametres.getlist(cle)):
                return True
    return False
