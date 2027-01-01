"""
Second verrou sur l'export générique de Horilla.

La protection principale du dossier JED est la cloison décrite dans
jed_socle/models.py : aucune table de Horilla n'a de relation vers jed_socle,
donc aucun chemin de champ choisi par le client ne peut l'atteindre depuis un
modèle de Horilla.

Reste l'export direct d'un modèle de jed_socle (route « export-list », qui
laisse le client choisir le modèle). Horilla le refuse déjà à tous
(has_export_access n'accepte que les applications de _EXPORTABLE_APP_LABELS) ;
cet intergiciel le refuse aussi, au cas où cette liste changerait, à qui n'a
pas le droit de voir le dossier JED.
"""

from django.shortcuts import render

from jed_socle import droits

EXPORT = "export-list"  # nom de la route de horilla_views.views.export_data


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
