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
    complements = (ContratSocle.objects.select_related("contrat__employee_id", "type_contrat",
                                                      "contrat_precedent")
                   .filter(contrat__employee_id__is_active=True)
                   .exclude(contrat__contract_status="draft"))
    lus = [
        regles.ContratLu(
            ident=c.contrat_id,
            agent=c.contrat.employee_id.badge_id or f"agent {c.contrat.employee_id_id}",
            debut=c.contrat.contract_start_date,
            fin=c.contrat.contract_end_date,
            duree_limitee=c.type_contrat.duree_limitee,
            actif=c.contrat.contract_status == "active",
            fin_essai=c.fin_essai,
            rang_renouvellement=c.rang_renouvellement or 0,
        )
        for c in complements
    ]
    sans_type = (Contract.objects.entire().filter(employee_id__is_active=True, contract_status="active",
                                                  contrat_socle__isnull=True).count())
    alertes = regles.alertes_contrats(lus, limites.vers_regle(), jour)
    alertes.sort(key=lambda a: (a.echeance or date.max, a.agent, a.genre))
    return AlertesDuJour(limites, alertes, sans_type)
