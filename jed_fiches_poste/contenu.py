"""
Lecture du document des fiches de poste (data/referentiels/fiches-de-poste-horilla.md),
conversion de Markdown en HTML et nettoyage du HTML.

Le texte des fiches n'est jamais réécrit : il est seulement découpé et converti.
"""

import re
import unicodedata
from dataclasses import dataclass, field

import bleach
import markdown

RUBRIQUES = ("mission", "taches", "competences", "profil", "conditions")

BALISES = [
    "a", "b", "blockquote", "br", "div", "em", "h3", "h4", "h5", "h6", "i", "li",
    "ol", "p", "span", "strong", "sub", "sup", "table", "tbody", "td", "th",
    "thead", "tr", "u", "ul",
]  # fmt: skip
ATTRIBUTS = {"a": ["href", "title"], "td": ["colspan", "rowspan"], "th": ["colspan", "rowspan"]}

RE_TITRE_FICHE = re.compile(r"^### (FP-\d+) \| (.+?)\s*$")
RE_LIGNE_MANIFESTE = re.compile(r"^\|\s*(FP-\d+)\s*\|")
RE_GRAS = re.compile(r"^\*\*(.+?)\*\*\s*(.*)$")
RE_SOUS_LISTE = re.compile(r"^ {2,3}(?=([-*+]|\d+\.) )")

# Étiquettes « **Libellé :** valeur » qui vont dans la rubrique « conditions ».
ETIQUETTES_CONDITIONS = ("nature du contrat", "lieu d'affectation", "affectation", "structure")


class DocumentIncoherent(Exception):
    """Le manifeste et le texte des fiches ne désignent pas les mêmes références."""


@dataclass
class FicheLue:
    reference: str
    intitule: str
    postes: list = field(default_factory=list)  # [(département, poste), ...]
    superieur: str = ""
    categorie: str = ""
    horaires: str = ""
    texte: str = ""  # Markdown
    rubriques: dict = field(default_factory=dict)  # Markdown par rubrique


def nettoyer_html(html):
    """Ne garde du HTML que la mise en forme d'un texte : pas de script, pas d'attribut actif."""
    if not html:
        return ""
    return bleach.clean(
        str(html),
        tags=BALISES,
        attributes=ATTRIBUTS,
        protocols=["http", "https", "mailto"],
        strip=True,
    ).strip()


def markdown_en_html(texte):
    """Convertit le Markdown du document en HTML nettoyé."""
    if not texte or not texte.strip():
        return ""
    # Python-Markdown attend quatre espaces pour une sous-liste ; le document en met deux ou trois.
    lignes = [RE_SOUS_LISTE.sub("    ", ligne) for ligne in texte.splitlines()]
    return nettoyer_html(markdown.markdown("\n".join(lignes), extensions=["sane_lists"]))


def _normaliser(texte):
    sans_accent = unicodedata.normalize("NFD", texte)
    sans_accent = "".join(c for c in sans_accent if unicodedata.category(c) != "Mn")
    return sans_accent.replace("’", "'").lower().strip()


def _cellule(valeur):
    valeur = valeur.strip()
    return "" if valeur in ("—", "-", "") else valeur


def _lire_postes(cellule):
    """« CIFOP, CREPE : Gardien ; Projets : Animateur » → liste de (département, poste)."""
    cellule = cellule.strip()
    if not cellule or _normaliser(cellule).startswith("aucun"):
        return []
    postes = []
    for bloc in cellule.split(";"):
        if ":" not in bloc:
            continue
        departements, poste = bloc.rsplit(":", 1)
        for departement in departements.split(","):
            if departement.strip() and poste.strip():
                postes.append((departement.strip(), poste.strip()))
    return postes


def _lire_manifeste(texte):
    fiches = {}
    for ligne in texte.splitlines():
        if not RE_LIGNE_MANIFESTE.match(ligne):
            continue
        cellules = [c for c in ligne.strip().strip("|").split("|")]
        cellules += [""] * (6 - len(cellules))
        reference = cellules[0].strip()
        fiches[reference] = FicheLue(
            reference=reference,
            intitule=cellules[1].strip(),
            postes=_lire_postes(cellules[2]),
            superieur=_cellule(cellules[3]),
            categorie=_cellule(cellules[4]),
            horaires=_cellule(cellules[5]),
        )
    return fiches


def _lire_textes(texte):
    """Le texte de chaque fiche : du titre « ### FP-xx | … » au titre suivant ou à la section suivante."""
    textes, reference, lignes = {}, None, []
    for ligne in texte.splitlines():
        titre = RE_TITRE_FICHE.match(ligne)
        if titre or ligne.startswith("## "):
            if reference is not None:
                textes[reference] = "\n".join(lignes).strip()
            reference, lignes = (titre.group(1), []) if titre else (None, [])
            continue
        if reference is not None:
            lignes.append(ligne)
    if reference is not None:
        textes[reference] = "\n".join(lignes).strip()
    return textes


def _rubrique_intertitre(titre):
    titre = _normaliser(titre)
    if titre.startswith("mission"):
        return "mission"
    if "profil" in titre:
        return "profil"
    if "tache" in titre or "responsabilites" in titre or titre.startswith("attributions"):
        return "taches"
    if "competence" in titre:
        return "competences"
    if any(mot in titre for mot in ("indicateurs", "moyens", "obligations", "conditions")):
        return "conditions"
    return None


def decouper(texte):
    """
    Répartit le texte d'une fiche entre les rubriques d'après ses intertitres en gras.
    Ce qui n'est pas reconnu ne va dans aucune rubrique : il reste dans le texte intégral.
    """
    rubriques = {rubrique: [] for rubrique in RUBRIQUES}
    courante, variante, variantes_posees = None, None, set()
    for ligne in texte.splitlines():
        if ligne.startswith("#### "):
            variante, courante = ligne[5:].strip(), None
            continue
        gras = RE_GRAS.match(ligne)
        if not gras:
            if courante:
                rubriques[courante].append(ligne)
            continue
        titre = gras.group(1).strip()
        if titre.endswith(":") and not gras.group(2).strip():
            # Intertitre écrit avec un deux-points final, sans valeur sur la ligne.
            titre = titre.rstrip(" \u00a0\u202f:")
        if titre.endswith(":"):
            # Étiquette suivie de sa valeur sur la même ligne.
            courante = None
            if _normaliser(titre.rstrip("   :")) in ETIQUETTES_CONDITIONS:
                rubriques["conditions"] += [ligne, ""]
            continue
        courante = _rubrique_intertitre(titre)
        if courante is None:
            continue
        if variante and (courante, variante) not in variantes_posees:
            variantes_posees.add((courante, variante))
            rubriques[courante] += ["", f"#### {variante}", ""]
        elif courante == "conditions" or any(l.strip() for l in rubriques[courante]):
            rubriques[courante] += ["", f"**{titre}**", ""]
    return {rubrique: "\n".join(lignes).strip() for rubrique, lignes in rubriques.items()}


def lire_document(texte):
    """Les fiches du document, dans l'ordre du manifeste. Lève DocumentIncoherent en cas d'écart."""
    manifeste = _lire_manifeste(texte)
    textes = _lire_textes(texte)
    sans_texte = sorted(set(manifeste) - set(textes))
    sans_manifeste = sorted(set(textes) - set(manifeste))
    if not manifeste:
        raise DocumentIncoherent("Aucune fiche dans le manifeste.")
    if sans_texte or sans_manifeste:
        ecarts = []
        if sans_texte:
            ecarts.append("références du manifeste sans texte : " + ", ".join(sans_texte))
        if sans_manifeste:
            ecarts.append("textes sans ligne au manifeste : " + ", ".join(sans_manifeste))
        raise DocumentIncoherent(" ; ".join(ecarts))
    for reference, fiche in manifeste.items():
        fiche.texte = textes[reference]
        fiche.rubriques = decouper(fiche.texte)
    return list(manifeste.values())
