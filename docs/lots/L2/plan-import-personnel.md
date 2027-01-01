# Plan technique : import complet du personnel

Lot L2. Met en œuvre [la procédure validée le 1er janvier 2027](../../procedures/import-du-personnel.md) ; scénarios : [scenarios-parcours-agent.md](scenarios-parcours-agent.md).

## Découpage

Chaque étape se termine par des tests verts et un commit.

1. **Cas de référence** : `tests/cas_reference/personnel/` — les trois feuilles du classeur en CSV (`agents.csv`, `dossier.csv`, `contrats.csv`), agents fictifs des scénarios S1, S3, S7, S12, S14 et S16, et `attendus.md` (résultats attendus, rédigés avant le code). Un outil de test construit le classeur `.xlsx` à partir de ces CSV.
2. **Contrôles purs** (`jed_reprise/personnel.py`, sans base) : lecture du classeur (trois feuilles, en-têtes exacts, doublons de colonnes), normalisation de chaque ligne, contrôles qui ne demandent que le fichier (doublons de matricule, de courriel, de numéros ; contrats d'un agent triés, chevauchements, CDD sans fin, CDI avec fin ; cycles de responsables dans le fichier). Reprend les fonctions de `jed_reprise/complements.py` (dates, banque, situation, dossier JED) sans les dupliquer.
3. **Congés** (`jed_conges/attribution.py`) : la règle « quels types de congé sont dus à cet agent à cette date » sort de la commande `jed_conges_attribution` dans une fonction, réutilisée par la commande et par l'import. Nouvelle fonction de recalcul : retire les droits qui ne sont plus dus (seulement sans demande de congé sur ce type), puis attribue. La commande `jed_conges_attribution` garde son comportement ; ses tests ne changent pas.
4. **Import** (`jed_import_personnel`) : une transaction, un point de reprise par agent, signal du contrat vide débranché.
   - références de la base (départements, postes par département, types d'emploi, types de contrat, de pièce, catégories) ;
   - contrôles qui demandent la base (courriel déjà pris par un agent hors fichier, numéros déjà pris) ;
   - écriture, par agent : fiche (`Employee.save` crée le compte d'un nouvel agent), situation professionnelle, banque, dossier JED, contrats et compléments `jed_socle` chaînés ; agents absents du fichier désactivés, compte compris ;
   - recalcul des congés des agents créés ou dont le type d'emploi, le genre ou la date d'entrée a changé ;
   - relecture en base de chaque écriture ; contrôles après import de la procédure ; `--simuler` annule tout.
   - rapport : totaux par feuille et par effet (créés, réécrits, inchangés, désactivés), anomalies bloquantes, signalements ; jamais une valeur.
5. **Modèle du classeur** (`jed_import_personnel_modele`) : trois feuilles pré-remplies depuis Horilla (agents actifs, dossier JED, contrats non vides, ou type et fin du registre avec `--registre`), feuille « Listes », mode d'emploi ; hors dépôt, en 600.
6. **Répétition** : commande ou procédure pour restaurer la dernière sauvegarde dans une base `horilla_repetition` non servie et y lancer l'import avec des réglages qui pointent vers elle (pas de nouveau service).

## Choix techniques

- **Écriture par l'ORM, pas par l'import groupé de Horilla** : l'import groupé crée des contrats vides, retrouve le responsable par son nom et ne sait pas réécrire un agent. `Employee.save` valide (`full_clean`) et crée le compte.
- **Le fichier fait foi** : pour un agent du fichier, chaque champ importé prend la valeur du fichier, y compris vide. Pas de notion d'« écart non écrasé » ici, contrairement à `jed_reprise_complements`.
- **Contrats** : par agent, les contrats du fichier sont rapprochés des contrats existants par date de début ; une coquille (salaire 0, sans fin, sans complément) est réutilisée pour le contrat en cours ; un contrat existant sans correspondant est signalé, jamais supprimé. Le contrat en cours est « actif », les autres « échus » (Horilla passe lui-même en « échu » un contrat dont la fin est passée).
- **Colonnes en attente de règle** : enfants à charge (définition), Prestation et Vacation (statut) : lues et contrôlées, pas importées ; comptées dans le rapport.
- **Identifiant de connexion** inchangé quand le courriel change (question 4 en attente) ; signalé.
- `jed_reprise_complements` et `jed_reprise_modele` restent, pour des compléments ponctuels après l'import.

## Tests

- Scénarios S1, S3, S7, S12, S14, S16 rejoués de bout en bout à partir des CSV de référence : essai à blanc, import, second import sans changement.
- Tests unitaires des contrôles purs, du recalcul des congés et du modèle du classeur.
- Tests de non-régression : `jed_reprise`, `jed_socle`, `jed_conges` en entier.

## Limites connues au départ

- Paie : salaires à 0, aucune donnée de paie (lot L4).
- Règles en attente : enfants à charge, Prestation et Vacation, âge minimum, identifiant de connexion.
- Lignes Prestation et Vacation : le début n'y est pas obligatoire (le registre ne le donne pas) ; les dates saisies sont contrôlées. Un agent sans contrat dans Horilla reçoit dans le modèle une ligne de contrat vide, à compléter (anomalie tant qu'elle l'est) ; avec `--registre`, le type et la fin du registre la pré-remplissent.
- La désignation « direction » n'existe pas dans Horilla : un agent sans responsable est signalé, pas bloqué (la procédure disait « obligatoire, sauf direction »).
