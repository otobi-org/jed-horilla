"""
Correctif d'un défaut du cœur de Horilla 2.4.0, appliqué à l'exécution, sans
modifier un fichier du cœur. À FAIRE APPROUVER PAR LE CHEF DE PROJET avant
fusion (CLAUDE.md, règles 1 et 6) : docs/decisions/2026-12-03-ordre-des-niveaux-de-validation.md.

Le défaut : LeaveRequest.multiple_approvals() (leave/models.py) lit les
niveaux de validation d'une demande sans les trier, et les vues d'approbation
(leave/views.py, horilla_api/api_views/leave/views.py) clôturent la demande
quand « le dernier de la liste » valide. Sous PostgreSQL, l'ordre des lignes
change après chaque validation : le vrai dernier niveau peut ne pas clore la
demande, et un niveau intermédiaire peut la clore.

Le correctif : la liste est rendue dans l'ordre des niveaux. Il vaut pour tous
les types de congé, y compris hors paramétrage JED. À retirer quand le cœur
triera lui-même (une ligne : order_by("sequence")).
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


def appliquer():
    if LeaveRequest.multiple_approvals is not niveaux_dans_l_ordre:
        LeaveRequest.multiple_approvals = niveaux_dans_l_ordre
