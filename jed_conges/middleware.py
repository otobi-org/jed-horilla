"""
Les décisions sur une demande de congé (approbation, refus, en lot, par les
écrans ou par l'API) s'exécutent dans une transaction.

Les vues de Horilla enregistrent le solde et la demande l'un après l'autre,
sans transaction, et pas dans le même ordre selon le chemin. Quand
jed_conges refuse une décision (niveau hors de son tour, clôture avant le
dernier niveau), tout ce que la vue a déjà écrit doit être annulé : sans
cela, un solde resterait débité pour une demande non approuvée.
"""

from django.db import transaction

VUES = {
    ("leave.views", "leave_request_approve"),
    ("leave.views", "leave_request_bulk_approve"),
    ("leave.views", "leave_request_cancel"),
    ("leave.views", "leave_bulk_reject"),
    ("horilla_api.api_views.leave.views", "LeaveRequestApproveAPIView"),
    ("horilla_api.api_views.leave.views", "LeaveRequestRejectAPIView"),
    ("horilla_api.api_views.leave.views", "LeaveRequestBulkApproveDeleteAPIview"),
}


class DecisionsDeCongeEnTransaction:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        cible = getattr(view_func, "cls", view_func)  # vue de l'API : la classe
        if (getattr(cible, "__module__", None), getattr(cible, "__name__", None)) not in VUES:
            return None
        # Une exception annule la transaction. Les vues de Horilla et l'API
        # transforment souvent l'exception en réponse d'erreur : une réponse
        # d'erreur annule donc aussi ce que la vue a écrit.
        with transaction.atomic():
            reponse = view_func(request, *view_args, **view_kwargs)
            if reponse.status_code >= 400:
                transaction.set_rollback(True)
        return reponse
