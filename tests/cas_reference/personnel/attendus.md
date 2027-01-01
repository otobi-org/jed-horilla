# Cas de référence : import complet du personnel

Agents **fictifs** (scénarios S1, S3, S7, S12, S13, S14 et S16 de `docs/lots/L2/scenarios-parcours-agent.md`). Aucune valeur ne vient d'un agent réel. Résultats attendus rédigés avant le code (règle 3).

## Dates

Les dates s'écrivent par rapport au jour du test : `J-540` = 540 jours avant aujourd'hui, `J+184` = 184 jours après. L'outil de test les convertit avant de construire le classeur, pour que les cas ne se périment pas. Une date absolue (`1975-04-12`) reste telle quelle.

## Référentiels du test

- Départements et postes : Direction (Directrice, Assistante de direction) ; Programmes (Chargé de programme, Animateur).
- Types d'emploi : Permanent, Vacataire, Stagiaire.
- Types de contrat : ceux de `data/parametres/socle-types-contrat.csv`. Types de pièce : CNI, PASSEPORT.
- Convention fictive CF : catégorie C1 (non cadre, échelons 1 et 2), catégorie C5 (cadre).

## État de Horilla avant l'import

| Matricule | Avant l'import |
| --- | --- |
| T-S12 | Agent actif : Programmes / Animateur, rôle « Animation » (rattaché au poste Animateur), Permanent ; un contrat vide créé par Horilla (salaire 0, sans fin, sans complément) |
| T-S13 | Agent actif, Vacataire, sans contrat ; aucun droit à congé |
| T-S14 | Agent actif (November), Permanent, un vrai contrat CDI avec son complément `jed_socle` ; absent du fichier |

T-S01, T-S03 et T-S07 n'existent pas encore.

## Résultats attendus après l'import

| Matricule | Fiche et situation professionnelle | Dossier JED | Contrats | Compte |
| --- | --- | --- | --- | --- |
| T-S01 | créée ; Direction / Directrice ; sans responsable ; entrée J-3650 | créé ; IPRES « IP-S01 » ; catégorie C5 ; situation marié ; enfants à charge **non importés** (0) | 1 contrat CDI actif, début J-3650, sans fin, essai J-3560, déposé J-3640, salaire 0 | créé, identifiant = courriel |
| T-S03 | créée ; responsable T-S01 ; entrée J-540 | créé ; C1 / échelon 2 | 2 contrats CDD : le premier échu (J-540 → J-181), le second actif (J-180 → J+184), qui a le premier pour contrat précédent : rang de renouvellement 1 | créé |
| T-S07 | créée ; Vacataire | créé ; nationalité seulement | **aucun contrat** : ligne « Vacation » comptée en attente de décision RH | créé |
| T-S12 | **réécrite** : Direction / Assistante de direction ; responsable T-S01 ; rôle « Animation » retiré (autre poste) ; situation divorcée | créé ; type de pièce PASSEPORT | le contrat vide est **réutilisé** : CDI actif, début J-800 ; toujours un seul contrat | inchangé |
| T-S13 | **réécrite** : Permanent | créé ; IPRES ; conjoint sans revenu oui ; enfants à charge non importés | 1 CDI actif, début J-400 | inchangé |
| T-S14 | **désactivée** | inchangé | contrat conservé (rien n'est supprimé) | **désactivé** |

Rapport de l'import : 5 lignes « Agents », 3 créés, 2 réécrits, 1 désactivé ; 5 contrats écrits (dont 1 contrat vide réutilisé), 1 ligne en attente de décision (Vacation) ; aucune anomalie bloquante. Le rapport ne contient ni nom, ni courriel, ni numéro, ni date.

Congés (recalcul après import) : T-S13 reçoit les droits des permanents (il n'en avait pas) ; T-S07 (Vacataire) n'en reçoit pas si « Vacataire » n'est pas dans les types d'emploi ayants droit du test.

## Second import du même fichier

Aucun changement : tout est « inchangé », aucun contrat ni dossier créé, aucun droit à congé ajouté ou retiré.

## S16 : fichier fautif

Le même classeur, modifié par le test : T-S03 en double dans « Agents », date de naissance illisible pour T-S01, responsable inconnu pour T-S12, second CDD de T-S03 sans fin. Attendu : **rien n'est écrit**, une anomalie bloquante par défaut, citée par matricule (ou numéro de ligne) et nom de champ, sans la valeur fautive.
