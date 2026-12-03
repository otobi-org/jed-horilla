"""
Lecture du document « Jours fériés au Sénégal » (data/referentiels/).

Le document fait foi. Ce module n'en lit que deux passages :
- le bloc « nom;début;fin;récurrent » de la section 5 ;
- le tableau « Nom du document | Nom court » de la même section, car le nom
  d'un jour férié est limité à 30 caractères dans Horilla.
"""

import re
from dataclasses import dataclass
from datetime import date

from django.conf import settings
from django.utils.text import slugify

LONGUEUR_NOM = 30  # base.Holidays.name
PAR_ANNEE, RECURRENT = "par_annee", "recurrent"

RE_SECTION_5 = re.compile(r"^## 5\..*?(?=^## |\Z)", re.M | re.S)
RE_BLOC = re.compile(r"^```[^\n]*\n(.*?)^```", re.M | re.S)
RE_LIGNE_TABLEAU = re.compile(r"^\|(.+)\|\s*$", re.M)
RE_ESTIME = re.compile(r"\s*\((?:estimé|est\.)\)\s*$", re.I)


class DocumentIncoherent(Exception):
    pass


@dataclass(frozen=True)
class JourFerieLu:
    code: str
    nom: str
    debut: date
    fin: date
    recurrent: bool
    estime: bool


@dataclass(frozen=True)
class DocumentLu:
    jours: tuple
    lignes: int

    def __iter__(self):
        return iter(self.jours)

    def __len__(self):
        return len(self.jours)

    def codes(self):
        return {jour.code for jour in self.jours}


def code_du_nom(nom):
    """Identité d'un jour férié : son nom, sans la mention « (estimé) »."""
    return "F-" + slugify(RE_ESTIME.sub("", nom)).upper()


def _noms_courts(section):
    courts = {}
    dans_le_tableau = False
    for ligne in RE_LIGNE_TABLEAU.finditer(section):
        cellules = [cellule.strip() for cellule in ligne.group(1).split("|")]
        if cellules[:2] == ["Nom du document", "Nom court"]:
            dans_le_tableau = True
        elif dans_le_tableau and len(cellules) == 2 and not set(cellules[0]) <= set("-: "):
            courts[cellules[0]] = cellules[1]
    return courts


def _date(texte, ligne):
    try:
        return date.fromisoformat(texte)
    except ValueError:
        raise DocumentIncoherent(f"date illisible (attendu AAAA-MM-JJ) : {ligne}")


def lire_document(texte, dates_fixes=None):
    """
    Renvoie les jours fériés à écrire dans Horilla.

    « dates_fixes » (par défaut le réglage JED_FERIES_DATES_FIXES) dit quoi
    faire d'une ligne « récurrent : oui » : une ligne par année du document
    (« par_annee »), ou une seule ligne avec la case « récurrent ».
    """
    dates_fixes = dates_fixes or getattr(settings, "JED_FERIES_DATES_FIXES", PAR_ANNEE)
    if dates_fixes not in (PAR_ANNEE, RECURRENT):
        raise DocumentIncoherent(f"réglage JED_FERIES_DATES_FIXES inconnu : {dates_fixes}")
    section = RE_SECTION_5.search(texte)
    bloc = RE_BLOC.search(section.group(0)) if section else None
    if bloc is None:
        raise DocumentIncoherent("la section 5 ne contient pas de bloc « nom;début;fin;récurrent »")
    courts = _noms_courts(section.group(0))

    lignes = []
    for ligne in bloc.group(1).splitlines():
        ligne = ligne.strip()
        if not ligne:
            continue
        champs = [champ.strip() for champ in ligne.split(";")]
        if len(champs) != 4 or not champs[0]:
            raise DocumentIncoherent(f"ligne à quatre champs attendue : {ligne}")
        nom, debut, fin, recurrent = champs
        if recurrent not in ("oui", "non"):
            raise DocumentIncoherent(f"« récurrent » vaut oui ou non : {ligne}")
        debut, fin = _date(debut, ligne), _date(fin, ligne)
        if fin < debut:
            raise DocumentIncoherent(f"fin avant le début : {ligne}")
        lignes.append((courts.get(nom, nom), debut, fin, recurrent == "oui", ligne))
    if not lignes:
        raise DocumentIncoherent("le bloc de la section 5 est vide")

    annees = range(min(debut.year for _n, debut, *_r in lignes), max(fin.year for _n, _d, fin, *_r in lignes) + 1)
    jours = []
    for nom, debut, fin, recurrent, ligne in lignes:
        if recurrent and dates_fixes == PAR_ANNEE:
            try:
                for annee in annees:
                    jours.append((f"{nom} {annee}", debut.replace(year=annee), fin.replace(year=annee), False))
            except ValueError:
                raise DocumentIncoherent(f"date fixe impossible à reporter d'année en année : {ligne}")
        else:
            jours.append((nom, debut, fin, recurrent))

    trop_longs = [nom for nom, *_r in jours if len(nom) > LONGUEUR_NOM]
    if trop_longs:
        raise DocumentIncoherent(
            f"nom de plus de {LONGUEUR_NOM} caractères, à ajouter au tableau des noms courts : "
            + " ; ".join(trop_longs)
        )
    lus = tuple(
        JourFerieLu(code_du_nom(nom), nom, debut, fin, recurrent, bool(RE_ESTIME.search(nom)))
        for nom, debut, fin, recurrent in jours
    )
    _refuser_les_doubles([lu.code for lu in lus], "nom présent deux fois")
    _refuser_les_doubles([(lu.debut, lu.fin) for lu in lus], "deux jours fériés sur les mêmes dates")
    return DocumentLu(lus, len(lignes))


def _refuser_les_doubles(valeurs, message):
    vus, doubles = set(), []
    for valeur in valeurs:
        if valeur in vus:
            doubles.append(str(valeur))
        vus.add(valeur)
    if doubles:
        raise DocumentIncoherent(f"{message} : " + " ; ".join(doubles))
