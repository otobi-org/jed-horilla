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

Deux protections, sans modifier les fichiers du cœur :
1. au démarrage, les relations vers jed_socle rejoignent la liste des segments
   sensibles de l'export, avec le droit de voir le dossier JED ;
2. un intergiciel refuse l'export de tout modèle de jed_socle (dont les
   historiques) à qui n'a pas ce droit.
"""

from django.shortcuts import render

from jed_socle import droits

RELATIONS = ("dossier_socle", "contrat_socle", "renouvele_par")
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
        correspondance = getattr(request, "resolver_match", None)
        if correspondance is None or correspondance.view_name != EXPORT:
            return None
        application = request.GET.get("model", "").split(".")[0].strip().lower()
        if application == "jed_socle" and not droits.peut_voir(request.user):
            return render(request, "403.html", status=403)
        return None
