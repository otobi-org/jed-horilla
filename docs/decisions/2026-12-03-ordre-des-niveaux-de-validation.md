# Ordre des niveaux de validation d'un congé : correctif du cœur à l'exécution

3 décembre 2026. Lot L3. **Approuvé par le chef de projet le 3 décembre 2026** (CLAUDE.md, règles 1 et 6).

## Le défaut

Dans Horilla 2.4.0, `LeaveRequest.multiple_approvals()` (`leave/models.py`) lit les niveaux de validation d'une demande sans les trier. Les vues d'approbation (`leave/views.py`, `horilla_api/api_views/leave/views.py`) clôturent la demande quand « le dernier de la liste » valide. Sous PostgreSQL, l'ordre des lignes change après chaque validation. Constaté par un test : avec trois niveaux validés dans l'ordre, la demande restait « demandée ». À l'inverse, un niveau intermédiaire peut clore la demande.

Le défaut touche toute validation à plusieurs niveaux de Horilla, avec ou sans `jed_conges`.

## Ce qui est fait sur la branche `lot-L3/conges`

Aucun fichier du cœur n'est modifié. `jed_conges/correctif_coeur.py` remplace, au démarrage, la méthode `multiple_approvals` par une version qui rend les niveaux dans l'ordre. Une quinzaine de lignes, isolées, avec leur test (`test_la_demande_est_approuvee_apres_le_dernier_niveau`).

C'est une retouche du comportement du cœur, même sans toucher à ses fichiers : le chef de projet l'a approuvée.

## Les autres voies, écartées

- **Corriger le fichier du cœur** (une ligne, `order_by("sequence")`) : plus lisible, mais c'est une modification du cœur à porter à chaque montée de version. À proposer au projet Horilla dans tous les cas.
- **Tout refaire dans `jed_conges`** (réécrire les vues d'approbation) : beaucoup de code dupliqué, à tenir à jour avec Horilla.
- **Ne rien faire** : le circuit de la section 5 ne fonctionne pas de façon fiable.

## Décision

1. Le correctif à l'exécution est retenu. Il se retire quand le cœur trie lui-même les niveaux.
2. Reste à faire : signaler le défaut au projet Horilla (dépôt amont).

Le chef de projet a aussi approuvé, en l'état, deux comportements du circuit : en l'absence du titulaire RH ou du Directeur exécutif, un administrateur débloque la demande ; une demande refusée ne se ré-approuve que par un administrateur.
