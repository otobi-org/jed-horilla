"""
Correctifs de trois défauts du cœur de Horilla (deux depuis la 2.4.0, un propre
à la 2.5.0), appliqués à l'exécution,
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

3. Remise à zéro anticipée (30 décembre 2026, Horilla 2.5.0). Le bouton
   « Reset Now & Approve » de l'approbation verse tout de suite le crédit de la
   période, puis recalcule la date du prochain crédit à partir du jour même :
   la tâche planifiée verse la même période une seconde fois. Refusé pour les
   types de JED (ceux qui ont une RegleTypeConge) : leave.forecast.
   reset_now_covers répond « non », ce qui retire le bouton et fait refuser la
   requête par la vue ; leave.views._reset_to_approve ne remet rien à zéro
   (second rempart). Les autres types gardent le comportement de Horilla.
   docs/decisions/2026-12-30-remise-a-zero-anticipee.md.
"""

from leave import forecast
from leave import views as vues_conges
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


_remise_anticipee_d_origine = forecast.reset_now_covers
_remise_pour_approuver_d_origine = vues_conges._reset_to_approve


def type_jed(leave_type):
    """Le type de congé est paramétré par JED (il a une règle JED)."""
    from jed_conges.models import RegleTypeConge

    return RegleTypeConge.objects.filter(type_conge_id=getattr(leave_type, "pk", leave_type)).exists()


def remise_anticipee_si_hors_jed(available_leave, needed):
    if type_jed(available_leave.leave_type_id):
        return False
    return _remise_anticipee_d_origine(available_leave, needed)


def remise_pour_approuver_si_hors_jed(request, available_leave, leave_request):
    if type_jed(available_leave.leave_type_id):
        return None
    return _remise_pour_approuver_d_origine(request, available_leave, leave_request)


remise_pour_approuver_si_hors_jed.jed_correctif = True


def appliquer():
    if LeaveRequest.multiple_approvals is not niveaux_dans_l_ordre:
        LeaveRequest.multiple_approvals = niveaux_dans_l_ordre
    from horilla_api.api_views.leave.views import LeaveRequestRejectAPIView

    if not getattr(LeaveRequestRejectAPIView.leave_calculation, "jed_correctif", False):
        LeaveRequestRejectAPIView.leave_calculation = _recrediter_le_demandeur(LeaveRequestRejectAPIView)
    if forecast.reset_now_covers is not remise_anticipee_si_hors_jed:
        forecast.reset_now_covers = remise_anticipee_si_hors_jed
    if not getattr(vues_conges._reset_to_approve, "jed_correctif", False):
        vues_conges._reset_to_approve = remise_pour_approuver_si_hors_jed
