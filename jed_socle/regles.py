"""
Règles pures du dossier sénégalais : parts fiscales, parts TRIMF, alertes de
contrat. Aucune lecture de la base, aucun nombre écrit ici : toutes les
valeurs viennent d'un barème ou de limites datés (BaremeParts, LimitesContrat).

Source des règles : docs/lots/L2/fiche-jed-socle.md (règle des parts et
contrôles), tirée du cahier de paie.
"""

import calendar
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

CELIBATAIRE, MARIE, DIVORCE, VEUF = "celibataire", "marie", "divorce", "veuf"
SITUATIONS = (CELIBATAIRE, MARIE, DIVORCE, VEUF)

ECHEANCE_CDD = "echeance_cdd"
FIN_ESSAI = "fin_essai"
DUREE_CDD = "duree_cdd"
RENOUVELLEMENTS = "renouvellements"
CUMUL_CDD = "cumul_cdd"
CDD_SANS_FIN = "cdd_sans_fin"
GENRES_ALERTE = (ECHEANCE_CDD, FIN_ESSAI, DUREE_CDD, RENOUVELLEMENTS, CUMUL_CDD, CDD_SANS_FIN)

# Anomalies de situation : des codes, traduits à l'affichage.
CONJOINT_HORS_MARIAGE = "conjoint_hors_mariage"
SANS_JUSTIFICATIF = "sans_justificatif"
ENFANTS_NEGATIFS = "enfants_negatifs"
SITUATION_INCONNUE = "situation_inconnue"


class AucunBaremeApplicable(Exception):
    """Aucune ligne datée ne s'applique à la date demandée."""


@dataclass(frozen=True)
class Bareme:
    en_vigueur_le: date
    base_seul: Decimal
    base_marie_ou_veuf_avec_enfant: Decimal
    conjoint_sans_revenu: Decimal
    par_enfant: Decimal
    maximum: Decimal
    non_resident: Decimal
    trimf_marie_conjoint_sans_revenu: Decimal
    trimf_autres: Decimal


@dataclass(frozen=True)
class Situation:
    situation: str
    conjoint_sans_revenu: bool = False
    enfants_a_charge: int = 0
    resident: bool = True
    justificatifs_recus: bool = False


@dataclass(frozen=True)
class Limites:
    en_vigueur_le: date
    cdd_duree_max_mois: int
    cdd_cumul_max_mois: int
    cdd_renouvellements_max: int
    alerte_echeance_jours: int
    alerte_essai_jours: int | None


@dataclass(frozen=True)
class ContratLu:
    ident: int
    agent: str
    debut: date
    fin: date | None
    duree_limitee: bool
    actif: bool
    fin_essai: date | None
    rang_renouvellement: int


@dataclass(frozen=True)
class Alerte:
    genre: str
    agent: str
    contrat: int
    echeance: date | None = None


def _applicable(lignes, jour):
    candidates = [ligne for ligne in lignes if ligne.en_vigueur_le <= jour]
    if not candidates:
        raise AucunBaremeApplicable(f"aucune ligne en vigueur le {jour.isoformat()}")
    return max(candidates, key=lambda ligne: ligne.en_vigueur_le)


def bareme_applicable(baremes, jour):
    return _applicable(baremes, jour)


def limites_applicables(limites, jour):
    return _applicable(limites, jour)


def _verifier(s):
    if s.situation not in SITUATIONS:
        raise ValueError(f"situation inconnue : {s.situation!r}")
    if s.enfants_a_charge < 0:
        raise ValueError("nombre d'enfants à charge négatif")


def parts_fiscales(s, b):
    """
    Non-résident : une part. Sinon : base (marié, ou veuf avec enfant à
    charge ; sinon seul), plus le conjoint sans revenu si l'agent est marié,
    plus chaque enfant à charge, dans la limite du maximum.
    """
    _verifier(s)
    if not s.resident:
        return b.non_resident
    if s.situation == MARIE or (s.situation == VEUF and s.enfants_a_charge > 0):
        parts = b.base_marie_ou_veuf_avec_enfant
    else:
        parts = b.base_seul
    if s.situation == MARIE and s.conjoint_sans_revenu:
        parts += b.conjoint_sans_revenu
    parts += b.par_enfant * s.enfants_a_charge
    return min(parts, b.maximum)


def parts_trimf(s, b):
    """Marié avec conjoint sans revenu : valeur dédiée ; tous les autres cas : l'autre."""
    _verifier(s)
    if s.situation == MARIE and s.conjoint_sans_revenu:
        return b.trimf_marie_conjoint_sans_revenu
    return b.trimf_autres


def anomalies_situation(s, b):
    """Codes d'anomalie ; SANS_JUSTIFICATIF : parts au-dessus de la base « seul » sans justificatif reçu."""
    anomalies = []
    if s.situation not in SITUATIONS:
        return [SITUATION_INCONNUE]
    if s.enfants_a_charge < 0:
        return [ENFANTS_NEGATIFS]
    if s.conjoint_sans_revenu and s.situation != MARIE:
        anomalies.append(CONJOINT_HORS_MARIAGE)
    if parts_fiscales(s, b) > b.base_seul and not s.justificatifs_recus:
        anomalies.append(SANS_JUSTIFICATIF)
    return anomalies


def ajouter_mois(jour, mois):
    """Même quantième, ramené au dernier jour du mois quand il n'existe pas."""
    total = jour.month - 1 + mois
    annee, mois_cible = jour.year + total // 12, total % 12 + 1
    dernier = calendar.monthrange(annee, mois_cible)[1]
    return date(annee, mois_cible, min(jour.day, dernier))


def dernier_jour_permis(debut, mois):
    """
    Dernier jour d'une période de `mois` mois calendaires commencée le `debut`
    inclus : la veille du même quantième, `mois` mois plus tard. Quand la
    veille du début est une fin de mois, la période finit en fin de mois
    (début le 1er mars 2023, 12 mois : fin le 29 février 2024 ; début le
    29 février 2024, 24 mois : fin le 28 février 2026).
    """
    veille = debut - timedelta(days=1)
    fin = ajouter_mois(veille, mois)
    if veille.day == calendar.monthrange(veille.year, veille.month)[1]:
        fin = fin.replace(day=calendar.monthrange(fin.year, fin.month)[1])
    return fin


def _depasse(debut, fin, mois):
    """Vrai si la période [debut, fin] dure plus de `mois` mois calendaires."""
    return fin > dernier_jour_permis(debut, mois)


def alertes_contrats(contrats, limites, aujourd_hui):
    """
    Seuls les contrats actifs sont signalés ; les contrats clos comptent
    seulement dans le cumul (les brouillons ne sont pas transmis ici).

    Échéance d'un CDD actif et fin d'essai dans le délai d'alerte (bornes
    comprises ; sans délai d'essai fixé, aucune alerte d'essai) ; CDD actif sans
    date de fin ; CDD au-delà de la durée maximale ;
    rang de renouvellement au-delà du maximum ; cumul des CDD d'un même agent
    au-delà du maximum, signalé sur son dernier CDD.

    Le cumul additionne les jours de chaque CDD et le compare au nombre de
    jours de la durée maximale comptée depuis le début du premier CDD.
    """
    alertes = []
    horizon_echeance = aujourd_hui + timedelta(days=limites.alerte_echeance_jours)
    horizon_essai = (None if limites.alerte_essai_jours is None
                     else aujourd_hui + timedelta(days=limites.alerte_essai_jours))
    cdd_par_agent = defaultdict(list)

    for c in contrats:
        if c.duree_limitee:
            cdd_par_agent[c.agent].append(c)
        if horizon_essai and c.actif and c.fin_essai and aujourd_hui <= c.fin_essai <= horizon_essai:
            alertes.append(Alerte(FIN_ESSAI, c.agent, c.ident, c.fin_essai))
        if not c.duree_limitee:
            continue
        if c.actif and c.fin is None:
            alertes.append(Alerte(CDD_SANS_FIN, c.agent, c.ident))
        if c.actif and c.fin and aujourd_hui <= c.fin <= horizon_echeance:
            alertes.append(Alerte(ECHEANCE_CDD, c.agent, c.ident, c.fin))
        if c.actif and c.fin and _depasse(c.debut, c.fin, limites.cdd_duree_max_mois):
            alertes.append(Alerte(DUREE_CDD, c.agent, c.ident, c.fin))
        if c.actif and c.rang_renouvellement > limites.cdd_renouvellements_max:
            alertes.append(Alerte(RENOUVELLEMENTS, c.agent, c.ident))

    for agent, liste in cdd_par_agent.items():
        bornes = [c for c in liste if c.fin]
        if not bornes:
            continue
        premier = min(c.debut for c in bornes)
        jours = sum((c.fin - c.debut).days + 1 for c in bornes)
        plafond = (dernier_jour_permis(premier, limites.cdd_cumul_max_mois) - premier).days + 1
        dernier = max(bornes, key=lambda c: (c.debut, c.ident))
        if jours > plafond and dernier.actif:
            alertes.append(Alerte(CUMUL_CDD, agent, dernier.ident, dernier.fin))
    return alertes
