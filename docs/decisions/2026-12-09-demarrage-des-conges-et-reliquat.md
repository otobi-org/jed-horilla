# Démarrage des congés au 1er janvier 2027 et reliquat antérieur

9 décembre 2026. Lot L3. Décisions du chef de projet du 9 décembre 2026, sur la section 8 de `data/referentiels/regles-conges-horilla.md` et les cas de recette 10 et 11.

## Ce qui est décidé

1. **Crédit en fin de mois.** Le congé annuel est crédité le dernier jour du mois, après le mois de service : 0 jour au 1er janvier 2027, 2 jours au 31 janvier (cas 11). Horilla crédite par défaut en début de mois ; le jour du crédit est la colonne `acquisition` de `data/parametres/conges-types.csv`.
2. **Ordre de consommation.** Une demande de congé annuel est refusée tant qu'il reste du reliquat à poser ; l'agent pose d'abord le type « Reliquat antérieur à 2027 ». Le débit n'est pas réparti automatiquement entre les deux soldes : dans Horilla, une demande porte un seul type et débite un seul solde.
3. **Date d'entrée.** Le congé annuel est attribué à tout ayant droit, même sans date d'entrée connue ; le reliquat et les majorations pour ancienneté attendent cette date (section 8, point 6).
4. **Plafond de 3 ans du reliquat.** Contrôle annuel avec alerte aux RH, sans extinction automatique. Le plafond est celui du report du congé annuel (droits de 3 ans).
5. **Délai de demande (D4).** Il s'applique au reliquat comme au congé annuel, ainsi que le seuil du Directeur exécutif (D5).

## Ce qui n'est pas décidé

- **Vacataires.** La section 8, point 6, leur donne 2 jours par mois dès janvier 2027 ; la décision provisoire D2 les exclut. Le réglage `JED_CONGES_TYPES_EMPLOI` reste à « Permanent ».
- **Veuvage.** Note du chef de projet : RH puis Directeur exécutif ; section 5 du document, en service : responsable hiérarchique, RH, Directeur exécutif. Rien n'est changé.
- **Composition du groupe « RH »**, qui saisit les reliquats (réglage `JED_CONGES_GROUPE_RH`).
- **Lecture du plafond de 3 ans** : le contrôle compare le reliquat restant aux droits de 3 ans. Une lecture « le reliquat doit être pris avant le 31 décembre 2029 » n'est pas contrôlée.
