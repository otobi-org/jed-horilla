# Journal du lot L3 — Congés, demandes et documents

### 2026-12-03 — Claude Code — jours fériés et congés (`lot-L3/conges`)
Fait : application `jed_conges` ; commandes `jed_jours_feries`, `jed_conges_parametrage`, `jed_conges_attribution`, `jed_conges_majorations`, `jed_conges_controle` ; circuit de validation par type de congé et contrôles à la demande ; tables `data/parametres/conges-types.csv` et `conges-majorations-anciennete.csv` ; documents de référence versés dans `data/referentiels/` ; plan (`docs/lots/L3/plan.md`) et procédure (`docs/procedures/conges.md`).
Vérifié : `manage.py test jed_conges --settings=jed_config.settings --keepdb` sous PostgreSQL : 117 tests, 116 verts, 1 sauté (cas de recette 10, reprise des soldes hors lot). Aucune migration induite dans le cœur.
Reste : rien n'a été exécuté sur la base en service (ni `migrate`, ni import, ni essai à blanc : les tables de `jed_conges` n'y existent pas). Reprise des soldes. Majoration pour les mères. Suite complète de Horilla non rejouée.
Questions (chef de projet, puis RH et Directeur exécutif) : décisions D1 à D7 ; noms courts ; date d'appréciation de l'ancienneté pour la majoration ; vacataires sous contrat de travail à distinguer des prestataires ; droits des stagiaires ; droit du titulaire RH à valider ; correctif du cœur sur l'ordre des niveaux ; les dix écarts listés dans le plan.
Pour : jed-relecteur, puis le chef de projet.
