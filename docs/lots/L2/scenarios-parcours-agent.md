# Scénarios du parcours de l'agent (agents fictifs de référence)

Catalogue proposé le 1er janvier 2027, à valider par le chef de projet et à relire avec les RH. Chaque scénario est un agent **fictif**, qui deviendra un cas de `tests/cas_reference/` avec ses résultats attendus, rejoué à chaque modification et lors de la répétition de l'import (décision 2 de [la procédure d'import](../../procedures/import-du-personnel.md)).

Une case « à confirmer » n'est pas remplie par hypothèse : elle attend la règle de la personne citée (règle 5). Les parts fiscales renvoient aux neuf cas de la [fiche jed_socle](fiche-jed-socle.md), eux-mêmes à confirmer par le comptable. Les résultats chiffrés de la paie seront calculés avec le comptable au lot L4.

Les noms sont fictifs (Alpha, Bravo…), les matricules de la forme `T-…`, aucune valeur ne vient d'un agent réel.

## Étapes du parcours couvertes

1. **Import** : création ou réécriture de la fiche, du dossier JED, des contrats.
2. **Dossier** : parts fiscales et TRIMF, classification, pièces.
3. **Contrat** : contrat en cours, période d'essai, renouvellements, cumul, échéance.
4. **Congés** : droits attribués selon la population et la date d'entrée, crédits mensuels, reliquats.
5. **Paie** (lot L4) : bulletin du mois, cotisations, impôt, net.
6. **Sortie** : fin de contrat, désactivation.

## Scénarios

| N° | Agent fictif | Situation | Ce que le scénario vérifie | Attendus connus | À confirmer (qui) |
| --- | --- | --- | --- | --- | --- |
| S1 | Alpha, CDI, cadre | Entrée avant 2027, marié, conjoint salarié, 2 enfants à charge | Import complet ; dossier ; congés d'un permanent ; bulletin d'un cadre | Parts : cas 2 de la fiche ; droits à congé des permanents | Catégorie cadre (RH) ; bulletin (comptable) |
| S2 | Bravo, CDI, non-cadre | Célibataire, entrée en cours d'année 2027 | Droits à congé au prorata, premier crédit en fin du mois d'entrée ; permission familiale après 6 mois | Parts : cas 1 ; règles D1 à D7 des congés | Bulletin du premier mois (comptable) |
| S3 | Charlie, CDD renouvelé | Deux CDD enchaînés (une ligne par contrat), le second en cours | Chaînage des contrats, rang de renouvellement 1, cumul des CDD, alerte d'échéance | Alertes selon les limites datées (non confirmées) | Limites du CDD (RH, juriste) |
| S4 | Delta, CDD au-delà des limites | CDD dont le cumul dépasse le maximum | Alerte de cumul et de durée, sans blocage de l'import | Alerte « cumul » sur le dernier CDD | Limites du CDD (RH, juriste) |
| S5 | Echo, période d'essai | CDI avec fin d'essai dans le mois | Alerte de fin d'essai | Alerte si le délai d'alerte est fixé | Délai d'alerte d'essai (RH, question 11 de la fiche) |
| S6 | Foxtrot, stagiaire | Stage de 6 mois | Type Stage ; droits à congé d'un stagiaire ; pas de cotisations ? | Droits à congé selon la population « stagiaire » | Gratification et cotisations (comptable) |
| S7 | Golf, vacataire | Ligne « Vacation » | Ligne comptée en attente, aucun contrat repris ; agent signalé | Aucun contrat créé | Statut des vacataires (RH) |
| S8 | Hotel, prestataire | Ligne « Prestation » | Idem S7 ; pas de bulletin | Aucun contrat créé | Statut des prestataires (RH) |
| S9 | India, veuve | Veuve, 1 enfant à charge | Situation « veuf » saisie à l'écran, non écrasée par l'import | Parts : cas 5 | Cas 5 (comptable) |
| S10 | Juliett, divorcée | Divorcée, 2 enfants à charge | Parts d'un divorcé | Parts : cas 6 (lecture littérale) | Cas 6 (comptable) |
| S11 | Kilo, non-résident | Non-résident fiscal, marié, 2 enfants | Parts d'un non-résident | Parts : cas 7 | Cas 7 (comptable) |
| S12 | Lima, changement de poste | Poste et responsable modifiés par le nouveau fichier | Réécriture de la situation professionnelle ; rôle d'un autre poste retiré | Poste et responsable du fichier | — |
| S13 | Mike, changement de type d'emploi | Vacataire devenu permanent | Recalcul des droits à congé | Droits des permanents, ceux des vacataires retirés si la question 3 de la procédure est acceptée | Question 3 de la procédure (chef de projet) |
| S14 | November, absent du fichier | Agent de Horilla absent du nouveau fichier | Désactivation de l'agent et de son compte, rien de supprimé | Agent inactif, contrats conservés | Question 5 de la procédure (chef de projet) |
| S15 | Oscar, fin de contrat | CDD échu avant l'import | Contrat passé « échu » par Horilla ; signalé sans bloquer | Signalement « dernier contrat échu » | Suite à donner : sortie ou renouvellement (RH) |
| S16 | Papa, fichier fautif | Matricule en double, date illisible, responsable inconnu, CDD sans fin | Tout ou rien : l'import entier est refusé, rapport sans valeur | Aucune écriture ; une anomalie par défaut | — |

## Ce qui reste à écrire pour chaque scénario

- la ligne fictive des trois feuilles du classeur (Agents, Dossier JED, Contrats) ;
- les résultats attendus après import, après attribution des congés, puis, au lot L4, le bulletin du mois chiffré avec le comptable ;
- le test qui rejoue le scénario.

Je les écris dès que la procédure d'import est validée, en commençant par S1, S3, S7, S12, S14 et S16, qui couvrent l'import lui-même.
