"""
Écrit le classeur de complétude des dossiers, à remplir par les RH, hors du dépôt.

    python manage.py jed_reprise_modele --sortie ../donnees-jed/completude.xlsx \
        [--registre ../donnees-jed/reprise-import-182.md] --settings=jed_config.settings

La sortie ne donne que des totaux : aucun nom, aucune valeur.
"""

import os
import subprocess
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from employee.models import Employee, EmployeeBankDetails
from jed_fiches_poste.models import tout
from jed_reprise.lecture import FichierRepriseInvalide
from jed_reprise.complements import (
    CHAMPS_HORILLA,
    CLE,
    COLONNES,
    COLONNES_NON_IMPORTEES,
    COLONNES_SOCLE,
    SITUATIONS,
    lire_registre_naissances,
    texte,
)
from jed_socle import regles
from jed_socle.models import DossierSocle, TypePiece
from base.models import JobPosition

COLONNES_REPERE = [CLE, "Nom", "Département", "Type d'emploi"]

MODE_D_EMPLOI = [
    "Complétude des dossiers du personnel : une ligne par agent actif, repérée par son matricule.",
    "Ne pas changer le matricule ni l'ordre ou le nom des colonnes. Les colonnes Nom, Département et Type d'emploi ne sont pas importées.",
    "Une case laissée vide ne change rien. Les valeurs déjà dans Horilla sont pré-remplies : les contrôler, compléter ce qui manque.",
    "Une valeur différente de celle de Horilla n'est pas écrasée : elle est signalée et soumise au chef de projet.",
    "Dates : AAAA-MM-JJ (ou JJ/MM/AAAA). Responsable : son matricule. Poste : intitulé exact de la feuille Listes, dans le département de l'agent.",
    "Situation matrimoniale : une valeur de la feuille Listes ; elle remplit à la fois la fiche Horilla et la situation du dossier JED (la situation déjà saisie dans le dossier JED est pré-remplie). Veuvage : l'écrire dans « Remarques des RH », il se saisit à l'écran.",
    "Nombre d'enfants : nombre entier. Il ne remplit pas les enfants à charge du dossier JED, qui se saisissent à l'écran.",
    "Banque : nom de la banque et numéro de compte ensemble ; agence et code banque si connus.",
    "Dossier JED : matricule du registre, N° IPRES, N° CSS, pièce d'identité (type de la feuille Listes et numéro ensemble), nationalité. Une pièce saisie à moitié dans le dossier JED n'est pas pré-remplie : donner le type et le numéro.",
    "Catégorie et échelon : code ou libellé de la convention. Cadre (oui/non) : sert à contrôler la catégorie, il n'est pas importé.",
    "Ce fichier contient des données personnelles : le garder dans le dossier prévu, ne pas l'envoyer par courriel.",
]


def dans_le_depot(chemin):
    """Vrai si le chemin est dans le dépôt de Horilla ou dans n'importe quel dépôt git (worktrees compris)."""
    cible = Path(chemin).resolve()
    try:
        cible.relative_to(Path(settings.BASE_DIR).resolve())
        return True
    except ValueError:
        pass
    resultat = subprocess.run(
        ["git", "-C", str(cible.parent), "rev-parse", "--is-inside-work-tree"],
        capture_output=True, text=True,
    )
    return resultat.returncode == 0


def valeurs_socle(dossier):
    """
    Colonnes du dossier JED pré-remplies. Une catégorie ou un type de pièce désactivé ne l'est
    pas : l'import ne les connaît plus, et une case vide ne change rien au dossier.
    """
    if dossier is None:
        return {cle: "" for cle in COLONNES_SOCLE}
    categorie = dossier.categorie if dossier.categorie and dossier.categorie.actif else None
    # Pièce pré-remplie seulement si elle est complète et son type actif : une pièce à moitié
    # saisie reviendrait en anomalie (« type sans numéro ») et bloquerait tout l'import.
    piece_active = bool(dossier.type_piece and dossier.type_piece.actif and dossier.numero_piece)
    return {
        "matricule_registre": texte(dossier.matricule_registre),
        "ipres": texte(dossier.numero_ipres),
        "css": texte(dossier.numero_css),
        "type_piece": texte(dossier.type_piece.code) if piece_active else "",
        "numero_piece": texte(dossier.numero_piece) if piece_active else "",
        "nationalite": texte(dossier.nationalite),
        "categorie": texte(getattr(categorie, "code", None)),
        "echelon": texte(dossier.echelon.code) if categorie and dossier.echelon and dossier.echelon.actif else "",
        "cadre": ("oui" if categorie.cadre else "non") if categorie else "",
    }


def situation_du_dossier(dossier):
    """La situation du dossier JED, dite comme dans la liste du classeur (vide si par défaut ou veuf)."""
    if dossier is None or dossier.situation in (regles.CELIBATAIRE, regles.VEUF):
        return ""
    return {regles.MARIE: "Marié(e)", regles.DIVORCE: "Divorcé(e)"}.get(dossier.situation, "")


def valeurs_actuelles(agent, banques):
    info = getattr(agent, "employee_work_info", None)
    banque = banques.get(agent.pk)
    return {
        "date_entree": texte(getattr(info, "date_joining", None)),
        "responsable": texte(getattr(getattr(info, "reporting_manager_id", None), "badge_id", None)),
        "poste": texte(getattr(getattr(info, "job_position_id", None), "job_position", None)),
        "date_naissance": texte(agent.dob),
        "adresse": texte(agent.address),
        # « single » est la valeur par défaut de Horilla, jamais saisie à la reprise : pas pré-remplie.
        "situation": "",
        "enfants": texte(agent.children),
        "banque": texte(getattr(banque, "bank_name", None)),
        "agence": texte(getattr(banque, "branch", None)),
        "compte": texte(getattr(banque, "account_number", None)),
        "code_banque": texte(getattr(banque, "any_other_code1", None)),
    }


class Command(BaseCommand):
    help = "Écrit le classeur de complétude des dossiers du personnel (hors du dépôt)."

    def add_arguments(self, parser):
        parser.add_argument("--sortie", required=True, help="Chemin du classeur .xlsx à écrire, hors du dépôt.")
        parser.add_argument("--registre", help="Fichier de reprise du registre : pré-remplit les dates de naissance.")

    def handle(self, *args, **options):
        import openpyxl
        from openpyxl.styles import Font, PatternFill
        from openpyxl.worksheet.datavalidation import DataValidation

        sortie = Path(options["sortie"])
        if sortie.suffix.lower() != ".xlsx":
            raise CommandError("La sortie doit être un fichier .xlsx.")
        if dans_le_depot(sortie):
            raise CommandError("Refusé : le classeur contient des données personnelles, il ne va pas dans le dépôt.")
        if not sortie.parent.is_dir():
            raise CommandError(f"Dossier introuvable : {sortie.parent}")

        naissances = {}
        if options["registre"]:
            try:
                texte_registre = Path(options["registre"]).read_text(encoding="utf-8")
                naissances = {
                    ligne[CLE]: ligne[COLONNES["date_naissance"]]
                    for ligne in lire_registre_naissances(texte_registre)
                    if ligne[COLONNES["date_naissance"]]
                }
            except (OSError, ValueError, FichierRepriseInvalide) as erreur:
                raise CommandError(f"Registre illisible : {erreur}") from None

        agents = (
            tout(Employee).filter(is_active=True)
            .select_related("employee_work_info__department_id", "employee_work_info__job_position_id",
                            "employee_work_info__reporting_manager_id", "employee_work_info__employee_type_id")
            .order_by("badge_id")
        )
        banques = {b.employee_id_id: b for b in tout(EmployeeBankDetails)}
        dossiers = {d.employe_id: d for d in DossierSocle.objects.select_related("type_piece", "categorie", "echelon")}

        classeur = openpyxl.Workbook()
        feuille = classeur.active
        feuille.title = "Agents"
        entetes = COLONNES_REPERE + list(COLONNES.values()) + list(COLONNES_SOCLE.values()) + COLONNES_NON_IMPORTEES
        feuille.append(entetes)
        gras, gris = Font(bold=True), PatternFill("solid", fgColor="DDDDDD")
        for cellule in feuille[1]:
            cellule.font = gras
        resume = [*CHAMPS_HORILLA, "matricule_registre", "ipres", "css", "numero_piece", "nationalite", "categorie"]
        manquants = {cle: 0 for cle in resume}
        pre_remplies = 0
        for agent in agents:
            info = getattr(agent, "employee_work_info", None)
            actuelles = valeurs_actuelles(agent, banques)
            dossier = dossiers.get(agent.pk)
            socle = valeurs_socle(dossier)
            if not actuelles["situation"]:
                # Même case pour Horilla et le dossier JED : la situation du dossier, si elle est saisie.
                actuelles["situation"] = situation_du_dossier(dossier)
            if not actuelles["date_naissance"] and agent.badge_id in naissances:
                actuelles["date_naissance"] = naissances[agent.badge_id]
                pre_remplies += 1
            for cle in resume:
                if not {**actuelles, **socle}[cle]:
                    manquants[cle] += 1
            feuille.append([
                agent.badge_id,
                f"{agent.employee_first_name} {agent.employee_last_name or ''}".strip(),
                texte(getattr(getattr(info, "department_id", None), "department", None)),
                texte(getattr(getattr(info, "employee_type_id", None), "employee_type", None)),
                *[actuelles[cle] for cle in COLONNES],
                *[socle[cle] for cle in COLONNES_SOCLE],
                *[""] * len(COLONNES_NON_IMPORTEES),
            ])
        # Tout en texte : le tableur ne doit pas transformer dates, matricules ni numéros de compte.
        for colonne in feuille.iter_cols(min_row=2):
            for cellule in colonne:
                cellule.number_format = "@"
        for rang_colonne in range(1, len(COLONNES_REPERE) + 1):
            for cellule in feuille.iter_rows(min_row=2, min_col=rang_colonne, max_col=rang_colonne):
                cellule[0].fill = gris
        feuille.freeze_panes = "B2"
        for colonne in feuille.columns:
            feuille.column_dimensions[colonne[0].column_letter].width = 22

        listes = classeur.create_sheet("Listes")
        listes.append(["Situations matrimoniales", "Département", "Poste", "Types de pièce (code)", "Libellé"])
        for cellule in listes[1]:
            cellule.font = gras
        postes = sorted(
            (texte(p.department_id.department if p.department_id else ""), p.job_position)
            for p in tout(JobPosition).select_related("department_id")
        )
        situations = list(SITUATIONS)
        pieces = list(TypePiece.objects.filter(actif=True).order_by("code").values_list("code", "libelle"))
        for rang in range(max(len(postes), len(situations), len(pieces))):
            listes.append([
                situations[rang] if rang < len(situations) else "",
                *(postes[rang] if rang < len(postes) else ("", "")),
                *(pieces[rang] if rang < len(pieces) else ("", "")),
            ])
        validation = DataValidation(
            type="list", formula1=f"Listes!$A$2:$A${len(situations) + 1}", allow_blank=True,
            showErrorMessage=True, errorTitle="Valeur hors liste",
            error="Choisir une situation de la feuille Listes.",
        )
        lettre = openpyxl.utils.get_column_letter(entetes.index(COLONNES["situation"]) + 1)
        validation.add(f"{lettre}2:{lettre}{max(feuille.max_row, 2) + 200}")
        feuille.add_data_validation(validation)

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

        self.stdout.write(f"Classeur écrit : {sortie}")
        self.stdout.write(f"Agents : {feuille.max_row - 1}")
        if options["registre"]:
            self.stdout.write(f"Dates de naissance pré-remplies depuis le registre : {pre_remplies}")
        self.stdout.write("Données à compléter (cases vides) :")
        for cle in resume:
            self.stdout.write(f"  {cle} : {manquants[cle]}")
