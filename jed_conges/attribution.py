"""
Règle d'attribution des types de congé (section 7, décision D2), partagée par la
commande jed_conges_attribution et par l'import du personnel (jed_reprise).

types_dus dit quels types reviennent à un agent à une date ; attribuer crée un
droit comme la commande l'a toujours fait ; recalculer aligne les droits d'agents
dont la population a changé (import du personnel, décision du 1er janvier 2027) :
il retire les droits qui ne sont plus dus, sauf si l'agent a une demande sur ce
type, puis attribue les droits dus qui manquent.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings

from jed_conges import parametres
from jed_conges.controles import a_l_anciennete, date_d_entree
from jed_conges.models import RegleTypeConge
from jed_fiches_poste.models import tout
from leave.models import AvailableLeave, LeaveRequest


@dataclass
class Droits:
    dus: list  # règles (RegleTypeConge) dues à l'agent
    hors_champ: str | None = None  # type d'emploi hors du champ des congés
    date_manquante: bool = False
    trop_recent: bool = False


def regles_parametrees():
    return list(RegleTypeConge.objects.select_related("type_conge").order_by("code"))


def types_dus(agent, regles, jour):
    info = getattr(agent, "employee_work_info", None)
    emploi = getattr(getattr(info, "employee_type_id", None), "employee_type", None)
    if emploi in set(settings.JED_CONGES_TYPES_EMPLOI):
        ouverts = regles
    elif emploi in set(settings.JED_CONGES_TYPES_EMPLOI_STAGIAIRES):
        ouverts = [regle for regle in regles if regle.stagiaires]
    else:
        return Droits(dus=[], hors_champ=emploi or "(sans type d'emploi)")
    droits = Droits(dus=[])
    for regle in ouverts:
        if regle.sexe == "F" and agent.gender != "female":
            continue
        if regle.date_entree and date_d_entree(agent) is None:
            droits.date_manquante = True
            continue
        if regle.anciennete_mois and not a_l_anciennete(agent, regle.anciennete_mois, jour):
            droits.trop_recent = True
            continue
        droits.dus.append(regle)
    return droits


def attribuer(agent, conge, jour):
    """Crée le droit : un type acquis en fin de mois part de zéro, sauf le dernier jour du mois."""
    en_fin_de_mois = conge.reset and conge.reset_based == "monthly" and conge.reset_day == "last day"
    dernier_jour_du_mois = (jour + timedelta(days=1)).month != jour.month
    AvailableLeave(
        employee_id=agent,
        leave_type_id=conge,
        available_days=0 if en_fin_de_mois and not dernier_jour_du_mois else conge.total_days,
        assigned_date=jour,
    ).save()


def recalculer(agents, jour):
    """Aligne les droits des agents donnés sur ce qui leur est dû ; rend un bilan par effet."""
    jour = max(jour, parametres.demarrage())
    regles = regles_parametrees()
    geres = {regle.type_conge_id: regle for regle in regles}
    bilan = Counter({"attribués": 0, "retirés": 0, "gardés (demande existante)": 0})
    for agent in agents:
        agent = tout(type(agent)).select_related("employee_work_info__employee_type_id").get(pk=agent.pk)
        dus = {regle.type_conge_id for regle in types_dus(agent, regles, jour).dus} if agent.is_active else set()
        for droit in tout(AvailableLeave).filter(employee_id=agent, leave_type_id__in=list(geres)):
            # leave_type_id est la clé étrangère (l'objet) ; leave_type_id_id son identifiant.
            if droit.leave_type_id_id in dus:
                continue
            if tout(LeaveRequest).filter(employee_id=agent, leave_type_id=droit.leave_type_id_id).exists():
                bilan["gardés (demande existante)"] += 1
                continue
            droit.delete()
            bilan["retirés"] += 1
        en_place = set(tout(AvailableLeave).filter(employee_id=agent).values_list("leave_type_id", flat=True))
        for type_id in dus - en_place:
            attribuer(agent, geres[type_id].type_conge, jour)
            bilan["attribués"] += 1
    return bilan
