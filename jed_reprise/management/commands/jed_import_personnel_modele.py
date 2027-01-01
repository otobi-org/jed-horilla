"""
Écrit le classeur complet du personnel, à remplir par les RH, hors du dépôt
(procédure : docs/procedures/import-du-personnel.md).

    python manage.py jed_import_personnel_modele --sortie ../donnees-jed/personnel.xlsx \
        [--registre ../donnees-jed/reprise-import-182.md] --settings=jed_config.settings

Pré-rempli avec ce que Horilla connaît, dans le format que l'import relit : un
classeur renvoyé tel quel ne change rien. Les contrats vides créés par Horilla ne
sont pas pré-remplis ; avec --registre, le type et la fin du registre les
remplacent (jamais le début, que le registre ne donne pas). La sortie ne donne
que des totaux.
"""

import os
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from base.models import EmployeeType, JobPosition
from employee.models import Employee, EmployeeBankDetails
from jed_fiches_poste.models import tout
from jed_reprise.complements import SITUATIONS, texte
from jed_reprise.lecture import FichierRepriseInvalide, lire_section
from jed_reprise.management.commands.jed_reprise_modele import dans_le_depot
from jed_reprise.personnel import FEUILLES, GENRES
from jed_socle import regles
from jed_socle.models import Categorie, ContratSocle, DossierSocle, TypeContrat, TypePiece

GENRE_EN_CLAIR = {valeur: cle.capitalize() for cle, valeur in GENRES.items()}
SITUATION_EN_CLAIR = {valeur: libelle for libelle, valeur in SITUATIONS.items()}
OUI_NON = {True: "oui", False: "non"}

MODE_D_EMPLOI = [
    "Classeur complet du personnel : il fait foi. Tout ce qui y est écrit remplace ce que Horilla connaît, "
    "y compris une case vide, qui efface la valeur.",
    "Feuille Agents : une ligne par agent. Le matricule ne change jamais ; un matricule nouveau crée l'agent ; "
    "un agent actif absent du classeur sera désactivé (rien n'est supprimé).",
    "Colonnes obligatoires : matricule, prénom, nom, genre, courriel, téléphone, date de naissance, situation "
    "matrimoniale, département, poste, type d'emploi, date d'entrée. Responsable : son matricule ; il doit "
    "être dans le classeur.",
    "Dates : AAAA-MM-JJ (ou JJ/MM/AAAA). Valeurs de liste (genre, situation, département, poste, type "
    "d'emploi, types de contrat et de pièce, catégorie) : celles de la feuille Listes.",
    "Feuille Dossier JED : une ligne par agent. Pièce : type et numéro ensemble. Cadre (oui/non) sert à "
    "contrôler la catégorie. Enfants à charge : lus, pas encore importés (définition attendue). "
    "Justificatifs reçus le : une date vide veut dire « non reçus ».",
    "Veuvage : l'écrire dans « Remarques des RH » ; il se saisit à l'écran et l'import ne l'écrase pas.",
    "Feuille Contrats : une ligne par contrat, contrats antérieurs compris (renouvellements), avec le même "
    "matricule. Le dernier est le contrat en cours. CDD : fin obligatoire. CDI : pas de fin. Un contrat "
    "déjà signé qui commence plus tard est enregistré en brouillon ; le contrat en cours le reste.",
    "Prestation et Vacation : à écrire tels quels ; ils ne sont pas importés tant que les RH n'ont pas "
    "précisé leur statut.",
    "Salaires : aucun dans ce classeur (lot paie).",
    "Ce fichier contient des données personnelles : le garder dans le dossier prévu, ne pas l'envoyer par "
    "courriel.",
]


def agents_actifs():
    return (tout(Employee).filter(is_active=True)
            .select_related("employee_work_info__department_id", "employee_work_info__job_position_id",
                            "employee_work_info__reporting_manager_id", "employee_work_info__employee_type_id")
            .order_by("badge_id"))


def ligne_agent(agent, banque):
    info = getattr(agent, "employee_work_info", None)
    return {
        "Matricule": agent.badge_id,
        "Prénom": texte(agent.employee_first_name),
        "Nom": texte(agent.employee_last_name),
        "Genre": GENRE_EN_CLAIR.get(agent.gender, ""),
        "Courriel professionnel": texte(agent.email),
        "Téléphone": texte(agent.phone),
        "Date de naissance": texte(agent.dob),
        "Adresse": texte(agent.address),
        "Situation matrimoniale": SITUATION_EN_CLAIR.get(agent.marital_status, ""),
        "Nombre d'enfants": texte(agent.children),
        "Département": texte(getattr(getattr(info, "department_id", None), "department", None)),
        "Poste": texte(getattr(getattr(info, "job_position_id", None), "job_position", None)),
        "Responsable (matricule)": texte(getattr(getattr(info, "reporting_manager_id", None), "badge_id", None)),
        "Type d'emploi": texte(getattr(getattr(info, "employee_type_id", None), "employee_type", None)),
        "Site": texte(getattr(info, "location", None)),
        "Date d'entrée": texte(getattr(info, "date_joining", None)),
        "Banque": texte(getattr(banque, "bank_name", None)),
        "Agence": texte(getattr(banque, "branch", None)),
        "Numéro de compte (RIB)": texte(getattr(banque, "account_number", None)),
        "Code banque": texte(getattr(banque, "any_other_code1", None)),
    }


def ligne_dossier(agent, dossier):
    if dossier is None:
        return {"Matricule": agent.badge_id}
    categorie = dossier.categorie
    piece = dossier.type_piece if dossier.type_piece and dossier.numero_piece else None
    return {
        "Matricule": agent.badge_id,
        "Matricule du registre": texte(dossier.matricule_registre),
        "N° IPRES": texte(dossier.numero_ipres),
        "N° CSS": texte(dossier.numero_css),
        "Type de pièce d'identité": piece.code if piece else "",
        "N° de pièce d'identité": dossier.numero_piece if piece else "",
        "Nationalité": texte(dossier.nationalite),
        "Catégorie": categorie.code if categorie else "",
        "Échelon": dossier.echelon.code if categorie and dossier.echelon else "",
        "Cadre (oui/non)": OUI_NON[categorie.cadre] if categorie else "",
        "Enfants à charge": texte(dossier.enfants_a_charge) if dossier.enfants_a_charge else "",
        "Conjoint sans revenu (oui/non)": OUI_NON[dossier.conjoint_sans_revenu],
        "Résident fiscal (oui/non)": OUI_NON[dossier.resident],
        "Justificatifs reçus le": texte(dossier.justificatifs_le),
    }


class Command(BaseCommand):
    help = "Écrit le classeur complet du personnel, pré-rempli depuis Horilla (hors du dépôt)."

    def add_arguments(self, parser):
        parser.add_argument("--sortie", required=True, help="Chemin du classeur .xlsx à écrire, hors du dépôt.")
        parser.add_argument("--registre", help="Fichier de reprise du registre : type et fin des contrats manquants.")

    def handle(self, *args, **options):
        import openpyxl
        from openpyxl.styles import Font
        from payroll.models.models import Contract

        sortie = Path(options["sortie"])
        if sortie.suffix.lower() != ".xlsx":
            raise CommandError("La sortie doit être un fichier .xlsx.")
        if dans_le_depot(sortie):
            raise CommandError("Refusé : le classeur contient des données personnelles, il ne va pas dans le dépôt.")
        if not sortie.parent.is_dir():
            raise CommandError(f"Dossier introuvable : {sortie.parent}")

        registre = {}
        if options["registre"]:
            try:
                for ligne in lire_section(Path(options["registre"]).read_text(encoding="utf-8"), "7"):
                    if texte(ligne.get("Type de contrat")):
                        registre[ligne["Badge ID"]] = (texte(ligne["Type de contrat"]),
                                                       texte(ligne.get("Fin de contrat")))
            except (OSError, KeyError, FichierRepriseInvalide) as erreur:
                raise CommandError(f"Registre illisible : {erreur}") from None

        agents = list(agents_actifs())
        banques = {b.employee_id_id: b for b in tout(EmployeeBankDetails)}
        dossiers = {d.employe_id: d for d in DossierSocle.objects.select_related("type_piece", "categorie", "echelon")}
        complements = {c.contrat_id: c for c in ContratSocle.objects.select_related("type_contrat")}
        contrats = {}
        for contrat in tout(Contract).filter(employee_id__in=agents).order_by("contract_start_date", "pk"):
            if contrat.pk in complements:  # les contrats vides (sans complément) ne sont pas pré-remplis
                contrats.setdefault(contrat.employee_id_id, []).append(contrat)

        classeur = openpyxl.Workbook()
        classeur.remove(classeur.active)
        feuilles = {nom: classeur.create_sheet(nom) for nom in FEUILLES}
        for nom, feuille in feuilles.items():
            feuille.append(FEUILLES[nom])
            for cellule in feuille[1]:
                cellule.font = Font(bold=True)
        depuis_registre = 0
        for agent in agents:
            feuilles["Agents"].append([ligne_agent(agent, banques.get(agent.pk)).get(e, "") for e in FEUILLES["Agents"]])
            feuilles["Dossier JED"].append(
                [ligne_dossier(agent, dossiers.get(agent.pk)).get(e, "") for e in FEUILLES["Dossier JED"]])
            lignes = [{
                "Matricule": agent.badge_id,
                "Type de contrat": complements[c.pk].type_contrat.code,
                "Début": texte(c.contract_start_date),
                "Fin": texte(c.contract_end_date),
                "Fin de la période d'essai": texte(complements[c.pk].fin_essai),
                "Déposé à l'inspection le": texte(complements[c.pk].depose_inspection_le),
            } for c in contrats.get(agent.pk, [])]
            if not lignes and agent.badge_id in registre:
                type_contrat, fin = registre[agent.badge_id]
                lignes = [{"Matricule": agent.badge_id, "Type de contrat": type_contrat, "Fin": fin}]
                depuis_registre += 1
            for ligne in lignes or [{"Matricule": agent.badge_id}]:
                feuilles["Contrats"].append([ligne.get(e, "") for e in FEUILLES["Contrats"]])
        for feuille in feuilles.values():
            for colonne in feuille.iter_cols(min_row=2):
                for cellule in colonne:
                    cellule.number_format = "@"
            feuille.freeze_panes = "B2"
            for colonne in feuille.columns:
                feuille.column_dimensions[colonne[0].column_letter].width = 22

        listes = classeur.create_sheet("Listes")
        colonnes = {
            "Genre": sorted(GENRE_EN_CLAIR.values()),
            "Situation matrimoniale": list(SITUATIONS),
            "Département / Poste": sorted(f"{p.department_id.department} / {p.job_position}"
                                          for p in tout(JobPosition).select_related("department_id")
                                          if p.department_id),
            "Type d'emploi": sorted(EmployeeType.objects.values_list("employee_type", flat=True)),
            "Type de contrat": [*TypeContrat.objects.filter(actif=True).order_by("code").values_list("code", flat=True),
                                "Prestation", "Vacation"],
            "Type de pièce": list(TypePiece.objects.filter(actif=True).order_by("code").values_list("code", flat=True)),
            "Catégorie (cadre)": [f"{c.code} ({OUI_NON[c.cadre]})"
                                  for c in Categorie.objects.filter(actif=True).order_by("code")],
        }
        listes.append(list(colonnes))
        for rang in range(max(len(v) for v in colonnes.values())):
            listes.append([v[rang] if rang < len(v) else "" for v in colonnes.values()])
        aide = classeur.create_sheet("Mode d'emploi")
        for ligne in MODE_D_EMPLOI:
            aide.append([ligne])
        aide.column_dimensions["A"].width = 140

        ancien_masque = os.umask(0o077)
        try:
            classeur.save(sortie)
        finally:
            os.umask(ancien_masque)
        os.chmod(sortie, 0o600)

        ecrire = self.stdout.write
        ecrire(f"Classeur écrit : {sortie}")
        ecrire(f"Agents actifs : {len(agents)}")
        ecrire(f"Dossiers JED pré-remplis : {sum(1 for a in agents if a.pk in dossiers)}")
        ecrire(f"Agents avec des contrats pré-remplis : {sum(1 for a in agents if a.pk in contrats)}")
        if options["registre"]:
            ecrire(f"Contrats pré-remplis depuis le registre : {depuis_registre}")
        ecrire(f"Dossiers « justificatifs reçus » sans date (décochés à l'import si la date reste vide) : "
               f"{sum(1 for d in dossiers.values() if d.justificatifs_recus and not d.justificatifs_le)}")
        ecrire(f"Veufs dans le dossier JED (situation conservée à l'import) : "
               f"{sum(1 for d in dossiers.values() if d.situation == regles.VEUF)}")
