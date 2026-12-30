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

Les congés démarrent le 1er janvier 2027 (réglage `JED_CONGES_DEMARRAGE`). L'attribution peut être lancée avant : elle date tout du démarrage, et le congé annuel part de zéro.

## Reliquats antérieurs à 2027

- Écran : menu « Reliquats de congé », ou `/conges/reliquats/`. Réservé aux membres du groupe `JED_CONGES_GROUPE_RH` (« RH » par défaut) et aux administrateurs.
- Une saisie par agent : l'agent, le reliquat restant en jours, la pièce validée par l'agent. La valeur remplace le solde ; une correction est une nouvelle saisie. L'historique (auteur, date, avant, après, pièce) est sous le formulaire, par pages de 50 saisies, avec un filtre par agent.
- Le reliquat se saisit par demi-journée (réglage `JED_CONGES_PAS_RELIQUAT`, 0,5 par défaut) : une autre valeur est refusée, parce qu'une demande de congé ne pose que des journées ou des demi-journées.
- La pièce est un PDF ou une image JPG ou PNG, de 10 Mo au plus (réglages `JED_CONGES_PIECE_EXTENSIONS` et `JED_CONGES_PIECE_TAILLE_MAX_MO`).
- Échéance fixée par le document : 31 mars 2027.
- Un agent sans date d'entrée dans son dossier ne peut pas recevoir de reliquat : renseigner d'abord la date.
- Tant qu'il reste du reliquat, l'agent le pose avant tout congé annuel, avec le type « Reliquat antérieur à 2027 ».
- Le formulaire de modification d'un solde de Horilla refuse de changer un solde de reliquat. Les autres chemins de Horilla ne sont pas bloqués : mise à jour en lot des soldes, ajout de jours (« Add Available Days »), suppression d'un solde, approbation d'une demande d'allocation, import, API. Ne pas s'en servir pour un reliquat. `jed_conges_controle` signale un reliquat plus haut que la dernière saisie, supprimé, ou plus bas sans congé pris qui l'explique (décision du 10 décembre 2026 : signaler, sans bloquer). Ce contrôle ne voit pas tout : une hausse au plus égale aux congés pris depuis la dernière saisie, ou une baisse au plus égale aux congés pris avant elle, lui échappent ; un congé annulé après une saisie peut sortir à tort en « reliquat sans saisie des RH ». Détail dans `docs/decisions/2026-12-10-reliquat-pas-piece-et-solde-signale.md`.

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
| En fin d'année, et après le 31 mars 2027 | `jed_conges_controle --annee AAAA` | Agents sous les 6 jours obligatoires, soldes au plafond de report, reliquats restants, au-dessus du plafond, sans saisie des RH, supprimés ou baissés hors saisie |

Le détail par agent du contrôle annuel s'obtient avec `--export`, vers un fichier hors du dépôt (par exemple `../donnees-jed/controle-conges-2027.csv`). Les agents `jed-*` ne lisent pas ce fichier.

L'acquisition mensuelle du congé annuel est faite par la tâche planifiée de Horilla (`horilla-scheduler`), qui doit rester en service. Le crédit tombe le dernier jour du mois.

## Tables modifiables depuis l'interface

- Types de congé : écran « Types de congé » de Horilla. Un type modifié dans Horilla n'est plus écrasé par `jed_conges_parametrage` (`--forcer T-CA` pour revenir à la table).
- Circuit, ancienneté exigée, minimum annuel : administration, « Règles JED des types de congé ».
- Barème d'ancienneté : administration, « Barème des majorations pour ancienneté ». Une nouvelle version du barème s'ajoute avec une nouvelle date d'entrée en vigueur.
