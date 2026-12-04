"""
Correctifs de deux défauts du cœur de Horilla 2.4.0, appliqués à l'exécution,
sans modifier un fichier du cœur. Approuvés par le chef de projet (CLAUDE.md,
règles 1 et 6) : docs/decisions/2026-12-03-ordre-des-niveaux-de-validation.md
et docs/decisions/2026-12-04-refus-de-conge-par-l-api.md. À retirer quand le
cœur sera corrigé.

1. Ordre des niveaux (3 décembre 2026). LeaveRequest.multiple_approvals()
   (leave/models.py) lit les niveaux de validation d'une demande sans les
   trier, et les vues d'approbation clôturent la demande quand « le dernier de
   la liste » valide. Sous PostgreSQL, l'ordre des lignes change après chaque
   validation. La liste est rendue dans l'ordre des niveaux, pour tous les
   types de congé. Dans le cœur : une ligne, order_by("sequence").

2. Refus par l'API (4 décembre 2026). LeaveRequestRejectAPIView.put
   (horilla_api/api_views/leave/views.py) recrédite le solde de l'agent qui
   refuse, au lieu de celui du demandeur ; si celui qui refuse n'a pas ce type
   de congé, l'API répond par une erreur. Le solde recrédité est celui du
   demandeur. Dans le cœur : passer leave_request.employee_id.
"""

from leave.models import LeaveRequest

_d_origine = LeaveRequest.multiple_approvals


def niveaux_dans_l_ordre(self, *args, **kwargs):
    resultat = _d_origine(self, *args, **kwargs)
    if resultat and not resultat.get("jed_dans_l_ordre"):
        lignes = sorted(resultat["approvals"], key=lambda ligne: (ligne.sequence, ligne.pk))
        resultat["approvals"] = lignes
        resultat["managers"] = [ligne.manager_id for ligne in lignes]
        resultat["jed_dans_l_ordre"] = True
    return resultat


def _recrediter_le_demandeur(vue):
    d_origine = vue.leave_calculation

    def leave_calculation(self, leave_request, employee_id):
        return d_origine(self, leave_request, leave_request.employee_id)

    leave_calculation.jed_correctif = True
    return leave_calculation


def appliquer():
    if LeaveRequest.multiple_approvals is not niveaux_dans_l_ordre:
        LeaveRequest.multiple_approvals = niveaux_dans_l_ordre
    from horilla_api.api_views.leave.views import LeaveRequestRejectAPIView

    if not getattr(LeaveRequestRejectAPIView.leave_calculation, "jed_correctif", False):
        LeaveRequestRejectAPIView.leave_calculation = _recrediter_le_demandeur(LeaveRequestRejectAPIView)
