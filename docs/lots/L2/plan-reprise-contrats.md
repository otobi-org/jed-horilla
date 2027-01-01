# Plan : reprise des vrais contrats

Lot L2 (DP-04, DP-05 ; alertes de `jed_socle`). Suite de `plan-jed-socle.md` et `plan-reprise-socle.md`. Plan proposé le 1er janvier 2027. **Remplacé le même jour** par la procédure d'import complet ([import-du-personnel.md](../../procedures/import-du-personnel.md)) : les RH préparent un nouveau fichier complet, et les contrats en deviennent la feuille « Contrats ». Ce plan reste comme trace de l'état des lieux et des décisions 1 à 4, reprises dans la procédure.

## État des lieux (base en service et registre, totaux seulement)

- 105 contrats dans Horilla, tous des coquilles créées automatiquement par Horilla le 3 décembre 2026 : salaire 0, pas de date de fin, aucun complément `jed_socle`. 79 agents actifs n'ont aucun contrat (60 vacataires, 16 permanents, 3 stagiaires).
- Le registre (section 7 du fichier de reprise) donne un type de contrat pour 182 agents et une date de fin pour 63 : Prestation 75, Vacation 59, CDD 30, CDI 15, Stage 3, vide 1. Toutes les dates de fin tombent en 2028. Il ne donne ni le début du contrat en cours, ni la période d'essai, ni les contrats antérieurs.

## Décisions du chef de projet (1er janvier 2027)

1. Les données viennent d'un **classeur des contrats rempli par les RH**, pré-rempli avec le type et la fin pris au registre.
2. Les **contrats vides créés par Horilla sont complétés à l'import** (pas de second contrat). Rien n'est supprimé.
3. **Prestation et Vacation attendent la réponse des RH** (contrat de travail ou non, paie ou non, type « Vacation » à créer ou non). CDI, CDD et stage s'importent ; les lignes Prestation et Vacation sont lues, contrôlées et comptées, mais pas importées.
4. **Salaire laissé à 0** jusqu'au lot paie (L4). Aucun salaire dans le classeur.

## Le classeur (`jed_reprise_contrats_modele`)

Hors du dépôt (refus d'écrire dans un dépôt git, fichier en 600), comme le classeur de complétude.

Feuille « Contrats », **une ligne par contrat** : la ligne pré-remplie est le contrat en cours ; les RH ajoutent une ligne par contrat antérieur du même agent (renouvellements, CDD précédents), avec le même matricule.

| Colonne | Contenu |
| --- | --- |
| Matricule | clé ; repère |
| Nom, Département, Type d'emploi | repères, non importés |
| Type de contrat | code ou libellé de la liste des types (feuille « Listes »), ou Prestation / Vacation tels quels ; pré-rempli depuis le registre (CDI, CDD, Stage → codes) |
| Début | AAAA-MM-JJ ou JJ/MM/AAAA ; obligatoire |
| Fin | vide pour un CDI ; pré-remplie depuis le registre |
| Fin de la période d'essai | facultative |
| Déposé à l'inspection le | facultative |
| Remarques des RH | non importée |

Les contrats déjà repris (non vides) sont pré-remplis, pour qu'un classeur renvoyé tel quel ne change rien.

## L'import (`jed_reprise_contrats`)

Mêmes principes que `jed_reprise_complements` : essai à blanc (`--simuler`), tout ou rien (une anomalie bloquante annule tout), relecture en base de chaque écriture, rapport qui ne cite que des matricules, des numéros de ligne, des champs et des totaux, jamais une date ni un nom.

Pour chaque agent du classeur, ses lignes sont triées par date de début ; la dernière est le contrat en cours.

- **Contrat en cours** : si l'agent n'a qu'un contrat et que c'est une coquille (salaire 0, sans date de fin, sans complément `jed_socle`), il est complété (début, fin, nom, statut) ; s'il n'a aucun contrat, un contrat est créé ; s'il a déjà un vrai contrat, c'est un écart, rien n'est écrit pour cet agent. Statut : actif ; Horilla le passe lui-même en « échu » si la fin est passée.
- **Contrats antérieurs** : créés avec le statut « échu ».
- **Complément `jed_socle`** de chaque contrat : type, fin d'essai, dépôt à l'inspection ; chaque contrat pointe vers le précédent (`contrat_precedent`), ce qui donne le rang de renouvellement et le cumul des CDD.
- **Salaire** : 0. Département, poste et rôle : recopiés par Horilla depuis la fiche de l'agent.
- **Prestation, Vacation** : lignes contrôlées, comptées « en attente de décision RH », non importées ; un agent qui n'a que de telles lignes reste sans contrat repris.
- Le signal de Horilla qui crée un contrat vide est débranché pendant l'import, comme dans `jed_reprise_complements`.

## Contrôles

Anomalies bloquantes :

- matricule inconnu ou agent inactif ; type hors liste (ni code, ni libellé, ni Prestation / Vacation) ; début absent ou illisible ; fin ou date illisible ; fin avant le début ;
- CDD sans fin ; CDI avec une fin ;
- fin d'essai hors du contrat ; dépôt à l'inspection dans le futur ;
- deux contrats du même agent qui se chevauchent ;
- contrat antérieur sans fin ;
- date de début après aujourd'hui pour un contrat antérieur.

Signalés sans bloquer (à vérifier par les RH) :

- début du premier contrat différent de la date d'entrée dans Horilla ;
- dernier contrat échu pour un agent actif.

Les limites légales (durée, renouvellements, cumul) ne sont pas des anomalies d'import : ce sont les alertes de `jed_socle`, qui apparaîtront après l'import.

## Tests (écrits avant le code)

- fonctions pures : lecture des dates, type (code, libellé, Prestation / Vacation), chaque anomalie, tri et chaînage des lignes d'un agent, chevauchement ;
- commande : coquille complétée (un seul contrat à la fin), création pour un agent sans contrat, contrats antérieurs échus et chaînés (rang de renouvellement, alerte de cumul), vrai contrat existant = écart, Prestation / Vacation comptées sans import, essai à blanc, tout ou rien, rapport sans date ni nom, classeur renvoyé tel quel sans changement, aucun contrat vide créé par Horilla ;
- modèle du classeur : une ligne par agent actif, pré-remplissage depuis le registre et depuis les contrats déjà repris, refus dans un dépôt, fichier en 600.

## Points à valider par le chef de projet

- Les deux cas « signalés sans bloquer » (premier contrat différent de la date d'entrée ; dernier contrat échu pour un agent actif) : non bloquants, ou bloquants ?
- Faut-il que l'import complète la date d'entrée manquante (80 agents) avec le début du premier contrat ? Proposition : non, la date d'entrée reste dans le classeur de complétude ; l'écart est seulement signalé.

## Ce que ce plan ne fait pas

- Salaires et éléments de rémunération (lot L4).
- Statut des prestataires et des vacataires (question aux RH).
- Pièce jointe du contrat signé.
