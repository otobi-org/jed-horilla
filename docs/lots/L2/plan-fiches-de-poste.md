# Plan technique — fiches de poste (lot L2)

3 décembre 2026. Fiche de la tâche : `data/referentiels/fiches-de-poste-horilla.md` (sections 1 à 7). Branche : `lot-L2/fiches-de-poste`, partie de `jedhr-20`.

## Décisions du chef de projet (3 décembre 2026)

1. Aucune retouche de `horilla/settings/local_settings.py`. Les applications JED sont ajoutées par `jed_config/settings.py`, utilisé par `DJANGO_SETTINGS_MODULE`.
2. La tâche appartient au lot L2.
3. Sur la page du poste, un bloc avec un lien suffit. L'onglet sur la fiche employé est obligatoire.
4. Champ `intitule_court` (50 caractères au plus), obligatoire quand l'intitulé dépasse 50 caractères ; il sert de titre aux offres.
5. Dépendance `Markdown` à version fixée ; le HTML produit est nettoyé.
6. Deux groupes : « RH » (voir, ajouter, modifier) et « Responsable RH » (en plus : valider).
7. Modifier une fiche validée crée une nouvelle version en brouillon ; l'ancienne est archivée à la validation de la nouvelle. La trace auditlog s'y ajoute.
8. Le document source est rangé dans `data/referentiels/`.

## Fichiers

| Chemin | Contenu |
| --- | --- |
| `jed_config/settings.py` | Réglages de Horilla + applications JED + entrée de menu |
| `jed_config/settings_tests.py` | Mêmes réglages sur SQLite, pour les tests rapides |
| `jed_config/requirements.txt` | Dépendances de Horilla + `Markdown==3.11.4` |
| `jed_fiches_poste/models.py` | `FichePoste`, `RattachementPoste`, extension de `JobPosition` |
| `jed_fiches_poste/droits.py` | Qui voit quelle fiche |
| `jed_fiches_poste/contenu.py` | Lecture du document source, Markdown vers HTML, nettoyage |
| `jed_fiches_poste/offres.py` | Création d'une offre non publiée |
| `jed_fiches_poste/forms.py`, `views.py`, `urls.py`, `sidebar.py`, `extensions.py` | Écrans et branchements |
| `jed_fiches_poste/management/commands/jed_fiches_poste_import.py` | Import initial |
| `jed_fiches_poste/migrations/` | Une migration initiale, réversible |
| `jed_fiches_poste/locale/fr/` | Libellés français |
| `jed_fiches_poste/tests/` | Tests écrits avant le code |
| `docs/procedures/reglages-jed.md` | Mise en service de `jed_config.settings` |

Aucun fichier du cœur de Horilla n'est modifié.

## Modèle de données

`FichePoste` hérite de `HorillaModel` (création, modification, auteur). Champs de la fiche de tâche, plus :

- `intitule_court` (décision 4) ;
- `version_precedente` : lien vers la fiche que cette version remplace.

`RattachementPoste` lie une fiche à un poste, avec un indicateur `en_vigueur`.

Conséquences de la décision 7, à connaître :

- Une nouvelle version est une **nouvelle ligne**. La référence n'est donc plus unique seule : c'est le couple (référence, version) qui l'est. Deux contraintes s'y ajoutent : au plus un brouillon et au plus une fiche validée par référence.
- Pendant qu'une version 2 est en brouillon, la version 1 validée reste en vigueur. Les rattachements du brouillon de révision sont enregistrés avec `en_vigueur = faux` et basculent à la validation.
- La règle « un poste a au plus une fiche non archivée » est tenue en base par une contrainte d'unicité sur le poste, limitée aux rattachements en vigueur. Elle est aussi vérifiée dans le formulaire.
- Le numéro de version est attribué à la création du brouillon de révision (version précédente + 1).

## Branchements dans Horilla

| Besoin | Mécanisme de Horilla utilisé |
| --- | --- |
| Adresses de l'application | `urlpatterns.append(...)` dans `apps.py`, comme les applications de Horilla |
| Menu latéral | `sidebar.py` et réglage `SIDEBARS` |
| Onglet de la fiche employé | `EmployeeProfileView.add_tab(...)` |
| Bloc sur la page du poste | Extension de vue (`HorillaViewInheritMixin`) et méthode ajoutée à `JobPosition` par `_inherit` |
| Historique | `auditlog.register(FichePoste)` et liste des versions |
| Texte riche | Éditeur Summernote déjà chargé par Horilla ; affichage par le filtre `sanitize_html` |
| PDF | `xhtml2pdf`, déjà dans les dépendances (`wkhtmltopdf` n'est pas installé sur le serveur) |

## Droits

- Permissions : `view`, `add`, `change` (Django) et `valider_ficheposte`.
- Groupes « RH » et « Responsable RH », créés après la migration s'ils n'existent pas.
- Valider et archiver demandent `valider_ficheposte`.
- Aucun écran ne supprime une fiche.
- « Créer une offre » demande le droit de valider les fiches et le droit Horilla `recruitment.add_recruitment`, qui n'est donné à aucun des deux groupes : le chef de projet l'attribue aux personnes.
- Sans le droit de voir toutes les fiches : un agent voit la fiche **validée** de son poste, un responsable celles des postes de son équipe, à tous les niveaux en dessous de lui, en lecture seule.

## Import

Règles de la section 5 de la fiche de tâche. Précisions :

- la société est la seule société de la base, ou celle donnée par `--societe` ;
- le texte sous un intertitre `####` (FP-11, version du CREPE) est réparti dans les mêmes rubriques, précédé de cet intertitre ;
- une fiche dont une version est validée ou archivée n'est jamais touchée ;
- un brouillon modifié dans Horilla depuis l'import n'est pas écrasé, sauf `--forcer FP-xx` ;
- un rattachement à un poste n'est jamais supprimé par l'import.

## Tâches

1. Tests (modèle, validation, droits, onglet, offre, import).
2. Modèles et migration.
3. Lecture du document et import.
4. Écrans, droits, onglet, bloc du poste, offre, PDF.
5. Libellés français.
6. Tests sous PostgreSQL, relecture par jed-relecteur.

## Hors de ce plan

- `migrate` et l'import réel sur la base en service : après accord du chef de projet.
- Modification des unités systemd pour `DJANGO_SETTINGS_MODULE` : procédure écrite, non appliquée.

## Questions pour le chef de projet

Les questions de ce plan ont reçu leur réponse le 3 décembre 2026 : voir `docs/lots/L2/journal.md`.
