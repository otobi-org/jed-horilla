# Refus d'un congé par l'API : correctif du cœur à l'exécution

4 décembre 2026. Lot L3. Demandé par le chef de projet le 4 décembre 2026 : l'API de Horilla est utilisée à JED.

## Le défaut

Dans Horilla 2.4.0, `LeaveRequestRejectAPIView.put` (`horilla_api/api_views/leave/views.py`) recrédite les jours d'un congé refusé sur le solde de l'agent qui refuse, pas sur celui du demandeur. Si celui qui refuse n'a pas ce type de congé, l'API répond par une erreur et le congé n'est pas refusé. Constaté par la relecture du lot L3 et par deux tests. Le refus par l'écran n'a pas ce défaut.

## Ce qui est fait

`jed_conges/correctif_coeur.py` remplace, au démarrage, la méthode `leave_calculation` de cette vue : le solde recrédité est celui du demandeur. Aucun fichier du cœur n'est modifié. Tests : `test_un_refus_par_l_api_recredite_le_demandeur_pas_celui_qui_refuse`, `test_un_refus_par_l_api_passe_quand_celui_qui_refuse_n_a_pas_ce_type`.

## Défaut voisin traité dans la même tâche

L'approbation en lot de l'API (`PUT /api/leave/request-bulk-action/`) acceptait un congé approuvé dont l'annulation était demandée : elle le remettait à « approuvé » et débitait le solde une seconde fois (constaté par la relecture : 6 jours débités pour 3). Pour un type paramétré par JED, `jed_conges` le refuse maintenant, comme Horilla le fait déjà sur ses autres chemins (`jed_conges/circuit.py`, `jed_conges/middleware.py` ; test `test_le_lot_de_l_api_ne_redebite_pas_un_conge_dont_l_annulation_est_demandee`).

## Ce qui reste

- Signaler ces défauts au projet Horilla (dépôt amont), avec celui de l'ordre des niveaux.
- L'approbation en lot de l'API ne regarde pas les niveaux de validation et écarte le statut « reject » au lieu de « rejected ». Pour un type paramétré par JED, `jed_conges` refuse une approbation sans tous les niveaux, ou sur une annulation en attente. Pour un type créé hors paramétrage, ces défauts restent entiers.
- Si le demandeur n'a plus de solde pour ce type de congé, le refus par l'API échoue encore sur une erreur, et la demande reste inchangée.
- Le refus par l'API ne marque pas le niveau comme « refusé », n'écrit pas de commentaire et n'envoie pas de courriel, contrairement au refus par l'écran.
- Montée de version de Horilla : si le cœur renomme `leave_calculation`, l'application ne démarre pas (erreur au chargement de `jed_conges`). Retirer ou adapter le correctif à ce moment-là.
- Le correctif n'agit qu'après fusion et redémarrage des services. Au 4 décembre 2026, aucun type de congé n'est attribué à un agent dans la base en service (essai à blanc de `jed_conges_attribution` : 0 attribution en place) : aucune demande ne peut exister, donc aucun solde n'a pu être faussé.
