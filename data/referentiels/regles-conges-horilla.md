# Règles de congés de JED pour Horilla

3 décembre 2026. Démarrage des compteurs au 1er janvier 2027 (décision du 9 décembre 2026). Projet à valider par le responsable des ressources humaines et le Directeur exécutif, puis à transmettre à l'équipe de développement (lot L3, exigences CD-01 à CD-04). Ce document ne contient aucune donnée personnelle.

## 0. Sources

| Source | Ce qu'on en tire |
| --- | --- |
| Code du travail du Sénégal | Congé payé (art. L.148 à L.155), maternité et allaitement (L.143, L.144), suspensions du contrat (L.70) |
| Convention collective nationale interprofessionnelle, décembre 2019 (CCNI) | Permissions pour événements familiaux (art. 27), absences syndicales (art. 28), droit et durée du congé (art. 69 et 70), organisation du congé (art. 71), maladie (art. 86 et 87), veuvage (art. 90) |
| Procédure Gestion des congés de JED | Demande, planning prévisionnel, validation par le Directeur exécutif |
| Formulaire de demande de congé ou d'absence de JED | Types de demande et circuit de validation |
| Procédure Gestion des absences de JED | Absences et justificatifs |
| Fichier « Prévision de congé » 2026 | Planning en cours et soldes à reprendre |
| Jours fériés 2026 à 2028 (document du 3 décembre) | Jours exclus du décompte |

Ce qui ne vient d'aucune source est marqué **[Proposition à valider]**.

## 1. Décisions à prendre avant le paramétrage

| N° | Question | Recommandation |
| --- | --- | --- |
| D1 | Compter les congés en jours **ouvrables** (lundi à samedi), comme le Code du travail et la CCNI, ou en jours **ouvrés** (lundi à vendredi) ? | Jours ouvrables, comme la loi : 2 jours par mois, soit 24 jours par an. Un samedi compris dans un congé est décompté, pas le dimanche. Si JED choisit les jours ouvrés, le droit passe à 20 jours par an (2 × 5/6 par mois), pour ne pas donner plus que la loi ni moins |
| D2 | Les vacataires ont-ils droit aux congés dans Horilla ? | Seulement ceux qui ont un contrat de travail (CDD). Les prestataires et formateurs payés à la vacation n'ont pas de congé payé ; les journaliers reçoivent une indemnité de 1/12 dans la paie (art. L.151 et L.153) |
| D3 | Peut-on prendre un congé avant 12 mois de service ? | La loi ouvre le droit après 12 mois (L.150), mais le congé obligatoire de 6 jours se prend chaque année. **[Proposition]** Autoriser la prise par anticipation des jours déjà acquis, avec l'accord du N+1 |
| D4 | Délai de demande | La procédure de JED demande 6 mois d'avance, ce qui est rarement appliqué. **[Proposition]** Garder le planning annuel (voir section 6) et demander au moins 15 jours d'avance pour un congé annuel, délai que la CCNI impose à l'employeur pour prévenir le salarié |
| D5 | Circuit de validation | Le formulaire de JED prévoit trois niveaux : N+1, visa du responsable administratif et financier, visa du Directeur exécutif. **[Proposition]** N+1 puis RH pour tous ; Directeur exécutif en plus pour un congé de plus de 10 jours ouvrables, pour un congé sans solde, et pour les agents qui lui sont directement rattachés |
| D6 | Majoration pour les mères : Code du travail (1 jour par enfant de moins de 14 ans) ou CCNI (2 jours par enfant à charge, voir section 4) ? | Appliquer la règle de la CCNI, plus favorable, qui s'impose à JED. Faire confirmer qu'on ne cumule pas les deux |
| D7 | Délai pour justifier une maladie : 48 heures (procédure de JED), 72 heures (formulaire d'absence) ou 6 jours pour prévenir et une semaine pour le certificat (CCNI, art. 86) ? | Un seul délai, aligné sur la CCNI, qui s'impose à JED : prévenir JED dès que possible et au plus tard dans les 6 jours, certificat médical dans la semaine qui suit la maladie. **[Proposition]** Encourager à prévenir le jour même, sans en faire une condition de sanction. Mettre à jour la procédure des absences en conséquence |

## 2. Paramètres généraux dans Horilla

| Paramètre | Valeur |
| --- | --- |
| Jours de repos hebdomadaire (« company leaves ») | Selon D1 : le dimanche seul si les congés se comptent en jours ouvrables ; samedi et dimanche si en jours ouvrés. Claude Code vérifie que ce réglage n'affecte que le décompte des congés et pas la présence |
| Jours fériés | Ceux du document « Jours fériés 2026 à 2028 », exclus du décompte |
| Début de l'année de congé | 1er janvier **[Proposition]** ; le droit se calcule mois par mois depuis la date d'entrée |
| Unité | Jour, avec demi-journée autorisée **[Proposition]** |
| Monétisation | Désactivée : un congé ne peut pas être payé à la place d'être pris, sauf à la fin du contrat (L.151), par le solde de tout compte en paie |

## 3. Types de congé à créer

Les noms des champs sont ceux de l'écran « Types de congé » d'Horilla 2.4 ; Claude Code les vérifie dans `leave/models.py`.

| Type | Payé | Droit | Remise à zéro et report | Justificatif | Validation | Hors jours fériés et repos |
| --- | --- | --- | --- | --- | --- | --- |
| Congé annuel | Oui | 2 jours ouvrables par mois de service effectif, plus majorations (section 4) | Acquisition mensuelle ; report autorisé, plafonné aux droits de 3 ans | Non | Oui (D5) | Oui |
| Reliquat antérieur à 2027 | Oui | Jours acquis et non pris au 31 décembre 2026, saisis par les RH (section 8) | Ni acquisition ni remise à zéro ; consommé avant le congé annuel | Non | Comme le congé annuel | Oui |
| Permission pour événement familial | Oui | Selon l'événement (section 4), 15 jours par an au plus, après 6 mois d'ancienneté | Remise à zéro le 1er janvier, sans report | Oui, sous 10 jours | Oui, autorisation écrite préalable sauf force majeure | Oui |
| Congé de maternité | Oui (indemnisé par la sécurité sociale, voir paie) | 14 semaines consécutives, dont 8 après l'accouchement ; plus 3 semaines en cas de maladie liée à la grossesse | Par événement | Oui (certificat médical) | RH | Non : semaines consécutives, dimanches et fériés compris |
| Absence pour maladie | Oui, selon l'ancienneté (CCNI, art. 87 : traité en paie) | Sans solde fixé ; suspension du contrat jusqu'à 6 mois (8 ou 10 mois selon l'ancienneté pour un traitement de longue durée) | Sans objet | Oui, certificat médical (D7) | N+1 informé, RH | Non : jours calendaires du certificat |
| Accident du travail ou maladie professionnelle | Oui (complément employeur, CCNI art. 88 : traité en paie) | Jusqu'à consolidation ou guérison | Sans objet | Oui | RH | Non |
| Absence syndicale | Oui | Sur convocation écrite, présentée 3 jours avant | Sans objet | Oui (convocation) | N+1, RH | Oui |
| Absence courte autorisée non rémunérée | Non | Selon accord | Sans objet | Selon le motif | N+1, RH | Oui |
| Congé sans solde | Non | Selon accord ; stage ou congrès syndical jusqu'à 15 jours par an, non déduits du congé payé (L.149) | Sans objet | Oui | N+1, RH, Directeur exécutif | Oui |
| Congé de veuvage | Non (suspension du contrat) | Jusqu'à 6 mois, à la demande du salarié (CCNI, art. 90) | Par événement | Oui | RH, Directeur exécutif | Non |
| Récupération | Oui | Heures supplémentaires compensées heure pour heure (CCNI, art. 26) | Sans objet | Non | N+1 | Oui |

Le repos pour allaitement (une heure par jour pendant 15 mois après la naissance, L.144) n'est pas un congé : il se gère dans les horaires.

## 4. Règles détaillées

### Congé annuel

- **Acquisition** : 2 jours ouvrables par mois de service effectif (L.148 ; CCNI, art. 70), soit 24 jours par an.
- **Périodes comptées comme travail effectif** pour l'acquisition (CCNI, art. 69) : maladie dans les limites de l'article 86, accident du travail ou maladie professionnelle, congé de maternité, grève régulière, absence autorisée, services temporaires hors du Sénégal, formation syndicale autorisée, entre autres.
- **Permissions et absences non déduites** du congé (CCNI, art. 70) : les permissions pour événements familiaux, dans la limite de 15 jours par an ; certaines absences sans solde (stage, congrès syndical) dans la limite de 15 jours par an.
- **Majoration pour ancienneté** (CCNI, art. 70) : + 1 jour ouvrable après 10 ans de service dans l'entreprise, + 2 après 15 ans, + 3 après 20 ans, + 7 après 25 ans.
- **Majoration pour les mères** (CCNI, art. 70), si elles ont accompli la période de référence de 12 mois : 2 jours par enfant à charge si elles ont moins de 21 ans ; 2 jours par enfant mineur à charge à partir du 4e enfant si elles ont 21 ans ou plus. Voir D6.
- **Droit de jouissance** : après 12 mois de service effectif (L.150). Voir D3.
- **Report** : possible d'un commun accord, sans que la période de service dépasse 3 ans, et à condition de prendre au moins 6 jours ouvrables chaque année (L.150).
- **Date de départ** : fixée d'accord parties ; une fois fixée, elle ne peut être avancée ou retardée de plus de 3 mois sans l'accord de l'Inspecteur du travail ; le salarié est prévenu au moins 15 jours à l'avance (CCNI, art. 71).
- **Rappel pendant le congé** : seulement pour des raisons sérieuses ; les jours perdus sont rendus au plus tard au congé suivant (CCNI, art. 71).
- **Fin de contrat** : les jours acquis et non pris sont payés par une indemnité compensatrice (L.151 ; CCNI, art. 73).

### Permissions pour événements familiaux (CCNI, art. 27)

Accordées au salarié ayant au moins 6 mois d'ancienneté, payées, non déduites du congé annuel, dans la limite de 15 jours par an :

| Événement | Jours |
| --- | --- |
| Mariage du salarié | 3 |
| Mariage d'un enfant, d'un frère ou d'une sœur | 1 |
| Décès du conjoint ou d'un descendant en ligne directe | 4 |
| Décès d'un ascendant en ligne directe, d'un frère ou d'une sœur | 2 |
| Décès d'un beau-père ou d'une belle-mère | 2 |
| Naissance d'un enfant | 1 |
| Baptême d'un enfant | 1 |
| Première communion | 1 |
| Hospitalisation du conjoint ou d'un enfant | 2 |

- Autorisation écrite préalable, sauf force majeure ; dans ce cas, prévenir dès la reprise.
- Justificatif (pièce d'état civil ou attestation) au plus tard 10 jours après l'événement.
- Ces permissions n'interrompent pas un congé en cours et ne se reportent pas, sauf accord.
- Si l'événement a lieu loin du lieu de travail, le délai peut être prolongé d'accord parties, sans rémunération.

Dans Horilla : soit un seul type « Permission pour événement familial » avec le motif choisi dans la demande, soit un type par événement. **[Proposition]** Un seul type, plafonné à 15 jours par an, avec la liste des motifs ; les RH contrôlent le nombre de jours par motif.

Un événement grave et fortuit touchant le foyer (incendie, déménagement involontaire, accident ou maladie grave d'un proche vivant avec le salarié) justifie aussi une absence de courte durée, à signaler dans les 4 jours ; elle suspend le contrat sans le rompre (CCNI, art. 27).

### Maladie (CCNI, art. 86 et 87)

- Le salarié prévient JED et fournit un certificat médical (délais : D7). JED peut demander une contre-visite.
- Le contrat est suspendu, pas rompu, pendant 6 mois ; 8 mois pour un traitement de longue durée de 7 à 15 ans d'ancienneté, 10 mois au-delà.
- Indemnisation par l'employeur, par année civile :

| Ancienneté | Plein salaire | Demi-salaire |
| --- | --- | --- |
| Moins d'un an | 1 mois | 3 mois |
| De 1 à 5 ans | 1 mois | 4 mois |
| Plus de 5 ans | 2 mois | 5 mois |

Horilla enregistre les jours d'absence ; le calcul de l'indemnité relève de la paie (phase 3).

## 5. Circuit de validation

Selon la décision D5. Dans Horilla : approbation à plusieurs niveaux, déclenchée par type de congé et par nombre de jours.

| Demande | Niveau 1 | Niveau 2 | Niveau 3 |
| --- | --- | --- | --- |
| Congé annuel jusqu'à 10 jours | Responsable hiérarchique | RH | — |
| Congé annuel de plus de 10 jours | Responsable hiérarchique | RH | Directeur exécutif |
| Permission pour événement familial | Responsable hiérarchique | RH | — |
| Maladie, maternité, accident du travail | RH (enregistrement sur justificatif) | — | — |
| Congé sans solde, veuvage | Responsable hiérarchique | RH | Directeur exécutif |
| Demande d'un agent rattaché au Directeur exécutif | Directeur exécutif | RH | — |

Le formulaire actuel de JED fait viser le responsable administratif et financier ; dans Horilla, ce visa est remplacé par celui des RH, sauf décision contraire.

Pour les 60 agents encore sans responsable dans Horilla (reprise du personnel), les demandes iraient directement aux RH tant que leur responsable n'est pas désigné.

## 6. Planning annuel des congés

D'après la procédure de JED et la CCNI (art. 71) :

1. Chaque agent propose ses dates de congé pour l'année. **[Proposition]** Avant le 30 novembre de l'année précédente.
2. Les RH en accusent réception sous 3 jours et préparent le planning prévisionnel sous 20 jours.
3. Le Directeur exécutif le valide ; les RH le diffusent (affichage, courriel, intranet) en début d'année.
4. En cours d'année, chaque congé est demandé dans Horilla au moins 15 jours avant le départ (D4) et suit le circuit de la section 5.

Horilla n'a pas d'écran de planning prévisionnel distinct ; **[Proposition]** les dates prévues sont saisies comme demandes de congé à valider, et la vue calendrier des congés sert de planning.

## 7. Qui a droit à quoi

| Population | Congé annuel | Permissions familiales | Autres types |
| --- | --- | --- | --- |
| Permanents (CDI) | Oui | Oui, après 6 mois | Oui |
| Salariés en CDD, y compris vacataires sous contrat de travail | Oui | Oui, après 6 mois | Oui |
| Prestataires, formateurs à la vacation, collaborateurs radio | Non (D2) | Non | Non |
| Stagiaires | Selon la convention de stage **[à préciser]** | Non | Absence autorisée |

## 8. Démarrage au 1er janvier 2027 et reliquats antérieurs

Décision du 9 décembre 2026 : les congés démarrent dans Horilla le **1er janvier 2027**, avec un compteur à zéro pour tout le monde et les règles de ce document. Les droits acquis avant 2027 ne sont pas perdus : ils sont saisis à part.

1. **Compteur « Congé annuel »** : 0 jour au 1er janvier 2027 pour tous les agents ayant droit (section 7) ; acquisition de 2 jours ouvrables par mois à partir de janvier 2027 ; majorations pour ancienneté appliquées dès 2027 d'après la date d'entrée.
2. **Type « Reliquat antérieur à 2027 »** : payé, alimenté uniquement par les RH, agent par agent, sans acquisition automatique ni remise à zéro ; il se consomme avant le congé annuel 2027 ; plafond de report de 3 ans (L.150). Chaque saisie indique la date, l'auteur et la pièce de validation par l'agent.
3. **Établissement des reliquats** : les RH calculent pour chaque agent les jours acquis et non pris au 31 décembre 2026 (droits moins congés pris, y compris ceux de décembre 2026 suivis dans le fichier Excel actuel), les font valider par l'agent, puis les saisissent. **Échéance : 31 mars 2027.**
4. **Information du personnel** : une note annonce le démarrage au 1er janvier 2027 et précise que les jours acquis avant restent dus et seront ajoutés au compteur de reliquat.
5. **Congés du début 2027** : tant que son reliquat n'est pas saisi, un agent dispose seulement des jours acquis depuis janvier. La prise par anticipation (D3) reste possible avec l'accord du N+1, pour ne pas bloquer le premier trimestre.
6. Les agents sans date d'entrée connue (16 permanents et tous les vacataires) acquièrent leurs 2 jours par mois dès janvier 2027, mais leurs majorations pour ancienneté et leur reliquat attendent que cette date soit renseignée.
7. Le fichier « Prévision de congé » 2026 sert à vérifier les reliquats, pas à les importer tel quel.

## 9. Ce qu'Horilla ne fait pas seul (développements JED)

| Besoin | Proposition |
| --- | --- |
| Majorations pour ancienneté (10, 15, 20, 25 ans) | Tâche annuelle qui ajoute les jours selon la date d'entrée (exigence CD-02) |
| Majoration pour les mères | Tâche annuelle à partir des enfants à charge du dossier ; nécessite la date de naissance des enfants dans le dossier |
| Plafond de report à 3 ans et 6 jours obligatoires par an | Contrôle annuel avec alerte aux RH pour les agents qui n'ont pas pris 6 jours |
| Plafond de 15 jours par an pour les permissions familiales et condition de 6 mois d'ancienneté | Contrôle à la demande |
| Acquisition « par mois de service effectif » (hors absences non assimilées) | Vérifier si la remise à zéro mensuelle d'Horilla suffit ; sinon, tâche mensuelle qui crédite 2 jours |

Avant de coder, Claude Code lit le module des congés d'Horilla (`leave/`) et indique ce qui est déjà possible par paramétrage.

## 10. Cas de recette

1. Agent entré le 1er mars : 20 jours acquis au 31 décembre (10 mois × 2).
2. Congé du lundi au samedi de la même semaine, sans jour férié : 6 jours ouvrables décomptés (D1).
3. Congé couvrant un jour férié : le jour férié n'est pas décompté.
4. Agent de 16 ans d'ancienneté : 24 + 2 = 26 jours par an.
5. Mariage d'un agent de 4 mois d'ancienneté : permission refusée (moins de 6 mois).
6. Quatrième permission familiale dans l'année qui porterait le total à 16 jours : refusée ou signalée.
7. Congé de maternité : 98 jours consécutifs, dont 56 après la date d'accouchement.
8. Congé de 12 jours ouvrables : passe par le Directeur exécutif.
9. Prestataire à la vacation : aucun type de congé proposé.
10. Reliquat antérieur à 2027 saisi par les RH : consommé avant le congé annuel 2027, sans acquisition ni remise à zéro.
11. Au 1er janvier 2027, compteur « Congé annuel » à 0 ; au 31 janvier 2027, 2 jours.
