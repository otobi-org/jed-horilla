# Import du personnel : principes, format et déroulement

Procédure du lot L2. **Validée par le chef de projet le 1er janvier 2027**, à relire avec les RH. Elle remplace, pour le prochain import, la reprise du 2 décembre 2026 et les classeurs de complétude : les RH préparent un nouveau fichier complet, et ce fichier fait foi.

Scénarios de vérification : [scenarios-parcours-agent.md](../lots/L2/scenarios-parcours-agent.md).

## Décisions du chef de projet (1er janvier 2027)

1. **On garde les référentiels et les fiches des agents** (départements, postes, types de congé et de contrat, paramètres ; fiches, comptes de connexion, historique). Le nouvel import, repéré par le matricule, **réécrit toutes les données des agents**. Un agent absent du nouveau fichier est **désactivé, pas supprimé**. Cela suppose des matricules stables.
2. **Les scénarios utilisent des agents fictifs de référence** (`tests/cas_reference/`), jamais de vrais agents (règle 4).
3. **L'import est répété sur une base de répétition** de ce serveur (copie de la dernière sauvegarde, non servie) avant la production.
4. **Ordre de travail** : ce processus d'import d'abord, puis les scénarios du parcours, puis la paie (lot L4, en parallèle dès que le comptable fournit les barèmes), puis les congés recalés sur les nouvelles données.

Les décisions antérieures restent valables : salaire des contrats à 0 jusqu'au lot paie ; Prestation et Vacation en attente de la réponse des RH ; la situation matrimoniale remplit la fiche et le dossier JED ; le nombre d'enfants ne remplit pas les enfants à charge ; une catégorie inconnue bloque.

## Principes

1. **Une seule source, un seul fichier.** Les RH remplissent un classeur unique. Rien n'est saisi à la main dans Horilla pendant la préparation, sinon l'import l'écrasera.
2. **Le matricule est la clé.** Il ne change jamais. Un matricule inconnu de Horilla crée un nouvel agent ; un matricule connu réécrit l'agent.
3. **Le fichier fait foi.** Pour les colonnes importées, la valeur du fichier remplace celle de Horilla, **y compris une case vide**, qui efface la valeur existante. Une colonne obligatoire vide est une anomalie. (Différent des classeurs de complétude, où une case vide ne changeait rien.)
4. **Tout ou rien.** Une seule anomalie bloquante, et rien n'est écrit. Il n'y a pas d'import partiel.
5. **Essai à blanc d'abord, répétition ensuite, production enfin.** Chaque étape a son rapport ; on ne passe à la suivante que si la précédente est propre.
6. **Sauvegarde juste avant la production**, et procédure de retour arrière prête (restauration de cette sauvegarde).
7. **Rapports anonymes.** Le rapport ne cite que des matricules, des numéros de ligne, des noms de champ et des totaux ; jamais un nom, une date, un numéro ou un montant. Les fichiers réels restent dans `../donnees-jed/`, en accès réservé.
8. **Aucune règle inventée.** Un cas que la procédure ne prévoit pas arrête l'import et devient une question pour le chef de projet ou les RH.
9. **Rejouable.** Le même fichier, importé deux fois, donne le même résultat ; le second import ne change rien.

## Le classeur

Le modèle est produit par une commande, pré-rempli avec ce que Horilla connaît (pour que les RH corrigent plutôt que ressaisissent), avec les listes de valeurs admises et un mode d'emploi. Tout est en texte (dates AAAA-MM-JJ ou JJ/MM/AAAA).

### Feuille « Agents » (une ligne par agent)

| Colonne | Obligatoire | Cible |
| --- | --- | --- |
| Matricule | oui | clé |
| Prénom, Nom | oui | fiche |
| Genre | oui | fiche |
| Courriel professionnel | oui | fiche et identifiant de connexion |
| Téléphone | oui | fiche |
| Date de naissance | oui | fiche |
| Adresse | non | fiche |
| Situation matrimoniale | oui | fiche et dossier JED |
| Nombre d'enfants | non | fiche (pas les enfants à charge) |
| Département, Poste | oui | situation professionnelle (référentiel existant) |
| Responsable (matricule) | oui, sauf direction | situation professionnelle |
| Type d'emploi | oui | situation professionnelle |
| Site | non | situation professionnelle |
| Date d'entrée | oui | situation professionnelle ; congés |
| Banque, Agence, Numéro de compte, Code banque | non | coordonnées bancaires |
| Remarques des RH | non | jamais importée |

### Feuille « Dossier JED » (une ligne par agent)

Matricule, matricule du registre, N° IPRES, N° CSS, type et N° de pièce d'identité, nationalité, catégorie, échelon, cadre (contrôle seulement), enfants à charge, conjoint sans revenu, résident fiscal, justificatifs reçus le. Les enfants à charge et la règle des parts attendent la confirmation des RH : tant qu'elle manque, la colonne est lue et contrôlée mais pas importée.

### Feuille « Contrats » (une ligne par contrat)

Matricule, type de contrat, début, fin, fin de la période d'essai, déposé à l'inspection le. Une ligne par contrat, contrats antérieurs compris (renouvellements) : l'import les enchaîne, ce qui donne le rang de renouvellement et le cumul des CDD. Le dernier contrat est le contrat en cours. Salaire : 0 jusqu'au lot paie.

## Ce que fait l'import

| Cas | Effet |
| --- | --- |
| Matricule connu | fiche, situation professionnelle, banque, dossier JED réécrits d'après le fichier |
| Matricule nouveau | agent créé, avec son compte de connexion (identifiant : le courriel) |
| Agent de Horilla absent du fichier | désactivé ; son compte est désactivé ; rien n'est supprimé ; aucun compte n'est créé pour lui. Un compte administrateur (superutilisateur ou « staff ») n'est jamais désactivé : il est signalé. Un agent désactivé qui reste responsable d'agents, d'un recrutement ou d'un accueil est signalé, à réaffecter. Au-delà de 10 agents à désactiver, l'import est bloqué sauf si `--desactivations N` annonce le nombre exact |
| Contrats de l'agent | rapprochés par date de début ; si des dates ont changé et qu'il reste autant de contrats repris (hors contrats terminés) que de lignes, rapprochés dans l'ordre (« date de début corrigée », signalé), seulement si l'ordre des contrats de Horilla suit celui du fichier ; sinon ils sont conservés et signalés ; le contrat vide créé par Horilla devient le dernier contrat du fichier ; les autres sont créés. Le contrat en cours, et le brouillon, suivent le département, le poste et le rôle de la situation professionnelle actuelle (un changement de poste futur n'est pas représenté) ; un contrat échu garde les siens |
| Statut des contrats | échu si sa fin est passée ou si le contrat suivant a commencé ; brouillon s'il commence dans le futur (le contrat en cours le reste) ; en cours sinon |
| Contrat de Horilla absent du fichier | échu ou brouillon : signalé et conservé (et signalé s'il chevauche un contrat du fichier). **En cours, ou brouillon quand le fichier en crée un : anomalie, l'import est annulé** (Horilla n'admet qu'un contrat en cours et qu'un brouillon) ; le message donne la date de début du contrat ; les RH l'ajoutent au fichier ou le clôturent à l'écran |
| Dossier JED, justificatifs | « Justificatifs reçus le » vide : la case « justificatifs reçus » est décochée. Le modèle compte les dossiers cochés sans date avant l'envoi aux RH |
| Courriel modifié | la fiche et le compte prennent le nouveau courriel ; l'identifiant de connexion ne change pas (question 4) ; signalé |
| Nouvel agent dont le courriel est déjà l'identifiant d'un compte | Horilla lui donne un identifiant tiré au hasard ; signalé |

Pendant l'import, le signal de Horilla qui crée un contrat vide est débranché, dans le seul processus de l'import.

## Contrôles

Bloquants : matricule vide, en double ou de forme invalide (la ligne est alors désignée par son rang, jamais par son contenu) ; colonne absente ou renommée ; colonne obligatoire vide ; valeur hors liste (département, poste dans son département, type d'emploi, type de contrat, type de pièce, catégorie, échelon, situation) ; date illisible, dans le futur quand elle ne peut pas l'être, âge hors de 14 à 80 ans, moins de 14 ans à la date d'entrée (seuils à confirmer) ; responsable inconnu, inactif, lui-même, ou cycle de responsables ; courriel en double ou déjà pris ; N° IPRES, N° CSS, matricule du registre ou numéro de compte en double ; contrat : fin avant le début, CDD sans fin, CDI avec une fin, contrats qui se chevauchent, essai hors du contrat, contrat antérieur sans fin ou qui commence dans le futur ; agent actif sans contrat repris, sauf Prestation / Vacation en attente ; contrat en cours de Horilla absent du fichier ; plus de 10 désactivations non annoncées, ou un nombre annoncé différent ; valeur unique déjà prise par un agent absent du fichier.

Signalés sans bloquer : début du premier contrat différent de la date d'entrée ; dernier contrat échu pour un agent actif ; dernier contrat qui commence dans le futur ; lignes Prestation et Vacation en attente de décision ; date de début corrigée ; compte administrateur absent du fichier.

Les limites légales du CDD ne bloquent pas l'import : ce sont les alertes de `jed_socle`, consultées après l'import.

## Déroulement

1. **Modèle.** Je produis le classeur pré-rempli dans `../donnees-jed/`. Le chef de projet le remet aux RH par un moyen sûr (pas de courriel).
2. **Saisie par les RH**, avec le mode d'emploi.
3. **Essai à blanc** sur la base en service : rapport des anomalies, rendu aux RH, qui corrigent. On recommence jusqu'à zéro anomalie bloquante.
4. **Répétition complète** sur la base de répétition : import réel, puis attribution des congés, puis contrôles (ci-dessous). Rapport au chef de projet.
5. **Accord du chef de projet.**
6. **Production** : sauvegarde, import réel, congés, contrôles, rapport. Fenêtre annoncée aux utilisateurs.
7. **Retour arrière** si un contrôle échoue : restauration de la sauvegarde de l'étape 6.

## La base de répétition

Outil : `scripts/exploitation/jed_repetition.py`, avec la configuration des sauvegardes (`/home/ongadmin/.config/jed-sauvegarde/config`). La base s'appelle `horilla_repetition` (réglable par `BASE_REPETITION`) ; ni `horilla-web` ni `horilla-scheduler` ne la servent.

```bash
C=/home/ongadmin/.config/jed-sauvegarde/config
python3 scripts/exploitation/jed_repetition.py --config $C preparer     # copie de la dernière sauvegarde, comptée table par table
python3 scripts/exploitation/jed_repetition.py --config $C lancer --repertoire <code> -- migrate
python3 scripts/exploitation/jed_repetition.py --config $C lancer --repertoire <code> -- jed_import_personnel ../donnees-jed/<classeur>.xlsx --simuler
python3 scripts/exploitation/jed_repetition.py --config $C lancer --repertoire <code> -- jed_import_personnel ../donnees-jed/<classeur>.xlsx
python3 scripts/exploitation/jed_repetition.py --config $C supprimer    # à la fin : la copie contient des données réelles
```

- `--repertoire` donne le code à essayer (une branche de tâche, par exemple) ; par défaut, celui qui est en service.
- Tout ce qui suit `--` est passé à `manage.py`, avec `--settings=jed_config.settings` ajouté s'il manque.
- Gardes : le nom doit contenir « repetition », ne pas être la base en service ni la base d'essai des sauvegardes. La sauvegarde est vérifiée (sommes de contrôle) avant la restauration, et la base est supprimée si la restauration échoue.
- Sur la copie, la configuration du courrier est retirée et le cache Redis n'est pas utilisé : rien ne part vers les agents, rien ne se mêle au cache de la production.
- Si la sauvegarde précède une migration mise en service depuis, `lancer -- migrate` l'applique d'abord à la copie.
- La copie reste sur ce serveur, avec les mêmes protections que la production. On la supprime après chaque répétition.

Premier essai, le 1er janvier 2027, avec le classeur pré-rempli depuis Horilla et le registre (copie de la sauvegarde de 10 h 38, 502 tables, aucun écart) : 184 lignes, 222 anomalies bloquantes, 195 signalements. Ce sont les manques connus : 85 dates de naissance, 80 dates d'entrée, 48 débuts de contrat CDI, CDD ou stage, 5 postes, 2 types de contrat, 1 type d'emploi, 1 département ; 134 contrats Prestation ou Vacation en attente et 61 agents sans responsable, signalés. Le fichier des RH doit les combler.

## Contrôles après import

- nombre d'agents actifs, créés, désactivés ; égal au fichier ;
- chaque agent actif a un poste, un département, un responsable (sauf direction), une date d'entrée, un contrat en cours (sauf Prestation / Vacation en attente), un dossier JED ;
- aucun contrat vide restant, sauf pour les agents Prestation / Vacation en attente (leur contrat vide reste en cours, signalé « conservé ») ; aucun contrat à salaire non nul (tant que la paie n'est pas reprise) ;
- droits à congé cohérents avec les nouvelles dates et types d'emploi ;
- alertes de contrats : comptées et transmises aux RH ;
- second essai à blanc du même fichier : aucun changement.

## Réponses du chef de projet (1er janvier 2027)

1. **Case vide qui efface** : oui (principe 3, validé avec la procédure).
2. **Contrat de Horilla absent du fichier** : signalé, pas supprimé.
3. **Congés** : oui, l'import recalcule les droits à congé des agents dont le type d'emploi, le genre ou la date d'entrée change : il retire les droits qui ne s'appliquent plus (seulement si l'agent n'a aucune demande sur ce type) et attribue les nouveaux.
4. **Identifiant de connexion et Microsoft 365** : en attente. D'ici là, l'identifiant (aujourd'hui le courriel, pour les 184 agents) ne change pas à l'import ; un courriel modifié met à jour la fiche et le compte, et il est signalé sans bloquer.
5. **Agents désactivés** : leur compte de connexion est désactivé aussi.
6. **Âge minimum à l'entrée** : en attente ; 14 ans d'ici là, contrôlé à la date d'entrée.

Après la relecture (1er janvier 2027) :

7. **Contrat en cours de Horilla absent du fichier** : bloqué, avec un message clair (Horilla interdit deux contrats en cours). Précise la réponse 2, qui vaut pour les contrats échus ou en brouillon.
8. **Justificatifs** : une date vide veut dire « non reçus ».
9. **Désactivations** : les comptes administrateurs sont protégés ; au-delà de 10, le nombre exact est exigé (`--desactivations`).
10. **Contrat qui commence dans le futur** : enregistré en brouillon, le contrat en cours reste actif. Le brouillon se passe en cours à l'écran, ou au prochain import une fois son début arrivé.

## Limites connues

- Le matricule tient compte des majuscules : « jed-001 » et « JED-001 » sont deux agents (question ouverte).
- Deux agents du fichier qui échangent leur courriel ou leur N° IPRES : refusé par l'unicité en base ; passer par un import intermédiaire.
- La relecture après écriture vérifie les champs clés (identité, poste, date d'entrée, responsable, N° IPRES, dates de début des contrats), pas chaque champ.
- Le veuvage n'existe que dans le dossier JED : la fiche Horilla garde la situation du fichier.
- L'essai à blanc tient des verrous pendant sa durée : le lancer sur la base en service hors des heures d'usage, ou sur la base de répétition.
