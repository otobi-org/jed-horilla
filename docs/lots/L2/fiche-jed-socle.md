# Fiche — module `jed_socle` : informations sénégalaises du dossier (lot L2)

Fiche rédigée le 31 décembre 2026, à relire par le chef de projet, puis par le responsable RH et le comptable pour les règles qui les concernent.

## Objet

Ajouter au dossier de chaque agent les informations propres au Sénégal dont la paie (lots L4 à L6) et les déclarations (L7) auront besoin, et calculer ses parts fiscales et ses parts TRIMF. Aucun calcul de paie n'en fait partie.

Exigences couvertes : DP-02, DP-03, DP-04, DP-05, et DP-10 pour ce que le module ajoute. Le cahier des charges rattache aussi PA-10 (tables datées) à `jed_socle` : la fiche ne crée que les tables dont le dossier a besoin (barème des parts, limites des CDD) ; les tables de cotisations et d'impôt restent au lot L4.

Sources :

- cahier des charges du projet, lignes DP-02 à DP-05 et tableau des modules ;
- document « Phase 1 : socle et dossier du personnel », fiche du lot L2 : règle des parts, cas de test, rôles ;
- cahier de paie : données du salarié, populations, limites du CDD, parts fiscales, parts TRIMF, contrôles de cohérence.

## Ce que Horilla a déjà, et qu'on ne refait pas

Matricule (« Badge ID »), identité, date de naissance, adresse, statut matrimonial (célibataire, marié, divorcé), nombre d'enfants, banque, poste, responsable, type d'emploi (Permanent, Vacataire, Stagiaire, Prestataire, Volontaire), date d'entrée, contrat avec dates de début et de fin et préavis, journal des modifications.

## Ce que le module ajoute

| Réf. | Information | Détail |
| --- | --- | --- |
| DP-02 | Identifiants | Type et numéro de pièce d'identité ; numéro IPRES ; numéro CSS. Un même numéro IPRES ou CSS ne peut pas appartenir à deux agents. |
| DP-03 | Situation familiale | Situation (célibataire, marié, divorcé, veuf) ; conjoint sans revenu ; enfants à charge ; résident ou non ; justificatifs reçus et date. Parts fiscales et parts TRIMF calculées, jamais saisies. |
| DP-04 | Contrat | Type de contrat (CDI, CDD, journalier, saisonnier, stage, prestation) ; fin de la période d'essai ; renouvellement et contrat précédent ; date de dépôt à l'inspection du travail. Alertes avant l'échéance d'un CDD et la fin d'une période d'essai, et quand un CDD dépasse les limites. |
| DP-05 | Classification | Convention applicable, catégorie, échelon. Le statut cadre découle de la catégorie. |
| DP-10 | Historique | Toute modification de ces informations laisse une ligne datée, consultable depuis la fiche de l'agent. |

Toutes les listes (types de pièce, conventions, catégories, échelons, types de contrat) et tous les nombres (barème des parts, limites des CDD, délais d'alerte) sont des tables modifiables depuis l'interface, datées quand la valeur peut changer avec la loi.

## Règle des parts

Règle du cahier de paie, reprise dans le document de phase 1. **Elle reste à confirmer par le comptable avant la recette** (décision 9 de la phase 1).

| Situation | Parts fiscales |
| --- | --- |
| Célibataire, divorcé ou veuf sans enfant à charge | 1 |
| Marié, ou veuf avec enfant à charge | 1,5 |
| Conjoint sans revenu | + 0,5 |
| Par enfant à charge | + 0,5 |
| Maximum | 5 |

Un non-résident compte pour une part. Les parts TRIMF valent 2 si l'agent est marié et que son conjoint n'a pas de revenu, 1 dans tous les autres cas ; les enfants ne comptent pas.

## Cas de test

Agents fictifs. Les résultats découlent de la règle ci-dessus.

| Cas | Situation | Parts fiscales | Parts TRIMF |
| --- | --- | --- | --- |
| 1 | Célibataire sans enfant | 1 | 1 |
| 2 | Marié, conjoint salarié, 2 enfants | 2,5 | 1 |
| 3 | Marié, conjoint sans revenu, 3 enfants | 3,5 | 2 |
| 4 | Marié, conjoint sans revenu, 8 enfants | 5 (plafond) | 2 |
| 5 | Veuf, 1 enfant à charge | 2 | 1 |
| 6 | Divorcé, 2 enfants à charge | 2 | 1 |
| 7 | Non-résident, marié, 2 enfants | 1 | 1 |
| 8 | Veuf sans enfant à charge | 1 | 1 |
| 9 | Célibataire, conjoint « sans revenu » coché par erreur | 1, et anomalie signalée | 1 |

Les cas 8 et 9 sont ajoutés par cette fiche. Le cas 6 applique la lecture littérale du tableau (1 part plus 0,5 par enfant) : c'est à faire confirmer.

Autres contrôles :

1. Un CDD dont l'échéance tombe dans le délai d'alerte (30 jours proposés) apparaît dans les alertes ; à 31 jours, il n'y apparaît pas.
2. Une période d'essai qui se termine dans le délai d'alerte apparaît dans les alertes.
3. Un CDD de plus de 2 ans, un deuxième renouvellement ou un cumul de plus de 4 ans de CDD chez JED est signalé.
4. Un numéro IPRES ou CSS déjà porté par un autre agent est refusé.
5. Un échelon qui n'appartient pas à la catégorie choisie est refusé.
6. Un changement de catégorie laisse une ligne datée dans l'historique.
7. Des parts au-dessus de 1 sans justificatif reçu sont signalées (contrôle du cahier de paie).
8. Une modification du barème avec une nouvelle date d'effet ne change pas les parts calculées pour une date antérieure.

## Hors de la fiche

- Affectation aux projets et aux bailleurs (DP-06) : lot L8, module `jed_analytique` (décision du chef de projet, 31 décembre 2026).
- Droits par rôle (TR-04) : tâche suivante du lot L2, avec sa propre fiche. Les champs de `jed_socle` sont créés réservés aux RH ; ce que voient l'agent et son responsable sur les écrans existants de Horilla sera traité dans cette tâche.
- Salaires, rubriques, salaire minimum catégoriel, calcul de l'impôt et de la TRIMF : lots L4 et L5.
- Import des colonnes déjà prévues dans le classeur de complétude (IPRES, CSS, pièce, catégorie, échelon, cadre) : il s'ajoute à `jed_reprise` une fois le module en place.

## Questions à trancher

| N° | Question | Qui |
| --- | --- | --- |
| 1 | La règle des parts et les neuf cas sont-ils justes, en particulier les cas 6 et 8 ? | Comptable |
| 2 | Qu'est-ce qu'un « enfant à charge » (âge limite, études, enfants recueillis) ? En attendant, les RH saisissent le nombre et l'outil ne le calcule pas. | Comptable et RH |
| 3 | Quelle convention s'applique (CCNI de 2019 ou convention de branche) ? Liste des catégories et échelons en vigueur, et lesquelles sont cadres. | RH et comptable |
| 4 | Liste des types de contrat. Les limites du CDD (2 ans par contrat, 4 ans cumulés, un renouvellement) sont-elles confirmées sur le texte du Journal officiel ? Délai d'alerte : 30 jours ? | RH |
| 5 | Qui reçoit les alertes de contrat, et sous quelle forme (notification dans Horilla, page de suivi, courriel) ? | RH |
| 6 | DP-06 (affectations) : **tranché le 31 décembre 2026, lot L8.** | Chef de projet |
| 7 | Veuvage : **tranché le 31 décembre 2026** : la situation de `jed_socle` fait foi pour les parts, et le statut matrimonial de Horilla garde sa dernière valeur. | Chef de projet |
| 8 | Faut-il un « matricule du registre » distinct du matricule Horilla, ou les deux sont-ils toujours identiques ? | RH |
| 9 | Faut-il garder la nationalité, et la date d'expiration de la pièce (pour une alerte) ? Ni l'une ni l'autre ne sont demandées par les cahiers. | RH |
| 10 | Quels contrats précédents comptent comme renouvellement d'un CDD (un stage, un contrat avec interruption, un CDD d'un autre poste) ? Aujourd'hui, tout contrat précédent compte. | RH |
| 11 | Délai d'alerte avant la fin d'une période d'essai. | RH |
| 12 | Comment compter les 4 ans cumulés de CDD quand les contrats ne se suivent pas (en mois, en jours, interruptions) ? | RH ou juriste |
| 13 | Peut-on ajouter une ligne de barème ou de limites datée avant une ligne déjà confirmée (ce qui change des calculs passés), ou faut-il l'interdire ? | Chef de projet |

Les questions 1 à 4 bloquent la recette, pas le développement : les tables sont livrées vides ou avec les valeurs du cahier marquées « à confirmer », et la réponse ne demande que leur mise à jour.

## Critère d'acceptation

- Les neuf cas de parts et les huit contrôles passent en test automatique.
- Sur l'environnement de test, les RH saisissent les informations de cinq agents fictifs et retrouvent l'historique de leurs modifications.
- Au jalon du lot L2 : les parts de vingt dossiers tirés au hasard sont justes, vérifiées par le comptable.
