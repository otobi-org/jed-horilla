# Journal du lot L2

### 3 décembre 2026 — Claude Code — fiches de poste (jed_fiches_poste)

Fait : application `jed_fiches_poste` (modèles `FichePoste` et `RattachementPoste`, migration initiale, écrans, onglet de la fiche employé, bloc sur la page du poste, création d'offre non publiée, export PDF, import du document, libellés français) ; `jed_config/` (réglages, dépendances) ; plan `docs/lots/L2/plan-fiches-de-poste.md` ; procédure `docs/procedures/reglages-jed.md` ; document source dans `data/referentiels/fiches-de-poste-horilla.md`. Aucun fichier du cœur de Horilla modifié.

Vérifié : `manage.py test jed_fiches_poste --settings=jed_config.settings_tests` : 67 tests, tous verts, sur SQLite en mémoire. `manage.py check` et `makemigrations --check` sans remarque avec `jed_config.settings`. Lecture du document réel : 28 fiches, 31 rattachements, tous retrouvés dans la base en service (lecture seule).

Reste :
- tests sous PostgreSQL : non lancés, le rôle de l'application ne peut pas créer la base de test (voir la procédure) ;
- `migrate`, essai à blanc et import réel sur la base en service : non faits, ils attendent l'accord du chef de projet ;
- mise en service de `DJANGO_SETTINGS_MODULE` dans les unités systemd ;
- écrans non contrôlés à l'œil dans un navigateur : seuls les tests les ont rendus ;
- recette RH des 28 fiches.

Questions (chef de projet) :
1. Un agent voit-il la fiche de son poste tant qu'elle est en brouillon ? Retenu : non.
2. Le groupe « RH » doit-il recevoir le droit de créer des offres (`recruitment.add_recruitment`) ? Aujourd'hui « Créer une offre » exige ce droit de Horilla en plus.
3. Après l'import, les rubriques « profil » (27 fiches sur 28) et « conditions » (18) sont vides : les fiches d'origine n'ont pas ces intertitres. À compléter par les RH à la recette.

Pour : jed-relecteur (relecture), puis le chef de projet.
