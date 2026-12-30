# Plan technique — congés et jours fériés (lot L3)

3 décembre 2026. Fiches : `data/referentiels/regles-conges-horilla.md` et `data/referentiels/jours-feries-senegal-2026-2028.md`. Branche : `lot-L3/conges`, partie de `jedhr-20`. Plan approuvé par le chef de projet le 3 décembre 2026, après lecture du module `leave/` de Horilla.

Les documents de référence sont des projets : les décisions D1 à D7 ne sont pas prises. Tout ce qui en dépend est un réglage nommé, provisoire.

## Ce que fait la tâche

Aucun fichier du cœur n'est modifié. L'application `jed_conges` est ajoutée par `jed_config/settings.py`. Une migration, réversible, crée quatre tables propres à JED.

| Chemin | Contenu |
| --- | --- |
| `data/parametres/conges-types.csv` | Les 11 types de la section 3 : droits, périodes, report, circuit, population |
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
| — | `JED_CONGES_DEMARRAGE` | `2027-01-01` (décision du 9 décembre 2026) |
| — | `JED_CONGES_GROUPE_RH` | `RH` : groupe qui saisit les reliquats |
| — | `JED_CONGES_PAS_RELIQUAT` | `0.5` : pas de saisie du reliquat, en jours (décision du 10 décembre 2026) |
| — | `JED_CONGES_PIECE_EXTENSIONS`, `JED_CONGES_PIECE_TAILLE_MAX_MO` | `pdf,jpg,jpeg,png` et `10` : pièce d'un reliquat (décision du 10 décembre 2026) |
| — | `JED_FERIES_DATES_FIXES` | `par_annee` (ou `recurrent`) |

Après un changement de réglage : rejouer `jed_conges_parametrage`, puis `jed_conges_attribution`, et redémarrer les services.

## Ce que le paramétrage de Horilla couvre

- **Acquisition du congé annuel** : remise à zéro mensuelle le dernier jour du mois (depuis le 9 décembre 2026 ; le 1er auparavant), avec report. Le solde part de zéro et monte de 2 jours par mois (D1 : ouvrables). Le plafond du report vaut les droits de 3 ans (72 jours).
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

## Démarrage au 1er janvier 2027 et reliquat (`lot-L3/demarrage-2027`, 9 décembre 2026)

Section 8 du document, cas de recette 10 et 11. Plan approuvé par le chef de projet le 9 décembre 2026 ; décisions dans `docs/decisions/2026-12-09-demarrage-des-conges-et-reliquat.md`.

| Chemin | Contenu |
| --- | --- |
| `data/parametres/conges-types.csv` | Type « Reliquat antérieur à 2027 » (REL) ; colonnes `acquisition`, `saisie_rh`, `consomme_avant` ; congé annuel sans condition de date d'entrée |
| `jed_conges/migrations/0002_reliquat_et_demarrage.py` | Deux champs sur `RegleTypeConge`, table `SaisieReliquat`. Réversible |
| `jed_conges/reliquats.py` | Saisie du reliquat, contrôle du solde, jours de reliquat restant à poser |
| `jed_conges/views.py`, `urls.py`, `sidebar.py`, gabarit `reliquats.html` | Écran des RH `/conges/reliquats/` : saisie, historique, pièce |
| `jed_conges/tests/test_demarrage.py` | 44 tests : cas 10 et 11, attribution, saisie, écran, contrôle (27 au 9 décembre, 17 ajoutés après la relecture du 10) |

- **Paramétrage** : le crédit mensuel du congé annuel passe du 1er au dernier jour du mois (colonne `acquisition`). Le reliquat est un type payé, à solde, sans remise à zéro.
- **Attribution** : aucune attribution n'est datée d'avant `JED_CONGES_DEMARRAGE` ; lancée en décembre 2026, la commande date tout du 1er janvier 2027. Un type crédité en fin de mois part de zéro. Les agents sans date d'entrée reçoivent le congé annuel, pas le reliquat ni la permission familiale ; ils sont comptés dans le rapport.
- **Saisie du reliquat** : par les membres du groupe `JED_CONGES_GROUPE_RH` et les administrateurs, agent par agent, pièce obligatoire (PDF ou image, 10 Mo au plus ; l'extension et les premiers octets du fichier sont contrôlés), par demi-journée. La valeur saisie est le reliquat restant et remplace le solde. Chaque saisie laisse une ligne `SaisieReliquat` (auteur, date, avant, après, pièce), qui ne se modifie ni ne se supprime.
- **Solde protégé, en partie** : le formulaire de modification d'un solde de Horilla refuse de changer un solde de reliquat (contrôle ajouté par `_inherit` sur `leave.AvailableLeave`, sans toucher au cœur). La mise à jour en lot, l'ajout de jours, la suppression d'un solde et l'approbation d'une demande d'allocation ne passent pas par ce contrôle (relecture du 10 décembre 2026, par lecture du cœur). Décision du chef de projet du 10 décembre 2026 : ces chemins sont signalés par le contrôle, pas bloqués.
- **Ordre de consommation** : au dépôt d'une demande de congé annuel, s'il reste du reliquat non posé (solde moins demandes de reliquat en attente), la demande est refusée.
- **Contrôle annuel** (`jed_conges_controle`) : agents avec un reliquat restant, reliquats au-dessus du plafond de report, reliquats plus hauts que la dernière saisie des RH ou sans saisie, reliquats supprimés après une saisie, reliquats plus bas que la dernière saisie une fois déduits les congés pris.
- **Attribution le dernier jour d'un mois** : la commande donne elle-même le crédit du mois à un type acquis en fin de mois (Horilla ne crédite qu'un solde attribué avant la date du crédit).
- **Traces en service** : les empreintes écrites le 4 décembre 2026 portent sur les champs d'alors ; elles restent reconnues, les dix types en service se mettent à jour sans `--forcer`.

Limites de cette tâche :

- L'ordre de consommation ne joue qu'au dépôt : une demande de congé annuel déposée avant la saisie du reliquat reste valable ; nul n'en est dispensé, RH comprises.
- Un congé à cheval sur le reliquat et le congé annuel demande deux demandes.
- Le solde de reliquat reste modifiable par plusieurs écrans de Horilla et hors des écrans (import de soldes, API, console) : le contrôle annuel le signale, il ne l'empêche pas. Deux limites du signalement : une baisse au plus égale aux congés pris avant la dernière saisie n'est pas vue (le contrôle déduit tous les congés pris sur le type, avant comme après cette saisie) ; une hausse au plus égale aux congés pris depuis la dernière saisie n'est pas vue non plus (le solde est comparé à la valeur saisie, sans déduire les congés pris). Non vérifié : chacun des écrans et des points d'API de Horilla qui écrivent un solde.
- Deux saisies simultanées pour le même agent sont mises en file par un verrou sur l'agent ; ce verrou n'a pas été éprouvé par un test de concurrence.
- Pas de saisie en lot des reliquats : agent par agent, comme le demande le document.
- Un agent déjà attribué avant ce changement garde son solde et sa date de crédit (le 1er) : `jed_conges_parametrage` le signale. Aucune attribution n'était faite en service au 4 décembre 2026 ; non revérifié depuis.
- L'agent entré en cours de mois reçoit le mois entier à la fin du mois (écart 6, inchangé).
- L'écran des reliquats n'a pas été ouvert dans un navigateur ; l'entrée de menu « Reliquats de congé » non plus.
- La pièce est rangée dans `media/jed_conges/reliquats/` ; son adresse directe n'a pas été vérifiée derrière nginx.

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
11. **Acquisition comptée depuis l'attribution** : le premier crédit mensuel tombe à la fin du mois où `jed_conges_attribution` tourne, pas du mois d'entrée. Un agent attribué un mois après son entrée a un mois de droit en moins, à corriger à la main.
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
- Refus par l'API : le cœur recréditait le solde de celui qui refuse. Corrigé à l'exécution par `jed_conges/correctif_coeur.py` (`docs/decisions/2026-12-04-refus-de-conge-par-l-api.md`).
- Deux validations simultanées de la même demande ne sont pas verrouillées (comme dans Horilla).
- Le contrôle annuel compte aussi « moins de 6 jours » pour un agent entré en cours d'année.
- Une valeur non numérique pour `JED_CONGES_DELAI_DEMANDE` ou `JED_CONGES_SEUIL_DIRECTEUR` dans `.env` empêche l'application de démarrer.
- Le titulaire du niveau « RH » doit avoir le droit de modifier les demandes de congé (groupe RH), sinon Horilla ne le laisse pas valider s'il n'encadre personne.
- Une condition d'approbation multiple créée dans les réglages de Horilla remplacerait le circuit de JED pour son département : `jed_conges_parametrage` le signale.
- Les tables de `jed_conges` n'existent pas avant `migrate` : aucun essai à blanc n'est possible sur la base en service avant cet accord.
- Les reliquats se saisissent par l'écran des RH (voir « Démarrage au 1er janvier 2027 ») ; aucun solde n'est importé.
