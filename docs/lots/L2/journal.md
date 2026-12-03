# Journal du lot L2

### 3 décembre 2026 — Claude Code — fiches de poste (jed_fiches_poste)

Fait : application `jed_fiches_poste` (modèles `FichePoste` et `RattachementPoste`, migration initiale, écrans, onglet de la fiche employé, bloc sur la page du poste, création d'offre non publiée, export PDF, import du document, libellés français) ; `jed_config/` (réglages, dépendances) ; plan `docs/lots/L2/plan-fiches-de-poste.md` ; procédure `docs/procedures/reglages-jed.md` ; document source dans `data/referentiels/fiches-de-poste-horilla.md`. Aucun fichier du cœur de Horilla modifié.

Vérifié : `manage.py test jed_fiches_poste --settings=jed_config.settings_tests` : 79 tests (67 avant la relecture), tous verts, sur SQLite en mémoire. `manage.py check` et `makemigrations --check` sans remarque avec `jed_config.settings`. Lecture du document réel : 28 fiches, 31 rattachements, tous retrouvés dans la base en service (lecture seule).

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

### 3 décembre 2026 — jed-relecteur, puis Claude Code — relecture de jed_fiches_poste

Fait : relecture indépendante de la branche. Corrigés : numéro de version après une révision abandonnée (bloquant) ; liste des agents limitée à l'équipe du responsable ; texte intégral retiré du formulaire ; fiche validée ou archivée figée au niveau du modèle ; formulaire en une transaction, nouvel essai sur la référence, erreurs d'intégrité rendues en message ; bascules de postes tracées dans l'historique ; prénom retiré du document source ; nettoyage strict du HTML avant le PDF ; intertitre terminé par un deux-points ; libellé du rapport pour une fiche archivée ; douze tests ajoutés.

Vérifié : 79 tests verts sur SQLite après corrections.

Reste, de la relecture :
- tests sous PostgreSQL (bloquant pour la fusion, décision du chef de projet) ;
- pas de test qui rende la page du poste avec son bloc ;
- points mineurs non traités : tri FP-100 avant FP-11, libellé des fiches dans « Fiche supérieure », double clic sur « Créer une offre », nombre de requêtes de la liste et du menu, noms techniques des champs dans l'historique, tableau « Organisation du dépôt » de CLAUDE.md à compléter (jed_config, jed_fiches_poste).

Questions (chef de projet), en plus des trois ci-dessus :
4. Rejouer l'import écrase les brouillons, y compris ce que les RH ont complété à la main et les postes rattachés à la main. Faut-il protéger les brouillons modifiés ?
5. Le bloc de la page du poste montre la référence et le statut d'une fiche en brouillon à qui voit le poste. Acceptable ?
6. Un responsable ne voit que ses subordonnés directs. Faut-il descendre aux niveaux inférieurs ?
7. L'agent peut-il télécharger la version signée de sa fiche ? Aujourd'hui non.
8. « Dupliquer » recopie le texte intégral et la fiche supérieure. Voulu ?

Pour : le chef de projet.
