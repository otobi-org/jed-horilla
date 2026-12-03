"""Création d'une offre du module Recrutement à partir d'une fiche validée."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.html import format_html
from django.utils.translation import gettext as _

from jed_fiches_poste import droits
from jed_fiches_poste.contenu import nettoyer_html
from jed_fiches_poste.models import FichePoste
from recruitment.models import Recruitment


def description_offre(fiche):
    parties = []
    for titre, champ in (
        (_("Mission"), "mission"),
        (_("Main tasks"), "taches"),
        (_("Required skills"), "competences"),
        (_("Profile"), "profil"),
    ):
        contenu = getattr(fiche, champ)
        if contenu:
            parties.append(format_html("<h4>{}</h4>", titre) + contenu)
    return nettoyer_html("".join(parties))


def creer_offre(fiche, utilisateur):
    """
    Crée une offre non publiée : titre, description et postes de la fiche.
    Les RH la complètent (nombre de postes, dates, responsables) puis la publient.
    """
    if fiche.statut != FichePoste.VALIDEE:
        raise ValidationError(_("A job offer can only be created from a validated job description."))
    with transaction.atomic():
        offre = Recruitment(
            title=fiche.titre_offre,
            description=description_offre(fiche),
            is_published=False,
            closed=False,
            company_id=fiche.societe,
        )
        offre.save()
        offre.open_positions.set(fiche.postes_rattaches())
        responsable = droits.employe_de(utilisateur)
        if responsable is not None:
            offre.recruitment_managers.add(responsable)
    return offre
