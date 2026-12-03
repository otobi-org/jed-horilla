"""Lecture du document « Éthique et discipline » (Markdown).

Ce qui est marqué « Proposition » ou « À trancher » dans le document n'est pas
une règle validée : ces passages sont écartés du texte chargé et listés, pour
le rapport d'import. Les lignes « Pièces jointes » sont retirées du texte : les
fichiers se chargent à la main dans Horilla.
"""

import re
from dataclasses import dataclass, field

import markdown
from django.utils.text import slugify

from jed_fiches_poste.contenu import nettoyer_html

LONGUEUR_TITRE = 50  # employee.Policy.title
LONGUEUR_QUESTION = 255  # helpdesk.FAQ.question
LONGUEUR_CATEGORIE = 30  # helpdesk.FAQCategory.title

TYPES_HORILLA = {"avertissement": "warning", "mise à pied": "suspension", "licenciement": "dismissal"}

RE_SECTION = re.compile(r"^## (\d+)\. .*$", re.MULTILINE)
RE_POLITIQUE = re.compile(r"^### (P\d+) \| (.+?)\s*$", re.MULTILINE)
RE_TITRE_COURT = re.compile(r"^\|\s*(P\d+)\s*\|\s*(P\d+ \\\| .+?)\s*\|\s*$", re.MULTILINE)
RE_PROPOSITION = re.compile(r"\s*(?:;\s*)?\*\*\[(?:Proposition|ou Claude Code)[^\]]*\]\*\*")
RE_A_TRANCHER = re.compile(r"^>\s*\*\*À trancher\*\*")
# Filet : un marqueur écrit autrement (sans gras, autre formule) ne doit pas passer en silence.
RE_MARQUEUR_RESTANT = re.compile(r"\[\s*(?:Proposition|ou Claude Code)|à valider|À valider|À trancher|à décider")
RE_PIECES = re.compile(r"^Pièces? jointes? :\s*(.+?)\s*$")
RE_QUESTION = re.compile(r"^(\d+)\. \*\*(.+?)\*\*\s*(.*)$")
RE_CATEGORIE = re.compile(r"^\*\*Catégorie : (.+?)\*\*\s*$", re.MULTILINE)


class DocumentIncoherent(Exception):
    """Le document ne peut pas être chargé tel quel."""


@dataclass
class PolitiqueLue:
    code: str
    titre: str
    html: str
    pieces_jointes: str = ""


@dataclass
class TypeLu:
    code: str
    intitule: str
    type_horilla: str
    blocage: bool


@dataclass
class QuestionLue:
    code: str
    question: str
    reponse: str


@dataclass
class DocumentLu:
    politiques: list = field(default_factory=list)
    types: list = field(default_factory=list)
    questions: list = field(default_factory=list)
    questions_ecartees: list = field(default_factory=list)
    categorie_faq: str = ""
    ecartes: list = field(default_factory=list)  # passages laissés de côté, pour le rapport

    def codes(self):
        return {element.code for element in self.politiques + self.types + self.questions}


def markdown_en_html(texte):
    if not texte.strip():
        return ""
    return nettoyer_html(markdown.markdown(texte, extensions=["sane_lists", "tables"]))


def _sections(texte):
    """Le texte de chaque section « ## N. », par numéro."""
    reperes = list(RE_SECTION.finditer(texte))
    sections = {}
    for rang, repere in enumerate(reperes):
        fin = reperes[rang + 1].start() if rang + 1 < len(reperes) else len(texte)
        sections[int(repere.group(1))] = texte[repere.end() : fin]
    return sections


def _cellules(ligne):
    return [cellule.strip() for cellule in ligne.strip().strip("|").split("|")]


def _lire_politiques(section, titres_courts, document):
    reperes = list(RE_POLITIQUE.finditer(section))
    for rang, repere in enumerate(reperes):
        code, intitule = repere.group(1), repere.group(2)
        fin = reperes[rang + 1].start() if rang + 1 < len(reperes) else len(section)
        titre = f"{code} | {intitule}"
        if len(titre) > LONGUEUR_TITRE:
            titre = titres_courts.get(code, "")
            if not titre or len(titre) > LONGUEUR_TITRE:
                raise DocumentIncoherent(
                    f"{code} : le titre dépasse {LONGUEUR_TITRE} caractères et le document "
                    "ne donne pas de titre court valable."
                )
        lignes, pieces, dans_note = [], "", False
        for ligne in section[repere.end() : fin].splitlines():
            if RE_A_TRANCHER.match(ligne):
                document.ecartes.append(
                    f"{code} : note « À trancher » non chargée (le texte chargé garde la règle qu'elle met en cause)"
                )
                dans_note = True
                continue
            if dans_note and ligne.startswith(">"):
                continue  # suite de la même note
            dans_note = False
            jointes = RE_PIECES.match(ligne)
            if jointes:
                pieces = jointes.group(1)
                continue
            epuree = RE_PROPOSITION.sub("", ligne)
            if epuree != ligne:
                document.ecartes.append(f"{code} : proposition à valider, non chargée")
            lignes.append(epuree)
        document.politiques.append(PolitiqueLue(code, titre, markdown_en_html("\n".join(lignes)), pieces))


def _lire_types(section, document):
    lignes = [ligne for ligne in section.splitlines() if ligne.startswith("|")]
    for ligne in lignes:
        cellules = _cellules(ligne)
        if len(cellules) < 4 or cellules[0].startswith(("Intitulé", "---")):
            continue
        if cellules[1].lower() not in TYPES_HORILLA:
            break  # fin du tableau des types : la suite de la section est la grille indicative
        document.types.append(
            TypeLu(
                # Le code vient de l'intitulé, pas du rang : une ligne insérée dans le
                # tableau ne doit pas faire renommer un type déjà utilisé par des sanctions.
                code="S-" + slugify(cellules[0]).upper(),
                intitule=cellules[0],
                type_horilla=TYPES_HORILLA[cellules[1].lower()],
                blocage=cellules[3].lower().startswith("oui"),
            )
        )
    if "Grille indicative" in section:
        document.ecartes.append("Grille indicative des manquements : proposition à valider, non chargée")


def _lire_faq(section, document):
    categorie = RE_CATEGORIE.search(section)
    document.categorie_faq = categorie.group(1) if categorie else ""
    if len(document.categorie_faq) > LONGUEUR_CATEGORIE:
        raise DocumentIncoherent(f"Catégorie de la FAQ : plus de {LONGUEUR_CATEGORIE} caractères.")
    for ligne in section.splitlines():
        lue = RE_QUESTION.match(ligne)
        if not lue:
            continue
        code, question, reponse = f"FAQ-{int(lue.group(1)):02d}", lue.group(2), lue.group(3)
        if len(question) > LONGUEUR_QUESTION:
            raise DocumentIncoherent(f"{code} : question de plus de {LONGUEUR_QUESTION} caractères.")
        if RE_PROPOSITION.match(reponse):
            document.questions_ecartees.append(code)
            document.ecartes.append(f"{code} : réponse entièrement à valider, question non chargée")
            continue
        epuree = RE_PROPOSITION.sub("", reponse).strip()
        if epuree != reponse.strip():
            document.ecartes.append(f"{code} : proposition à valider, retirée de la réponse")
        document.questions.append(QuestionLue(code, question, epuree))


def _refuser_les_marqueurs_restants(document):
    textes = (
        [(lue.code, f"{lue.titre} {lue.html}") for lue in document.politiques]
        + [(lu.code, lu.intitule) for lu in document.types]
        + [(lue.code, f"{lue.question} {lue.reponse}") for lue in document.questions]
    )
    restants = [code for code, texte in textes if RE_MARQUEUR_RESTANT.search(texte)]
    if restants:
        raise DocumentIncoherent(
            "Un passage « à valider » ou « à trancher » resterait dans le texte chargé : "
            + ", ".join(restants)
            + ". Le marquer comme les autres (**[Proposition …]**) ou le retirer."
        )


def lire_document(texte):
    sections = _sections(texte)
    for numero in (2, 3, 4):
        if numero not in sections:
            raise DocumentIncoherent(f"Section {numero} absente du document.")
    document = DocumentLu()
    titres_courts = {
        code: titre.replace("\\|", "|") for code, titre in RE_TITRE_COURT.findall(sections.get(1, ""))
    }
    _lire_politiques(sections[2], titres_courts, document)
    _lire_types(sections[3], document)
    _lire_faq(sections[4], document)
    _refuser_les_marqueurs_restants(document)
    if len(document.codes()) != len(document.politiques) + len(document.types) + len(document.questions):
        raise DocumentIncoherent("Deux éléments du document ont le même code.")
    if not document.politiques or not document.types:
        raise DocumentIncoherent("Aucune politique ou aucun type d'action lu.")
    if document.questions and not document.categorie_faq:
        raise DocumentIncoherent("La FAQ n'a pas de catégorie.")
    return document
