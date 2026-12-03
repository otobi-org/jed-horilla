# Ordre des niveaux de validation d'un congé : correctif du cœur à l'exécution

3 décembre 2026. Lot L3. **En attente de l'accord du chef de projet** (CLAUDE.md, règles 1 et 6).

## Le défaut

Dans Horilla 2.4.0, `LeaveRequest.multiple_approvals()` (`leave/models.py`) lit les niveaux de validation d'une demande sans les trier. Les vues d'approbation (`leave/views.py`, `horilla_api/api_views/leave/views.py`) clôturent la demande quand « le dernier de la liste » valide. Sous PostgreSQL, l'ordre des lignes change après chaque validation. Constaté par un test : avec trois niveaux validés dans l'ordre, la demande restait « demandée ». À l'inverse, un niveau intermédiaire peut clore la demande.

Le défaut touche toute validation à plusieurs niveaux de Horilla, avec ou sans `jed_conges`.

## Ce qui est fait sur la branche `lot-L3/conges`

Aucun fichier du cœur n'est modifié. `jed_conges/correctif_coeur.py` remplace, au démarrage, la méthode `multiple_approvals` par une version qui rend les niveaux dans l'ordre. Une quinzaine de lignes, isolées, avec leur test (`test_la_demande_est_approuvee_apres_le_dernier_niveau`).

C'est une retouche du comportement du cœur, même sans toucher à ses fichiers : elle demande l'accord du chef de projet avant fusion.

## Les autres voies, écartées

- **Corriger le fichier du cœur** (une ligne, `order_by("sequence")`) : plus lisible, mais c'est une modification du cœur à porter à chaque montée de version. À proposer au projet Horilla dans tous les cas.
- **Tout refaire dans `jed_conges`** (réécrire les vues d'approbation) : beaucoup de code dupliqué, à tenir à jour avec Horilla.
- **Ne rien faire** : le circuit de la section 5 ne fonctionne pas de façon fiable.

## À décider

1. Accord sur le correctif à l'exécution, ou choix d'une autre voie.
2. Signalement au projet Horilla (dépôt amont).
