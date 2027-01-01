# Plan : reprise des champs du dossier JED (jed_socle) depuis le classeur des RH

Lot L2. Suite de `plan-reprise-complements.md` (outil `jed_reprise_complements`) et de `plan-jed-socle.md`.

## Décisions du chef de projet (1er janvier 2027)

1. La colonne « Situation matrimoniale » remplit la fiche Horilla **et** la situation du dossier JED. Le veuvage, absent de la liste, se saisit à l'écran dans le dossier JED (d'après la colonne « Remarques des RH »).
2. La colonne « Nombre d'enfants » ne remplit **pas** les enfants à charge du dossier JED, tant que les RH n'ont pas confirmé la définition d'un enfant à charge (fiche jed_socle, question ouverte).
3. Une catégorie ou un échelon inconnu de la table est une anomalie bloquante, comme pour tout autre champ. Tant que la convention manque, l'option `--champs` permet d'importer le reste sans la classification. La colonne « Cadre (oui/non) » ne s'importe pas : elle sert à contrôler la cohérence avec la catégorie.
4. Deux champs s'ajoutent au dossier JED : **matricule du registre** (unique) et **nationalité**. Migration `jed_socle.0002`, réversible, qui ajoute deux colonnes à la table du dossier JED, sans toucher à Horilla.

## Colonnes lues

Les en-têtes existent déjà dans le classeur remis le 31 décembre 2026 (colonnes « à venir ») : le classeur n'a pas à être refait.

| Champ (`--champs`) | Colonne(s) | Cible |
| --- | --- | --- |
| `situation_jed` | Situation matrimoniale | `DossierSocle.situation` |
| `matricule_registre` | Matricule du registre | `DossierSocle.matricule_registre` (nouveau) |
| `ipres` | N° IPRES | `DossierSocle.numero_ipres` |
| `css` | N° CSS | `DossierSocle.numero_css` |
| `piece` | Type de pièce d'identité, N° de pièce d'identité | `DossierSocle.type_piece`, `numero_piece` |
| `nationalite` | Nationalité | `DossierSocle.nationalite` (nouveau) |
| `classification` | Catégorie, Échelon, Cadre (oui/non) | `DossierSocle.categorie`, `echelon` |

« Remarques des RH » n'est jamais importée.

## Règles d'import

Les mêmes que pour les champs Horilla : une case vide ne change rien ; une donnée absente est complétée ; une valeur différente n'est pas écrasée (écart signalé), sauf champ cité par `--remplacer` ; une anomalie annule tout l'import réel ; chaque écriture est relue en base ; le rapport ne cite que des matricules, des champs et des totaux, jamais une valeur.

Un dossier JED absent est créé pour l'agent. Dans un dossier existant, la situation « célibataire » est la valeur par défaut du modèle : elle est traitée comme absente (même règle que la situation de Horilla), donc complétée par le fichier.

### Option `--champs`

Pour appliquer la décision 3, une anomalie sur un champ que `--champs` n'a pas retenu ne bloque plus l'import ; elle reste dans le rapport, dans une section « Anomalies non bloquantes (champ non retenu) », pour que les RH corrigent aussi ces colonnes : avec `--champs ipres,css`, une catégorie inconnue n'annule rien. Ce changement vaut aussi pour les champs de Horilla. Les anomalies qui portent sur la ligne elle-même (matricule inconnu, inactif ou en double) bloquent toujours. Une anomalie sur « Situation matrimoniale » concerne `situation` et `situation_jed`.

## Contrôles

| Champ | Anomalie |
| --- | --- |
| matricule du registre | plus de 30 caractères ; en double dans le fichier ; déjà pris par un autre agent |
| N° IPRES, N° CSS | plus de 30 caractères (espaces retirés) ; en double dans le fichier ; déjà pris par un autre agent. Comparés sans espaces ni casse. **Aucun contrôle de format** : la forme des numéros n'est pas connue (question aux RH). |
| pièce | type sans numéro, numéro sans type ; type absent de la liste des types de pièce (code ou libellé, casse ignorée) ; numéro de plus de 50 caractères |
| nationalité | plus de 50 caractères. Texte libre. |
| classification | catégorie absente de la table (cherchée par code, puis par libellé) ou ambiguë (même code, ou même libellé, pour plusieurs catégories) ; échelon sans catégorie ; échelon qui n'appartient pas à la catégorie ; « Cadre » autre que oui / non ; « Cadre » contraire au statut de la catégorie. « Cadre » rempli sans catégorie n'est pas contrôlé. |
| situation du dossier JED | valeur hors liste (déjà contrôlée pour Horilla) |

## Classeur des RH (`jed_reprise_modele`)

Les colonnes gardent leurs noms et leur ordre. Les champs du dossier JED déjà connus sont pré-remplis, comme ceux de Horilla ; la situation « célibataire » par défaut ne l'est pas. Le mode d'emploi est mis à jour : ces colonnes sont maintenant importées, le veuvage et les enfants à charge se saisissent à l'écran.

## Tests (écrits avant le code)

- fonctions pures : chaque anomalie du tableau ci-dessus, une ligne correcte par champ, casse et espaces ignorés ;
- commande : création du dossier, complétion, écart non écrasé, `--remplacer`, unicité contre la base, classification avec table vide (anomalie) puis remplie, célibataire par défaut complété, veuf non écrasé, `--champs` sans classification, relecture, rapport sans valeur ;
- modèle : les deux nouveaux champs, unicité du matricule du registre, onglet et formulaire ;
- migration 0002 : appliquée puis défaite à la main sur la base de test (pas de test automatique, voir les limites).

## Limites connues

- Pas de contrôle de format des numéros IPRES, CSS et de pièce tant que la règle n'est pas connue.
- Le numéro de pièce n'est pas unique (deux agents ne devraient pas partager une pièce, mais aucune règle ne l'impose aujourd'hui).
- La nationalité est un texte libre, sans liste.
- Enfants à charge, conjoint sans revenu, résidence fiscale et justificatifs ne sont pas dans le classeur : saisie à l'écran.
- Le matricule du registre est comparé tel quel (casse comprise), comme l'impose l'unicité du modèle ; l'IPRES et la CSS sont comparés sans espaces ni casse. Question au chef de projet : faut-il normaliser aussi le matricule du registre ?
- Une catégorie, un échelon ou un type de pièce désactivé n'est pas pré-rempli dans le classeur : la case reste vide, et l'import ne change donc rien au dossier.
- Une pièce incomplète en base (type sans numéro, ou l'inverse) n'est pas pré-remplie dans le classeur ; à l'import, elle est complétée si ce qui est en base concorde avec le fichier, sinon c'est un écart. Un type désactivé redonné dans le fichier est « hors liste ».
- La situation du dossier JED (marié ou divorcé) est pré-remplie dans la colonne « Situation matrimoniale » quand la fiche Horilla n'en a pas : au réimport, elle complète aussi la fiche Horilla (décision 1 : une seule case pour les deux).
- Une catégorie se cherche d'abord par son code, puis par son libellé.
- Un refus du dossier JED à l'enregistrement est signalé comme tel (« dossier JED refusé à l'enregistrement »), distinct d'un refus de Horilla.
- Non couverts par un test automatique : l'application puis le retour arrière de la migration 0002 (vérifiés à la main sur la base de test) et une relecture en base qui diverge.
