"""
Lecture de la base pour les règles pures : parts d'un agent à une date,
alertes de contrat du jour.
"""

from dataclasses import dataclass, field
from datetime import date

from jed_socle import regles
from jed_socle.models import BaremeParts, ContratSocle, LimitesContrat


@dataclass
class PartsDuJour:
    fiscales: object
    trimf: object
    bareme: BaremeParts
    anomalies: list = field(default_factory=list)


def bareme_du(jour):
    lignes = list(BaremeParts.objects.filter(en_vigueur_le__lte=jour).order_by("-en_vigueur_le")[:1])
    if not lignes:
        raise regles.AucunBaremeApplicable(f"aucun barème des parts en vigueur le {jour.isoformat()}")
    return lignes[0]


def limites_du(jour):
    lignes = list(LimitesContrat.objects.filter(en_vigueur_le__lte=jour).order_by("-en_vigueur_le")[:1])
    if not lignes:
        raise regles.AucunBaremeApplicable(f"aucune limite de contrat en vigueur le {jour.isoformat()}")
    return lignes[0]


def parts_de(dossier, jour=None):
    """Parts fiscales et TRIMF d'un dossier à une date (aujourd'hui par défaut)."""
    jour = jour or date.today()
    ligne = bareme_du(jour)
    b, s = ligne.vers_regle(), dossier.situation_regle()
    return PartsDuJour(regles.parts_fiscales(s, b), regles.parts_trimf(s, b), ligne,
                       regles.anomalies_situation(s, b))


@dataclass
class AlertesDuJour:
    limites: LimitesContrat
    alertes: list
    contrats_sans_type: int


def alertes_du_jour(jour=None):
    """
    Alertes sur les contrats qui ont un complément jed_socle, brouillons
    exclus. Les contrats sans type sont comptés à part : on ne sait pas s'ils
    sont à durée limitée. Une chaîne de renouvellements qui boucle en base
    compte pour un rang 0 (impossible à créer par les formulaires).
    """
    from payroll.models.models import Contract

    jour = jour or date.today()
    limites = limites_du(jour)
    complements = list(ContratSocle.objects.select_related("type_contrat"))
    contrats = {
        c.pk: c
        for c in Contract.objects.entire()
        .filter(pk__in=[x.contrat_id for x in complements], employee_id__is_active=True)
        .exclude(contract_status="draft")
        .select_related("employee_id")
    }
    lus = []
    for x in complements:
        c = contrats.get(x.contrat_id)
        if c is None:
            continue
        lus.append(regles.ContratLu(
            ident=c.pk,
            agent=c.employee_id.badge_id or f"agent {c.employee_id_id}",
            debut=c.contract_start_date,
            fin=c.contract_end_date,
            duree_limitee=x.type_contrat.duree_limitee,
            actif=c.contract_status == "active",
            fin_essai=x.fin_essai,
            rang_renouvellement=x.rang_renouvellement or 0,
        ))
    sans_type = (Contract.objects.entire().filter(employee_id__is_active=True, contract_status="active")
                 .exclude(pk__in=ContratSocle.objects.values("contrat_id")).count())
    alertes = regles.alertes_contrats(lus, limites.vers_regle(), jour)
    alertes.sort(key=lambda a: (a.echeance or date.max, a.agent, a.genre))
    return AlertesDuJour(limites, alertes, sans_type)
