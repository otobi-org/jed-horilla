# Congés et jours fériés : paramétrage et tâches périodiques

Application `jed_conges` (lot L3). Règles et limites : `docs/lots/L3/plan.md`. Toutes les commandes se lancent avec `--settings=jed_config.settings` (ou la variable `DJANGO_SETTINGS_MODULE`).

Aucune exécution réelle sur la base en service sans l'accord du chef de projet. Chaque commande s'essaie d'abord avec `--dry-run`.

## Mise en service (une fois, après fusion et `migrate`)

```bash
./venv/bin/python manage.py jed_jours_feries --source data/referentiels/jours-feries-senegal-2026-2028.md --dry-run
./venv/bin/python manage.py jed_conges_parametrage --dry-run
./venv/bin/python manage.py jed_conges_attribution --dry-run
```

Puis les mêmes sans `--dry-run`, dans cet ordre. Avant l'attribution : placer le titulaire du niveau « RH » dans le groupe RH (droit de modifier les demandes de congé).

## Changer une décision D1 à D7

1. Changer le réglage dans `.env` (noms et valeurs : `docs/lots/L3/plan.md`).
2. Rejouer `jed_conges_parametrage`, puis `jed_conges_attribution`.
3. Redémarrer `horilla-web` et `horilla-scheduler`.

Les soldes déjà attribués ne sont pas recalculés quand un droit change.

## Jours fériés

- Une date musulmane est annoncée : corriger la ligne du bloc de la section 5 du document (date, mention « (estimé) » retirée), puis rejouer `jed_jours_feries`. La même ligne est corrigée dans Horilla.
- Une date corrigée directement dans Horilla n'est pas écrasée par la commande ; `--forcer CODE` (par exemple `F-KORITE-2027`) passe outre.
- Une ligne retirée du document reste dans Horilla ; `--retirer` la supprime si elle n'a pas été modifiée.
- Chaque année : ajouter au document les fêtes de la nouvelle année.

## Tâches périodiques

| Quand | Commande | Pourquoi |
| --- | --- | --- |
| Chaque mois, et après une embauche | `jed_conges_attribution` | Nouveaux agents ; permission familiale ouverte après 6 mois |
| Une fois par an | `jed_conges_majorations --au AAAA-MM-JJ` | Jours d'ancienneté. La date d'appréciation de l'ancienneté est à fixer par les RH |
| En fin d'année | `jed_conges_controle --annee AAAA` | Agents sous les 6 jours obligatoires, soldes au plafond de report |

Le détail par agent du contrôle annuel s'obtient avec `--export`, vers un fichier hors du dépôt (par exemple `../donnees-jed/controle-conges-2027.csv`). Les agents `jed-*` ne lisent pas ce fichier.

L'acquisition mensuelle du congé annuel est faite par la tâche planifiée de Horilla (`horilla-scheduler`), qui doit rester en service.

## Tables modifiables depuis l'interface

- Types de congé : écran « Types de congé » de Horilla. Un type modifié dans Horilla n'est plus écrasé par `jed_conges_parametrage` (`--forcer T-CA` pour revenir à la table).
- Circuit, ancienneté exigée, minimum annuel : administration, « Règles JED des types de congé ».
- Barème d'ancienneté : administration, « Barème des majorations pour ancienneté ». Une nouvelle version du barème s'ajoute avec une nouvelle date d'entrée en vigueur.
