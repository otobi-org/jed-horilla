# Plan technique — congés et jours fériés (lot L3)

3 décembre 2026. Fiches : `data/referentiels/regles-conges-horilla.md` et `data/referentiels/jours-feries-senegal-2026-2028.md`. Branche : `lot-L3/conges`, partie de `jedhr-20`. Plan approuvé par le chef de projet le 3 décembre 2026, après lecture du module `leave/` de Horilla.

Les documents de référence sont des projets : les décisions D1 à D7 ne sont pas prises. Tout ce qui en dépend est un réglage nommé, provisoire.

## Ce que fait la tâche

Aucun fichier du cœur n'est modifié. L'application `jed_conges` est ajoutée par `jed_config/settings.py`. Une migration, réversible, crée quatre tables propres à JED.

| Chemin | Contenu |
| --- | --- |
| `data/parametres/conges-types.csv` | Les 10 types de la section 3 : droits, périodes, report, circuit, population |
| `data/parametres/conges-majorations-anciennete.csv` | Barème daté des majorations pour ancienneté |
| `jed_conges/feries.py`, commande `jed_jours_feries` | Jours fériés de la section 5 du document |
| `jed_conges/parametres.py`, commande `jed_conges_parametrage` | Types de congé, repos hebdomadaire, barème ; rapport des décisions D1 à D7 |
| commande `jed_conges_attribution` | Attribution des types par population (section 7) |
| commande `jed_conges_majorations` | Majoration annuelle pour ancienneté (section 9) |
| commande `jed_conges_controle` | 6 jours obligatoires et plafond de report (section 9) |
| `jed_conges/circuit.py` | Circuit de validation par type de congé (section 5) |
| `jed_conges/controles.py` | Contrôles à la demande : ancienneté, délai (D4), prise anticipée (D3) |
| `jed_conges/models.py` | `ElementParametre` (traces), `RegleTypeConge`, `MajorationAnciennete`, `MajorationAppliquee` |
| `jed_conges/middleware.py`, `jed_conges/correctif_coeur.py` | Décisions en transaction ; ordre des niveaux (correctif approuvé) |
| `jed_conges/tests/` | 126 tests, écrits avant le code, lancés sous PostgreSQL |

Toutes les commandes qui écrivent ont `--dry-run`. `jed_conges_controle` n'écrit rien dans la base.

## Réglages nommés (`jed_config/settings.py`, modifiables dans `.env`)

| Décision | Réglage | Valeur provisoire |
| --- | --- | --- |
| D1 | `JED_CONGES_UNITE` | `ouvrables` (ou `ouvres`) |
| D2 | `JED_CONGES_TYPES_EMPLOI` | `Permanent` |
| D3 | `JED_CONGES_PRISE_ANTICIPEE` | `oui` |
| D4 | `JED_CONGES_DELAI_DEMANDE` | `15` |
| D5 | `JED_CONGES_SEUIL_DIRECTEUR` | `10` |
| D6 | `JED_CONGES_MAJORATION_MERES` | `ccni` (non développée) |
| D7 | `JED_CONGES_JUSTIFICATIF_MALADIE` | `ccni` (contrôle des RH, rien n'est bloqué) |
| — | `JED_CONGES_POSTE_RH`, `JED_CONGES_POSTE_DIRECTEUR` | intitulés des deux postes qui tiennent les niveaux « RH » et « DE » |
| — | `JED_CONGES_TYPES_EMPLOI_STAGIAIRES` | `Stagiaire` |
| — | `JED_FERIES_DATES_FIXES` | `par_annee` (ou `recurrent`) |

Après un changement de réglage : rejouer `jed_conges_parametrage`, puis `jed_conges_attribution`, et redémarrer les services.

## Ce que le paramétrage de Horilla couvre

- **Acquisition du congé annuel** : remise à zéro mensuelle le 1er du mois, avec report. Le solde monte de 2 jours par mois (D1 : ouvrables). Le plafond du report vaut les droits de 3 ans (72 jours).
- **Plafond de 15 jours des permissions familiales** : solde de 15 jours remis à zéro le 1er janvier, sans report. Horilla refuse une demande qui dépasse le solde.
- **Décompte** : jours fériés et repos hebdomadaire exclus pour les types « hors jours fériés et repos » ; dimanche seul en jours ouvrables. Demi-journées : natif.
- **Maternité** : 98 jours calendaires, sans exclusion.

## Ce que `jed_conges` ajoute

- **Circuit par type de congé.** Horilla ne déclenche les niveaux que par département et nombre de jours. `jed_conges` écrit lui-même les lignes de validation de Horilla à chaque dépôt de demande : N+1, RH, Directeur exécutif selon le type et le seuil D5. Un agent sans responsable va aux RH ; nul ne valide sa propre demande ; un approbateur n'apparaît qu'une fois.
- **Ordre des niveaux.** Un niveau ne valide qu'après les précédents, et seulement une demande en attente. Une demande ne passe à « approuvée » que tous niveaux validés, quel que soit le chemin (écran, lot, API). Une demande refusée ne se ré-approuve pas, sauf par un administrateur.
- **Demande modifiée.** Si le type ou les dates changent après une validation, les validations données sont annulées et le circuit repart du premier niveau.
- **Décisions en transaction** (`jed_conges/middleware.py`). Les vues d'approbation et de refus de Horilla écrivent le solde et la demande sans transaction. Elles sont exécutées dans une transaction : une décision refusée n'écrit rien, solde compris.
- **Contrôles à la demande** : 6 mois d'ancienneté pour la permission familiale, délai D4 pour le congé annuel (les RH peuvent saisir hors délai), 12 mois de service si D3 vaut `non`.
- **Majoration pour ancienneté**, **contrôle annuel** : commandes à lancer par les RH ou le devops.

## Défaut du cœur constaté, et correctif approuvé

`LeaveRequest.multiple_approvals()` lit les niveaux sans les trier, et les vues clôturent la demande quand « le dernier de la liste » valide. Sous PostgreSQL, le vrai dernier niveau peut ne pas clore la demande, ou un niveau intermédiaire la clore. `jed_conges/correctif_coeur.py` remplace cette méthode à l'exécution par une version triée, sans modifier un fichier du cœur. C'est une retouche du comportement du cœur, approuvée par le chef de projet le 3 décembre 2026 (`docs/decisions/2026-12-03-ordre-des-niveaux-de-validation.md`).

## Écarts avec les documents

1. **Fêtes à date fixe** : une ligne par année, non récurrente, au lieu d'une ligne récurrente (Horilla ne garde qu'une occurrence, et le décompte ne lit que la date enregistrée).
2. **Noms courts** : 5 jours fériés et 3 types de congé dépassent 30 caractères ; noms courts ajoutés au document des jours fériés et à la table des types, à valider.
3. **Congé de veuvage** : la section 3 dit « RH, Directeur exécutif », la section 5 « Responsable hiérarchique, RH, Directeur exécutif ». La section 5 est appliquée.
4. **Récupération** : comptée en jours, pas en heures ; solde à zéro, crédité par les RH.
5. **Justificatif** : aucune pièce exigée au dépôt de la demande (Horilla ne sait l'exiger qu'à ce moment-là) ; contrôle par les RH.
6. **Acquisition** : créditée en début de mois, sans tenir compte du « service effectif » ; un agent entré en cours de mois reçoit le mois entier.
7. **Majoration pour les mères** : non développée (pas de date de naissance des enfants).
8. **Stagiaires** : « Absence autorisée » traduite par le type « Absence courte non rémunérée ».
9. **Maternité** : les 8 semaines après l'accouchement ne sont pas contrôlées (Horilla n'a pas la date d'accouchement) ; les 3 semaines supplémentaires se créditent à la main.
10. **D2, salariés en CDD** : la section 7 ouvre les congés aux CDD, « y compris vacataires sous contrat de travail ». Horilla ne distingue pas ces vacataires des prestataires : par défaut, seuls les « Permanent » reçoivent des types de congé. Les CDD attendent cette distinction (ou l'ajout de « Vacataire » au réglage).
11. **Acquisition comptée depuis l'attribution** : le premier crédit mensuel est donné à la date où `jed_conges_attribution` tourne, pas à la date d'entrée. Un agent attribué un mois après son entrée a un mois de droit en moins, à corriger à la main.
12. **Repos hebdomadaire** : le dimanche déclaré dans Horilla vaut aussi pour la présence, la paie et les rapports de Horilla, pas seulement pour les congés.

## Limites connues

- Si la tâche planifiée de Horilla ne tourne pas pendant plus d'un mois, une seule acquisition mensuelle est rattrapée.
- Une demande en attente ne réserve pas le solde : deux demandes en attente peuvent dépasser ensemble le solde ; la seconde est refusée à l'approbation.
- Une permission familiale demandée en décembre pour janvier est contrôlée sur le solde de l'année en cours augmenté du droit de l'année suivante (calcul de Horilla).
- Un niveau qui valide hors de son tour reçoit une page d'erreur de Horilla (« introuvable »), pas un message dans l'écran.
- Un seul titulaire par niveau « RH » et « Directeur exécutif » (le poste), sans suppléance : en son absence, seul un administrateur débloque les demandes. Règle de suppléance à fixer.
- Un responsable hiérarchique hors circuit (maladie, maternité, accident : RH seules) ne peut ni valider ni refuser ; un autre agent des RH que le titulaire non plus.
- Les contrôles à la demande (ancienneté, délai D4) jouent dans les écrans ; leur application aux demandes déposées par l'API n'a pas été vérifiée.
- Approbation en lot par l'API : une seule demande non prête annule tout le lot (par l'écran, elle est ignorée et les autres passent).
- Un changement de responsable hiérarchique, ou un jour férié ajouté qui fait franchir le seuil D5, refait le circuit au prochain enregistrement de la demande et annule les validations données, sans prévenir les valideurs.
- Une demande refusée ne se ré-approuve que par un administrateur ; sinon l'agent en dépose une nouvelle.
- Dans les vues de décision mises en transaction, une erreur inattendue donne une page d'erreur au lieu de la redirection avec message de Horilla.
- Défaut du cœur, hors de ce lot : le refus par l'API (`PUT /api/leave/reject/`) recrédite le solde de celui qui refuse, pas celui du demandeur (`horilla_api/api_views/leave/views.py`). À signaler en amont ; à trancher : fermer les routes de décision de l'API si JED ne l'utilise pas.
- Deux validations simultanées de la même demande ne sont pas verrouillées (comme dans Horilla).
- Le contrôle annuel compte aussi « moins de 6 jours » pour un agent entré en cours d'année.
- Une valeur non numérique pour `JED_CONGES_DELAI_DEMANDE` ou `JED_CONGES_SEUIL_DIRECTEUR` dans `.env` empêche l'application de démarrer.
- Le titulaire du niveau « RH » doit avoir le droit de modifier les demandes de congé (groupe RH), sinon Horilla ne le laisse pas valider s'il n'encadre personne.
- Une condition d'approbation multiple créée dans les réglages de Horilla remplacerait le circuit de JED pour son département : `jed_conges_parametrage` le signale.
- Les tables de `jed_conges` n'existent pas avant `migrate` : aucun essai à blanc n'est possible sur la base en service avant cet accord.
- La reprise des soldes (cas de recette 10) n'est pas dans ce lot.
