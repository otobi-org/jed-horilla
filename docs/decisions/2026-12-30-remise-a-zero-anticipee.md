# Remise à zéro anticipée d'un solde : refusée pour les types de JED

30 décembre 2026. Lot L3. Décision du chef de projet du 30 décembre 2026, avant le démarrage des congés au 1er janvier 2027, sur le point bloquant de la relecture de la mise à jour vers Horilla 2.5.0.

## Le défaut

Horilla 2.5.0 ajoute à l'approbation d'un congé un bouton « Reset Now & Approve ». Il apparaît quand le solde ne couvre pas la demande mais qu'une remise à zéro la couvrirait, pour qui a le droit de modifier les soldes (`leave.change_availableleave` : administrateurs, groupe « Leave Manager »). Il verse tout de suite le crédit de la période (`reset_balance_now`, `leave/methods.py`), puis recalcule la date du prochain crédit à partir du jour même (`set_reset_date`, `leave/models.py`).

- Congé annuel, crédit en fin de mois : le 10 mars, le bouton verse le crédit de mars ; la date du prochain crédit reste le 31 mars ; le 31 mars, la tâche planifiée verse mars une seconde fois. L'agent reçoit 2 jours de trop.
- Permission familiale, remise annuelle au 1er janvier : le bouton reverse les 15 jours de l'année en cours de route.

Constaté par la relecture (lecture du code) et vérifié dans le code par Claude Code le 30 décembre 2026. Le bouton n'existait pas en 2.4.0.

## Ce qui est fait

`jed_conges/correctif_coeur.py` remplace, au démarrage, deux fonctions du cœur, sans modifier un fichier du cœur :

1. `leave.forecast.reset_now_covers` répond « non » pour un type qui a une règle JED (`RegleTypeConge`). Horilla n'affiche alors pas le bouton et refuse la remise si la requête est envoyée quand même.
2. `leave.views._reset_to_approve` ne remet rien à zéro pour un type de JED (second rempart).

Les types sans règle JED gardent le comportement de Horilla. Au 30 décembre 2026, le seul type de la base en service sans règle JED (« Compensatory Leave Type ») n'a pas de remise à zéro : le bouton ne s'y affiche pas.

Tests : `jed_conges/tests/test_remise_anticipee.py`.

## Ce qui change pour les RH

Une demande que le solde ne couvre pas s'affiche avec l'alerte « No Available Leave », sans bouton de remise : elle reste en attente. Les RH la traitent comme avant : refus, ou correction du solde par l'écran des soldes, qui laisse une trace.

## Ce qui reste

- Signaler le défaut au projet Horilla, avec les deux autres.
- Montée de version de Horilla : si le cœur renomme `reset_now_covers` ou `_reset_to_approve`, l'application ne démarre pas (erreur au chargement de `jed_conges`). Retirer ou adapter le correctif à ce moment-là.
- La prise en compte des crédits à venir à la validation d'un congé (nouvelle en 2.5.0) n'est pas touchée : règle D3 à confirmer par les RH (journal du lot L3, 30 décembre 2026).
