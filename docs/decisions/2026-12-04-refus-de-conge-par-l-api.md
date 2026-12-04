# Refus d'un congé par l'API : correctif du cœur à l'exécution

4 décembre 2026. Lot L3. Demandé par le chef de projet le 4 décembre 2026 : l'API de Horilla est utilisée à JED.

## Le défaut

Dans Horilla 2.4.0, `LeaveRequestRejectAPIView.put` (`horilla_api/api_views/leave/views.py`) recrédite les jours d'un congé refusé sur le solde de l'agent qui refuse, pas sur celui du demandeur. Si celui qui refuse n'a pas ce type de congé, l'API répond par une erreur et le congé n'est pas refusé. Constaté par la relecture du lot L3 et par deux tests. Le refus par l'écran n'a pas ce défaut.

## Ce qui est fait

`jed_conges/correctif_coeur.py` remplace, au démarrage, la méthode `leave_calculation` de cette vue : le solde recrédité est celui du demandeur. Aucun fichier du cœur n'est modifié. Tests : `test_un_refus_par_l_api_recredite_le_demandeur_pas_celui_qui_refuse`, `test_un_refus_par_l_api_passe_quand_celui_qui_refuse_n_a_pas_ce_type`.

## Ce qui reste

- Signaler le défaut au projet Horilla (dépôt amont), avec celui de l'ordre des niveaux.
- L'approbation en lot de l'API ne regarde pas les niveaux de validation et écarte le statut « reject » au lieu de « rejected ». `jed_conges` refuse ce qu'elle approuverait à tort pour un type paramétré par JED ; le défaut reste entier pour un type créé hors paramétrage.
- Aucun solde n'a été faussé à JED : aucune demande de congé n'existait avant ce correctif.
