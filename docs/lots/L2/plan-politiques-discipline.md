# Plan technique — politiques, discipline et FAQ (lot L2)

3 décembre 2026. Fiche de la tâche : `data/referentiels/ethique-discipline-horilla.md`. Branche : `lot-L2/politiques-discipline`, partie de `jedhr-20`. Rattachement au lot L2 confirmé par le chef de projet.

## Décisions du chef de projet (3 décembre 2026)

1. Le document est un projet à valider : les politiques sont chargées **non publiées** (sans « visible par tous »). La FAQ, qui n'a pas de brouillon dans Horilla, attend la validation.
2. Les passages « Proposition à valider » et « À trancher » sont **laissés de côté** et listés dans le rapport d'import. Les cinq types d'actions disciplinaires de la CCNI sont chargés.

## Ce que fait la tâche

Aucun écran nouveau : Horilla a déjà la page « Politiques et discipline » (`/employee/policies-discipline/`), avec ses politiques (`employee.Policy`), ses types d'actions (`employee.Actiontype`) et sa FAQ (`helpdesk.FAQ`). La tâche les remplit par une commande rejouable.

| Chemin | Contenu |
| --- | --- |
| `data/referentiels/ethique-discipline-horilla.md` | Document source, avec les titres courts ajoutés (section 1) |
| `jed_politiques/contenu.py` | Lecture du document, Markdown vers HTML nettoyé |
| `jed_politiques/models.py` | `ElementImporte` : trace de chaque ligne écrite (code, identifiant, empreinte) |
| `jed_politiques/management/commands/jed_politiques_import.py` | Import |
| `jed_politiques/tests/` | Tests écrits avant le code |

Aucun fichier du cœur n'est modifié. Une migration, réversible, crée la table des traces.

## Règles de l'import

- Sans `--publier` : politiques non publiées, types créés, FAQ non chargée. Avec `--publier` : politiques visibles de tous, FAQ chargée ; une politique modifiée ou ciblée par les RH dans Horilla n'est pas publiée par l'import. L'import ne dépublie jamais.
- Un élément resté tel que l'import l'a écrit est mis à jour ; modifié dans Horilla, il n'est pas écrasé ; supprimé dans Horilla, il n'est pas recréé. `--forcer CODE` passe outre (P1 à P10, S-LICENCIEMENT et les autres types par leur intitulé, FAQ-01 à FAQ-22).
- Une ligne de même intitulé créée à la main n'est ni doublée ni modifiée.
- Le titre d'une politique tient en 50 caractères : au-delà, l'import prend le titre court du document, ou refuse le document.
- Les pièces jointes ne sont pas chargées : les fichiers ne sont pas dans le dépôt. Elles se joignent dans Horilla.

## Limites connues

- **L'API du cœur ne respecte pas « non publiée ».** `GET /api/v1/employee/policies/` (`horilla_api/api_views/employee/views.py`) renvoie toutes les politiques, texte compris, à tout utilisateur connecté. De même, les pièces jointes d'une politique se lisent par tout utilisateur connecté (`employee/policies.py`, `get_attachments`). Décision du chef de projet attendue avant l'import en service.
- Un document dont un passage « à valider » ou « à trancher » resterait dans le texte chargé est refusé.
- P10, étape 5 : une fois la proposition retirée, il reste « Le N+1 et/ou les RH » pour toute décision, alors que le document dit (écart n° 10) que ce point n'est pas précisé. À trancher.
- Type « Licenciement », blocage de la connexion : Horilla désactive le compte dès la date de début de l'action disciplinaire (`employee/scheduler.py`), pas à la date de sortie comme l'écrit le document, et ne le réactive jamais. À trancher avant la première saisie d'un licenciement.
- Une politique non publiée ne se modifie pas dans l'écran de Horilla sans cibler un employé, un département ou un poste (`PolicyForm.clean`), qui la verra alors.

- `jed_politiques` réutilise deux fonctions de `jed_fiches_poste` (`nettoyer_html`, `tout`) : à déplacer dans `jed_socle` quand il existera.
- P9 et la question 14 de la FAQ citent le délai de 72 heures de la procédure, que le document demande de trancher (72 ou 48 heures).
- L'effacement des sanctions après 6 mois ou un an n'est pas géré : hors de cette tâche, à décider.

## Hors de ce plan

`migrate` et l'import sur la base en service : après relecture et fusion.
