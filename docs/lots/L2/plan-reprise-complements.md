# Plan : complétude des dossiers du personnel (lot L2, DP-01, DP-07, DP-08)

31 décembre 2026. Branche `lot-L2/reprise-complements`.

## Pourquoi

La reprise du 2 décembre 2026 a créé 184 agents à partir du registre, mais ce fichier n'avait pas tout. Comptages sur la base en service, agents actifs :

| Donnée | Manquante |
| --- | --- |
| Date d'entrée | 80 |
| Responsable | 61 |
| Poste | 5 |
| Date de naissance | 184 (le registre en a 99, non importées) |
| Adresse | 64 |
| Situation matrimoniale | 184 : toutes à « célibataire », valeur par défaut de Horilla, jamais saisie |
| Nombre d'enfants | 184 |
| Coordonnées bancaires | 184 |

## Décisions du chef de projet (31 décembre 2026)

1. Les RH remplissent un modèle préparé par l'outil. Le fichier rempli reste hors du dépôt (`../donnees-jed/`). Les agents n'en voient que des totaux et des anomalies, sans nom ni valeur.
2. Ce passage remplit les champs qui existent dans Horilla. Le modèle prévoit dès maintenant les colonnes des champs sénégalais : matricule du registre, IPRES, CSS, pièce d'identité, nationalité, catégorie, échelon, cadre. Elles sont conservées dans le fichier et seront importées avec `jed_socle`, après sa fiche et son plan.
3. Les dates de naissance du registre sont importées maintenant, après un essai à blanc, puis un import réel avec l'accord du chef de projet et après une sauvegarde.
4. `jed_reprise` est porté sur Horilla 2.5.0 et étendu.

## Ce que fait l'outil

### `jed_reprise_modele`

Écrit un classeur `.xlsx` hors du dépôt. Il refuse un chemin situé dans le dépôt.

- Feuille « Agents » : une ligne par agent actif, avec le matricule (`Badge ID`), le nom et le département pour que les RH s'y retrouvent, puis une colonne par donnée. La valeur déjà dans Horilla est pré-remplie, pour que les RH la contrôlent. La situation matrimoniale n'est pas pré-remplie : la valeur par défaut n'est pas une donnée. Avec `--registre`, la date de naissance vide est pré-remplie depuis le registre.
- Feuille « Listes » : intitulés exacts des postes, situations matrimoniales admises.
- Feuille « Mode d'emploi » : formats (dates AAAA-MM-JJ, responsable donné par son matricule), règles de l'import.

### `jed_reprise_complements`

Lit le classeur rempli, ou la section 7 du fichier de registre (`--registre`, dates de naissance seulement), et met à jour les agents existants à partir de leur matricule.

- `--simuler` : contrôles et totaux, aucune écriture.
- `--champs` : limite l'import à certaines données (par exemple `date_naissance`).
- Une case vide ne change rien.
- Une case remplie complète une donnée absente de Horilla. Seule exception, la situation matrimoniale « célibataire » de la reprise est considérée comme absente.
- Une valeur différente de celle de Horilla n'est **pas** écrasée : elle est comptée comme écart, avec le matricule et le champ, sans la valeur. Écraser demande une décision du chef de projet, champ par champ (`--remplacer <champ>`).
- Anomalies (matricule, champ, motif, jamais la valeur) :
  - matricule inconnu ou en double ;
  - date illisible, date d'entrée dans le futur ou avant 1960, âge hors de 14 à 80 ans à la date d'entrée ou aujourd'hui ;
  - responsable inconnu, inactif ou l'agent lui-même ;
  - poste inconnu ou d'un autre département ;
  - situation matrimoniale hors liste ;
  - nombre d'enfants non entier ou hors de 0 à 30 ;
  - compte bancaire sans nom de banque, ou l'inverse.
- Une anomalie annule tout l'import réel ; l'essai à blanc liste tout.
- Tout se fait en une transaction. Les totaux de contrôle (lignes lues, champs remplis, inchangés, écarts) sont relus dans la base après écriture.

## Après l'import

- Relancer `jed_conges_attribution` : les agents sans date d'entrée n'ont pas reçu la permission familiale ni le reliquat antérieur à 2027, deux types qui exigent cette date. La commande ne crée que ce qui manque.
- Les responsables nouvellement renseignés entrent dans les circuits d'approbation des congés.

## Tests (écrits avant le code)

Sur des données fictives seulement :
- lecture du classeur et de la section 7 du registre ;
- chaque anomalie ;
- case vide ignorée ;
- complétude d'une donnée absente ;
- écart compté sans écrasement, et `--remplacer` ;
- « célibataire » remplacé ;
- banque créée ou complétée ;
- l'essai à blanc n'écrit rien ;
- une anomalie annule tout ;
- refus d'un chemin de sortie dans le dépôt ;
- aucun nom ni aucune valeur dans la sortie de la commande.

## Hors de ce passage

Les champs sénégalais (`jed_socle`), les contrats (105 aujourd'hui), les salaires et le contrôle des dossiers par les RH.
