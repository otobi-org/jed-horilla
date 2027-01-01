"""
Réglages de JED : ceux de Horilla, plus les applications JED.

Le cœur de Horilla n'est pas modifié. Ce module s'utilise par la variable
d'environnement DJANGO_SETTINGS_MODULE, que manage.py, wsgi.py et asgi.py
respectent (ils ne posent « horilla.settings » que par défaut) :

    export DJANGO_SETTINGS_MODULE=jed_config.settings
    ./venv/bin/python manage.py check

ou, pour une seule commande : ``manage.py <commande> --settings=jed_config.settings``.
La mise en service (unités systemd, Docker) est décrite dans
docs/procedures/reglages-jed.md.
"""

from horilla.settings import *  # noqa: F401,F403
from horilla.settings import INSTALLED_APPS, MIDDLEWARE, SIDEBARS

APPLICATIONS_JED = [
    "jed_fiches_poste",
    "jed_politiques",
    "jed_conges",
    "jed_reprise",
    "jed_socle",
]

# Les listes sont complétées sur place, sans en créer de nouvelles : des
# applications de Horilla (horilla_api, geofencing…) ajoutent elles-mêmes des
# entrées à ces listes au chargement, et une copie les perdrait.
INSTALLED_APPS += [app for app in APPLICATIONS_JED if app not in INSTALLED_APPS]

# En dernier : les décisions sur une demande de congé s'exécutent dans une
# transaction (voir jed_conges/middleware.py).
MIDDLEWARE += [
    intergiciel
    for intergiciel in [
        "jed_conges.middleware.DecisionsDeCongeEnTransaction",
        "jed_socle.protection.ExportReserveAuxRH",
    ]
    if intergiciel not in MIDDLEWARE
]

# Applications JED qui ajoutent une entrée au menu latéral.
SIDEBARS += [app for app in ["jed_fiches_poste", "jed_conges", "jed_socle"] if app not in SIDEBARS]

# --- Congés (lot L3) --------------------------------------------------------
# Décisions D1 à D7 de data/referentiels/regles-conges-horilla.md (section 1).
# Elles ne sont pas encore prises : chaque réglage porte la recommandation du
# document. Un réglage se change dans .env (même nom), sans toucher au code,
# puis les commandes jed_conges_parametrage et jed_conges_attribution se
# rejouent. Les nombres de jours des droits, eux, sont dans data/parametres/.
import os  # noqa: E402


def _reglage(nom, defaut):
    return os.environ.get(nom, defaut).strip()


# D1 — « ouvrables » (lundi à samedi, 2 jours par mois) ou « ouvres » (lundi à vendredi).
JED_CONGES_UNITE = _reglage("JED_CONGES_UNITE", "ouvrables")
# D2 — types d'emploi de Horilla qui ont droit aux congés, séparés par des virgules.
# Les vacataires sous contrat de travail ne se distinguent pas encore des
# prestataires dans Horilla : seuls les permanents sont retenus pour l'instant.
JED_CONGES_TYPES_EMPLOI = [
    nom.strip() for nom in _reglage("JED_CONGES_TYPES_EMPLOI", "Permanent").split(",") if nom.strip()
]
# D3 — prise par anticipation des jours acquis avant 12 mois de service : « oui » ou « non ».
JED_CONGES_PRISE_ANTICIPEE = _reglage("JED_CONGES_PRISE_ANTICIPEE", "oui")
# D4 — délai minimal, en jours, entre la demande et le départ en congé annuel.
JED_CONGES_DELAI_DEMANDE = int(_reglage("JED_CONGES_DELAI_DEMANDE", "15"))
# D5 — au-delà de ce nombre de jours, un congé annuel passe par le Directeur exécutif.
JED_CONGES_SEUIL_DIRECTEUR = int(_reglage("JED_CONGES_SEUIL_DIRECTEUR", "10"))
# D6 — majoration pour les mères : « ccni » ou « code_du_travail ». Non développée
# dans ce lot (le dossier n'a pas la date de naissance des enfants).
JED_CONGES_MAJORATION_MERES = _reglage("JED_CONGES_MAJORATION_MERES", "ccni")
# D7 — délai pour justifier une maladie : « ccni » (prévenir sous 6 jours,
# certificat dans la semaine), « 48h » ou « 72h ». Contrôlé par les RH.
JED_CONGES_JUSTIFICATIF_MALADIE = _reglage("JED_CONGES_JUSTIFICATIF_MALADIE", "ccni")

# Réglages provisoires hors D1 à D7, à confirmer par le chef de projet.
# Postes qui tiennent les niveaux « RH » et « Directeur exécutif » du circuit.
JED_CONGES_POSTE_RH = _reglage("JED_CONGES_POSTE_RH", "Responsable ressources humaines")
JED_CONGES_POSTE_DIRECTEUR = _reglage("JED_CONGES_POSTE_DIRECTEUR", "Directeur exécutif")
JED_CONGES_TYPES_EMPLOI_STAGIAIRES = [
    nom.strip() for nom in _reglage("JED_CONGES_TYPES_EMPLOI_STAGIAIRES", "Stagiaire").split(",") if nom.strip()
]
# Démarrage des congés dans Horilla (décision du 9 décembre 2026, section 8 du
# document) : aucune attribution n'est datée d'avant, les compteurs partent de là.
import datetime as _datetime  # noqa: E402

JED_CONGES_DEMARRAGE = _datetime.date.fromisoformat(_reglage("JED_CONGES_DEMARRAGE", "2027-01-01"))
# Groupe dont les membres saisissent les reliquats antérieurs au démarrage.
JED_CONGES_GROUPE_RH = _reglage("JED_CONGES_GROUPE_RH", "RH")
# Pas de saisie du reliquat, en jours (décision du 10 décembre 2026 : la
# demi-journée, plus petite durée qu'une demande de congé sait poser).
JED_CONGES_PAS_RELIQUAT = float(_reglage("JED_CONGES_PAS_RELIQUAT", "0.5").replace(",", "."))
# Pièce jointe à une saisie de reliquat (décision du 10 décembre 2026) :
# extensions admises, séparées par des virgules, et taille maximale en Mo.
JED_CONGES_PIECE_EXTENSIONS = [
    nom.strip().lower().lstrip(".")
    for nom in _reglage("JED_CONGES_PIECE_EXTENSIONS", "pdf,jpg,jpeg,png").split(",")
    if nom.strip()
]
JED_CONGES_PIECE_TAILLE_MAX_MO = int(_reglage("JED_CONGES_PIECE_TAILLE_MAX_MO", "10"))
# Fêtes à date fixe : « par_annee » (une ligne par année du document) ou
# « recurrent » (une seule ligne, case « récurrent » de Horilla).
JED_FERIES_DATES_FIXES = _reglage("JED_FERIES_DATES_FIXES", "par_annee")

# Pendant les tests, les fichiers joints vont dans un dossier temporaire : le
# dossier media/ de ce répertoire est celui que sert l'application.
import sys  # noqa: E402

if sys.argv[1:2] == ["test"]:  # la sous-commande, pas un argument qui vaudrait « test »
    import atexit
    import shutil
    import tempfile

    MEDIA_ROOT = tempfile.mkdtemp(prefix="jed-tests-media-")
    atexit.register(shutil.rmtree, MEDIA_ROOT, ignore_errors=True)
