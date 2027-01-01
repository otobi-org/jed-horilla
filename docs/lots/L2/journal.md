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

### 3 décembre 2026 — Claude Code — décisions du chef de projet sur jed_fiches_poste

Décisions reçues et appliquées, chacune avec son test :
1. Un agent ne voit pas de brouillon ; pendant une révision il voit la dernière version validée.
2. « Créer une offre » exige le droit de valider les fiches et le droit Horilla de créer une offre. Ce droit Horilla n'est donné à aucun des deux groupes : le chef de projet l'attribue aux personnes.
3. Import : un brouillon modifié dans Horilla n'est pas écrasé et il est signalé ; un rattachement n'est jamais supprimé ; `--forcer FP-xx` écrase fiche par fiche (jamais une fiche validée ou archivée). La fiche garde l'empreinte du texte écrit par l'import (`empreinte_import`).
4. Sur la page du poste, la référence et le statut d'un brouillon ne sont montrés qu'aux RH ; les autres voient la dernière version validée ou « aucune fiche validée ».
5. Un responsable voit, en lecture seule, les fiches et les agents de tous les niveaux en dessous de lui.
6. L'agent télécharge le PDF de la version validée de sa fiche et le fichier officiel joint. La fiche signée individuellement est hors de ce lot.
7. « Dupliquer » recopie les rubriques et le texte intégral, avec une nouvelle référence et l'intitulé « Copie de … » ; ni fiche supérieure, ni postes, ni statut, version, validation, ni fichier joint.

Vérifié : 93 tests verts sur SQLite ; `check` et `makemigrations --check` sans remarque pour l'application.

À confirmer : « Dupliquer » recopie aussi la catégorie, les horaires et le supérieur indiqué par la fiche (texte libre), que la décision 7 ne cite pas.

Reste : inchangé (tests sous PostgreSQL, `migrate`, import, mise en service, contrôle des écrans dans un navigateur, recette RH). Cette série de changements n'a pas été relue par jed-relecteur.

Pour : jed-relecteur, puis le chef de projet.

### 3 décembre 2026 — jed-relecteur, puis Claude Code — relecture des décisions et tests sous PostgreSQL

Fait : relecture indépendante du commit 12a3982d6 par jed-relecteur : les sept décisions sont appliquées, aucun nouveau point bloquant. Base de test PostgreSQL créée par le chef de projet (`test_horilla_db`). Corrigés après la relecture : les tests n'écrivent plus dans le dossier `media/` servi par l'application (`MEDIA_ROOT` temporaire pendant les tests, dans `jed_config/settings.py`) ; trois tests d'import ajoutés (`--forcer` sur une fiche archivée, brouillon créé à la main avec une référence du document, rattachement manuel conservé quand l'import réécrit la fiche).

Vérifié : `manage.py test jed_fiches_poste --settings=jed_config.settings --keepdb` : 96 tests verts sous PostgreSQL (93 avant les trois ajouts, verts aussi). Les 96 tests n'ont pas été rejoués sur SQLite après les ajouts. `showmigrations` : la migration `0001_initial` n'est pas appliquée sur la base en service.

Reste :
- `migrate`, essai à blanc et import réel, mise en service de `DJANGO_SETTINGS_MODULE`, contrôle des écrans dans un navigateur (dont ce que l'éditeur de texte renvoie au formulaire : il peut changer l'empreinte d'import), recette RH ;
- `makemigrations --check` sur toutes les applications signale une migration en attente dans le cœur (`horilla_documents/0004`), étrangère à cette branche : à traiter à part, décision du chef de projet ;
- points mineurs non traités : coût de la descente hiérarchique (recalculée par fiche), intitulé « Copie de … » tronqué à 100 caractères, fichier joint absent du disque, et ceux de la relecture précédente ;
- à écrire dans la procédure d'import : un brouillon protégé ne reçoit pas les postes nouveaux du document.

Questions (chef de projet) :
1. Un responsable intermédiaire désactivé coupe aujourd'hui la vue du responsable au-dessus sur ses agents. Faut-il traverser les intermédiaires inactifs ?
2. Un poste détaché à la main d'un brouillon dont le texte n'a pas changé est rattaché de nouveau par l'import suivant, sans signalement. Faut-il l'empêcher ?
3. Une fiche validée peut avoir pour fiche supérieure un brouillon, dont l'agent lit alors l'intitulé (onglet, détail, PDF). Faut-il masquer cet intitulé, ou refuser la validation tant que la fiche supérieure n'est pas validée ?
4. Les responsables téléchargent aussi le fichier joint, la décision 6 ne citant que l'agent. Voulu ? Le champ est libellé « Fichier d'origine », le lien « fichier officiel » : quel libellé retenir ?
5. « Dupliquer » recopie aussi la société, la catégorie, les horaires et le supérieur en texte libre. Voulu ?

Pour : le chef de projet.

### 3 décembre 2026 — Claude Code — migrate et import des fiches de poste sur la base en service

Fait, avec l'accord du chef de projet : `migrate --settings=jed_config.settings` (`jed_fiches_poste.0001_initial`, seule migration en attente ; groupes « RH » et « Responsable RH » créés) ; essai à blanc de l'import, puis import réel de `data/referentiels/fiches-de-poste-horilla.md`.

Vérifié : essai à blanc et import réel sans erreur, mêmes chiffres. Dans la base : 28 fiches, toutes en brouillon et en version 1 ; 31 rattachements, tous en vigueur. Une anomalie : intitulé court à renseigner sur FP-25.

Reste :
- services non redémarrés et `DJANGO_SETTINGS_MODULE` non posé dans systemd : le site en service ne montre pas encore les fiches ;
- contrôle des écrans dans un navigateur, recette RH ;
- rubriques vides à compléter par les RH : « profil » (27 fiches), « conditions » (18), « tâches » (FP-21, FP-22, FP-25), « compétences » (FP-02, FP-25) ;
- 41 postes de Horilla sans fiche : à confirmer avec les RH ;
- les cinq questions de l'entrée précédente, toujours ouvertes.

Pour : le chef de projet (mise en service), puis les RH (recette).

### 3 décembre 2026 — Claude Code — fusion dans jedhr-20 et mise en service de jed_fiches_poste

Fait, à la demande du chef de projet : relecture du commit aa4677e3b par jed-relecteur (non bloquante) ; garde des tests de `jed_config/settings.py` resserrée sur la sous-commande `test` ; fusion de `lot-L2/fiches-de-poste` dans `jedhr-20` (3e67e4720) ; `DJANGO_SETTINGS_MODULE=jed_config.settings` posé dans `.env` (la procédure prévoyait un complément d'unité systemd, que `EnvironmentFile` aurait écrasé : procédure corrigée) ; `migrate` (rien à appliquer), `compilemessages`, `collectstatic`, redémarrage de `horilla-web` et `horilla-scheduler`.

Vérifié : 96 tests verts sous PostgreSQL avant la fusion ; `check` sans remarque ; les deux services actifs avec `jed_config.settings` ; page de connexion en 200 ; `/fiches-poste/` renvoie un anonyme vers la connexion.

Reste :
- aucun écran contrôlé à l'œil avec un compte connecté ; personne n'est encore dans les groupes « RH » et « Responsable RH » ;
- `jedhr-20` n'est pas poussée sur `origin` ;
- remarques de la relecture non traitées : pas de test de l'isolation de `MEDIA_ROOT`, dossier temporaire laissé si un test est tué, cas `--forcer` avec poste manuel sur une fiche à postes du document ;
- recette RH, rubriques vides, intitulé court de FP-25, 41 postes sans fiche, cinq questions ouvertes (entrées précédentes) ;
- migration en attente dans le cœur (`horilla_documents`), décision du chef de projet.

Pour : le chef de projet, puis les RH (recette).

### 3 décembre 2026 — Claude Code, jed-relecteur — entrée « Fiches de poste » dans les réglages

Fait, à la demande du chef de projet : entrée « Fiches de poste » dans la page Réglages, rubrique « Organisation », après « Postes » (`jed_fiches_poste/reglages.py`, vue relais `depuis_reglages`, décision `docs/decisions/2026-12-03-entree-reglages-organisation.md`). Aucun fichier du cœur modifié. Deux relectures de jed-relecteur : un point bloquant à la première (le clic vidait le panneau des réglages), corrigé ; aucun à la seconde, dont les deux points à corriger (vraie navigation, cache) sont traités.

Vérifié : 107 tests verts sous PostgreSQL (11 nouveaux) ; `check` sans remarque.

Reste :
- branche `lot-L2/fiches-poste-reglages` non fusionnée, services non redémarrés : l'entrée n'est pas encore sur le site ;
- le clic dans un navigateur n'est pas vérifié : à la recette, contrôler le clic, le retour arrière vers les réglages et la session expirée ;
- le repli n'est testé que pour `BaseSettings` absent ;
- les corrections de la seconde relecture n'ont pas été relues.

Questions (chef de projet) : l'insertion à l'exécution dans une rubrique du cœur est-elle acceptée au regard de la règle 1 ? Un responsable qui n'est pas RH voit une rubrique « Organisation » réduite à cette seule entrée : voulu ?

Pour : le chef de projet.

### 3 décembre 2026 — Claude Code — politiques, discipline et FAQ (jed_politiques)

Fait : document source versé dans `data/referentiels/ethique-discipline-horilla.md` (avec trois titres courts ajoutés, validés par le chef de projet) ; application `jed_politiques` (lecture du document, trace `ElementImporte`, commande `jed_politiques_import`, migration initiale) ; plan `docs/lots/L2/plan-politiques-discipline.md`. Aucun fichier du cœur modifié. L'entrée « Fiches de poste » des réglages a été fusionnée dans `jedhr-20` et mise en service avec l'accord du chef de projet.

Vérifié : 128 tests verts sous PostgreSQL (21 nouveaux pour `jed_politiques`, 107 pour `jed_fiches_poste`) ; `check` et `makemigrations --check` sans remarque pour les deux applications.

Reste :
- relecture, fusion, `migrate`, essai à blanc et import sur la base en service ;
- pièces jointes de P1, P9 et P10 à joindre à la main ;
- validation du document par le Directeur exécutif et le responsable RH, puis `--publier` ;
- rendu des politiques non contrôlé dans un navigateur.

Questions (chef de projet) :
1. `Policy.delete()` du cœur échoue quand on l'appelle sur une politique (l'écran de Horilla supprime par requête et n'est pas touché) : à signaler en amont ?

Pour : jed-relecteur, puis le chef de projet.

### 3 décembre 2026 — jed-relecteur, puis Claude Code — relecture de jed_politiques

Fait : relecture indépendante. Code fusionnable ; un point bloque l'import en service (voir Questions). Corrigés : refus du document si un marqueur « à valider » ou « à trancher » subsiste dans le texte chargé ; note « À trancher » retirée en entier ; codes des types tirés de l'intitulé (S-LICENCIEMENT…) et non du rang ; `--publier` ne publie ni une politique modifiée ni une politique ciblée par les RH, et rappelle les passages laissés de côté ; `--forcer` sur une ligne créée à la main est signalé ; onze tests ajoutés. Titres courts validés et lot L2 confirmés par le chef de projet.

Vérifié : 139 tests verts sous PostgreSQL (32 pour `jed_politiques`). Les corrections n'ont pas été relues.

Reste : `migrate`, essai à blanc, import ; pièces jointes ; validation du document ; rendu dans un navigateur ; pas de fichier de langue dans `jed_politiques` (libellés français en dur dans la commande).

Questions (chef de projet) :
1. **Bloquant pour l'import.** L'API du cœur (`/api/v1/employee/policies/`) renvoie toutes les politiques, publiées ou non, à tout utilisateur connecté : « non publiée » ne tient que dans les écrans. Accepter, fermer cette route dans nginx, ou attendre la validation du document ?
2. P10, étape 5 : qui décide de la sanction ? Sans la proposition, le texte chargé dit « Le N+1 et/ou les RH » pour tout, licenciement compris.
3. Blocage de la connexion du type « Licenciement » : Horilla coupe le compte à la date de début de l'action, pas à la date de sortie. Garder le blocage ?
4. `Policy.delete()` du cœur échoue hors de l'écran de Horilla : à signaler en amont ?

Pour : le chef de projet.

### 3 décembre 2026 — Claude Code — fusion de jed_politiques et import sur la base en service

Décision du chef de projet : importer malgré la limite de l'API du cœur (les politiques non publiées se lisent par l'API pour tout utilisateur connecté).

Fait : fusion de `lot-L2/politiques-discipline` dans `jedhr-20` (56a7fd068) ; `migrate` (`jed_politiques.0001_initial`, seule migration en attente) ; essai à blanc, puis import réel.

Vérifié : essai à blanc et import sans erreur, mêmes chiffres. Dans la base : 10 politiques, aucune publiée, toutes rattachées à la société ; 5 types d'actions disciplinaires (seul « Licenciement » bloque la connexion) ; aucune question de FAQ ; 15 traces d'import.

Reste :
- services non redémarrés (inutile pour ces données : les écrans sont ceux du cœur) ;
- rendu des politiques non contrôlé dans un navigateur ;
- pièces jointes de P1, P9 et P10, à joindre après validation ;
- validation du document, puis `--publier` (politiques visibles de tous, 21 questions de FAQ) ;
- questions 2 à 4 de l'entrée précédente, toujours ouvertes.

Pour : le chef de projet, puis les RH.

### 2026-12-31 — Claude (session principale) — complétude des dossiers : modèle et dates de naissance
Fait : `jed_reprise` porté sur Horilla 2.5.0 (branché par jed_config) ; commandes `jed_reprise_modele` et `jed_reprise_complements` (plan : `plan-reprise-complements.md`). Modèle écrit hors du dépôt pour les RH (184 agents ; 99 dates de naissance pré-remplies depuis le registre). Avec l'accord du chef de projet, après une sauvegarde (horilla-20261231-134756) : import des dates de naissance du registre — 99 complétées, 0 écart, 0 anomalie ; relu dans la base : 99 dates, âges de 23 à 75 ans, contrats inchangés (105).
Vérifié : 53 tests verts sous PostgreSQL ; essai à blanc puis import réel, mêmes chiffres.
Relecture (jed-relecteur) : un bloquant, le lien `venv` versionné, retiré de l'historique de la branche (`venv` et `*.xlsx` ajoutés au .gitignore). Restent à corriger avant la fusion et avant l'import du classeur des RH : C1 matricule inconnu cité tel quel ; C2 sous-champs bancaires ; C3 colonnes renommées ignorées ; C4 erreurs de validation non rattrapées (longueurs, RIB en double, « ² ») ; C5 refus d'écrire dans un dépôt limité au répertoire courant ; C6 test des contrats préexistants ; C7 historiques fantômes des contrats créés puis supprimés, salaire de base vide ; C8 rôle incohérent après --remplacer poste ; C9 validation de liste du classeur. Le chemin --registre (dates de naissance) n'est touché par aucun de ces points.
Constaté à côté : toutes les 4 heures, une tâche planifiée de Horilla réenregistre 104 situations professionnelles (104 lignes d'historique sans utilisateur à chaque passage). Antérieur à cette branche ; à identifier.
Questions (chef de projet) : veuvage absent des situations de Horilla ; âge minimum de 14 ans à confirmer au regard du droit du travail.
Pour : Claude (corrections), puis jed-relecteur.

### 2026-12-31 — Claude (session principale) — complétude : corrections de la relecture
Fait : les neuf points de la relecture sont traités, chacun avec son test.
- C1 : un matricule inconnu est cité par son numéro de ligne.
- C2 : les coordonnées bancaires sont décidées sous-champ par sous-champ.
- C3 : un en-tête absent, renommé ou en double fait refuser le classeur.
- C4 : longueurs, numéro de compte en double (fichier et base), « ² », registre sans colonne, erreurs de Horilla changées en anomalies.
- C5 : refus de tout dépôt git ; test des droits 600.
- C6 : test d'un contrat préexistant.
- C7 : le récepteur de paie qui crée les contrats automatiques est débranché pendant l'import, dans le seul processus de la commande. Plus de contrat, d'historique ni de salaire touchés. Un contrat apparu pendant l'import annule tout, sans suppression.
- C8 : le rôle d'un autre poste est retiré ; le poste est comparé par identifiant.
- C9 : validation de liste sans « = » et bloquante.
- Remarques traitées : date de naissance comparée à la date d'entrée en base, cycles de responsables, sous-champs bancaires vides enregistrés en NULL ; limites écrites dans le plan.

Vérifié : 85 tests verts sous PostgreSQL. Essai à blanc sur la base en service avec le modèle non rempli : tout « inchangé » (104 dates d'entrée, 123 responsables, 179 postes, 99 naissances, 120 adresses), 0 écart, 0 anomalie, contrats inchangés (105).
Pour : jed-relecteur.

### 2026-12-31 — Claude (session principale) — complétude : relecture des corrections
Fait : la relecture des corrections (a57c43a9a) ne relève aucun bloquant ; ses trois points à corriger sont traités, chacun avec son test.
- AC1 : un refus de Horilla devient bien une anomalie ; le bilan et les écritures de l'agent sont retirés.
- AC2 : décision du chef de projet — si la banque ou le compte change sous --remplacer banque, la fiche bancaire est réécrite entièrement d'après le fichier.
- AC3 : naissance et entrée sont comparées telles qu'elles seront en base après l'import.
- Remarques traitées : tests du rebranchement après annulation et du filet de sécurité ; MultipleObjectsReturned rattrapé ; numéros de compte comparés sans espaces ni casse ; situation sans agent ignorée. Les autres limites sont écrites dans le plan.
Vérifié : jed_reprise vert sous PostgreSQL (106 exécutions, dont des tests hérités rejoués par les classes filles) ; nouvel essai à blanc sur la base en service avec le modèle non rempli : 0 écart, 0 anomalie.
Pour : jed-relecteur.

### 2026-12-31 — Claude (session principale) — complétude : quatrième relecture
Fait : aucun bloquant ; les deux points à corriger sont traités, avec leurs tests.
- AC3-bis : le contrôle d'âge ligne par ligne est retiré de normaliser() ; il ne se fait plus que dans la commande, avec les valeurs qui seront en base. Le cas du test pur est déplacé dans un test de commande.
- AC2-bis : le numéro de compte est comparé sans espaces ni casse aussi pour décider d'un écart ou d'un remplacement.
- Mineurs : motif distinct pour une incohérence déjà présente dans Horilla ; classes de tests sans double exécution ; limites écrites dans le plan.
Vérifié : 80 tests verts sous PostgreSQL, chacun exécuté une fois. Essai à blanc sur la base en service, modèle non rempli : 0 écart, 0 anomalie.

### 2026-12-31 — jed-relecteur, puis Claude (session principale) — complétude : relecture finale
Fait : relecture de 7a3b22e64 sans bloquant ni point à corriger. Mineur Mi1 traité : l'assertion du cas « entrée et naissance nouvelles incohérentes » fixe la donnée accusée (date_naissance).
Vérifié : 80 tests verts sous PostgreSQL.
Pour : fusion dans jedhr-20.

### 2026-12-31 — Claude (session principale) — fiche et plan de jed_socle
Fait : fiche `docs/lots/L2/fiche-jed-socle.md` (DP-02 à DP-05, historique, 9 cas de parts, 8 contrôles, 9 questions) et plan `docs/lots/L2/plan-jed-socle.md` (modèles, tables datées, fonctions pures, écrans, tests, étapes), tirés du cahier des charges, du document de phase 1 et du cahier de paie.
Vérifié : comptes en lecture seule dans la base (contrats, types d'emploi) ; champs existants de Horilla. Aucun code, aucune migration.
Reste : validation du plan ; tests puis code ; relecture ; mise en service.
Questions : règle des parts et cas 6 et 8 (comptable) ; enfants à charge ; convention, catégories et échelons ; types de contrat et limites du CDD ; destinataires des alertes ; place de DP-06 ; veuvage ; matricule du registre ; nationalité et expiration de la pièce.
Pour : le chef de projet (validation), puis jed-testeur.

### 2026-12-31 — Claude (session principale) — module jed_socle : tests, code, première relecture
Fait : module `jed_socle` selon le plan validé : règles pures (`regles.py`), modèles et migration unique réversible, `data/parametres/` (barème des parts, limites des contrats, types de contrat et de pièce, classification vide), commandes `jed_socle_parametrage` et `jed_socle_alertes`, onglet « Dossier JED », formulaires, page « Alertes contrats », droits réservés aux groupes RH et Responsable RH, libellés français, protection de l'export générique de Horilla (`protection.py`).
Vérifié : 94 tests de `jed_socle` verts sous PostgreSQL ; 499 tests des modules JED verts ; 1 372 tests de `employee` et `payroll` verts (1 échec attendu, marqué par Horilla) ; `check` sans remarque ; migration défaite puis réappliquée sur la base de test ; sur la base en service, `migrate --plan` (lecture seule) ne montre que `jed_socle.0001_initial`.
Relecture (jed-relecteur) : un point bloquant, B1 : l'export générique de Horilla aurait livré le dossier JED à tout agent (« Default Export Access » est actif en service) ; corrigé et testé, voir le point 9 des limites du plan. Corrigés : C1 historique des compléments de contrat dans l'onglet ; C2 historique des tables datées et ligne confirmée figée ; C3 contrat précédent forcément antérieur, rang documenté et posé en question ; C4 commande `jed_socle_alertes` ; C5 doublon de fichier refusé ; C6 cette note. Remarques traitées : alertes limitées aux contrats actifs, brouillons exclus ; 29 février ; lignes d'historique vides masquées ; anomalies traduites ; lien vers le contrat précédent vidé à sa suppression ; chaîne en boucle sans plantage ; numéros de ligne justes ; fin d'essai après la fin du contrat refusée ; tests Responsable RH, historique de contrat, panne en cours d'écriture.
Constaté à côté : `makemigrations --check` signale sur `jedhr-20` des changements non migrés dans `horilla_documents` (cœur), antérieurs à cette tâche ; non traités.
Reste : seconde relecture ; accord du chef de projet pour la fusion, la protection de l'export et la mise en service (sauvegarde, `migrate`, `jed_socle_parametrage`, `compilemessages`, redémarrage) ; colonnes de `jed_socle` dans l'import de `jed_reprise` ; reprise des contrats réels.
Questions : fiche, questions 1 à 5 et 8 à 11 (comptable et RH).
Pour : jed-relecteur (seconde relecture), puis le chef de projet.

### 2026-12-31 — Claude (session principale) — jed_socle : corrections de la seconde relecture
Fait : B2 (regroupement, tri, regroupement de l'API sur un champ choisi par le client) fermé par l'intergiciel de `protection.py`, qui refuse hors RH toute requête citant `dossier_socle`, `contrat_socle` ou `renouvele_par` dans un paramètre ; C1 lignes confirmées protégées des suppressions en masse (récepteur `pre_delete`) et de la suppression dans l'administration ; C2 cumul avec interruptions documenté (plan, point 4) et posé en question 12 ; remarques : chargement refusant décimales négatives ou refusées en base (avec fichier et clé), fichiers avec BOM acceptés, docstring et plan corrigés (Horilla refuse déjà l'export direct des modèles `jed_socle`), en-tête « fuzzy » retiré du catalogue.
Vérifié : 102 tests de `jed_socle` verts ; suites `jed_*`, `employee`, `payroll`, `leave`, `base`, `horilla_api`, `horilla_views`, `attendance` : 3 931 tests, 31 échecs et 4 erreurs, tous dans six modules (`test_forecast_request`, `test_leave_forecast_api`, `test_telemetry`, `test_export_permission_seeding`, `test_demo_date_windows`, `test_api_versioning`) qui donnent exactement le même résultat sur `jedhr-20` sans `jed_socle` (31 échecs, 4 erreurs) : antérieurs, non liés. La fuite par regroupement n'a pas été reproduite dans un test ; le refus l'est.
Reste : troisième relecture ; accord du chef de projet (fusion, protection, mise en service).
Questions : fiche, questions 12 (RH ou juriste) et 13 (chef de projet) ajoutées.
Pour : jed-relecteur, puis le chef de projet.

### 2027-01-01 — Claude (session principale) — jed_socle : troisième relecture, cloison structurelle
Fait : la troisième relecture a trouvé un contournement du filtrage des paramètres (sous-requête interne des démissions qui reprend l'en-tête `HX-Current-URL`, `offboarding/views.py`), plus deux chemins non exploitables (chaînes décodées par Horilla, étiquettes d'audit des historiques). Changement d'approche : plus aucune relation de Horilla vers `jed_socle` (`related_name="+"` sur les liens vers l'agent, le contrat et le contrat précédent ; historiques sans `HorillaAuditInfo`). Filtrage des paramètres et ajout à `_EXPORT_SENSITIVE_PARTS` retirés ; reste l'intergiciel qui refuse l'export direct d'un modèle `jed_socle` hors RH. Migration régénérée (toujours une seule, jamais appliquée en service). Plan, point 9, réécrit.
Vérifié : 99 tests de `jed_socle` verts, dont un test qui parcourt tous les modèles installés (rectifié par la quatrième relecture : il ne voyait pas les relations cachées, voir l'entrée suivante) ; suites `jed_*`, `employee`, `payroll`, `horilla_views`, `offboarding` : 1 971 tests verts (1 échec attendu, marqué par Horilla).
Reste : quatrième relecture ; accord du chef de projet pour la mise en service.
Pour : jed-relecteur, puis le chef de projet.

### 2027-01-01 — Claude (session principale) — jed_socle : quatrième relecture, plus aucune relation Django vers Horilla
Fait : la quatrième relecture a montré qu'une clé étrangère cachée reste suivie par l'ORM sous le nom « + » ; vérifié par un test (`Employee.objects.values_list("+__numero_ipres")` rendait le numéro IPRES). Correction : plus aucun champ relationnel vers Horilla ; identifiants `employe_id`, `contrat_id`, `contrat_precedent_id` relus par des propriétés ; contraintes de clé étrangère posées en base par `RunSQL` réversible (cascade, mise à vide) ; auteur des historiques en `history_user_id` sans clé vers les comptes. Test de cloison étendu aux relations cachées, test des chemins « + » depuis l'agent, le contrat et le compte, test de suppression en cascade. Plan, point 9, réécrit.
Vérifié : 102 tests de `jed_socle` verts ; migration défaite puis réappliquée sur la base de test, les trois contraintes présentes après application, aucune table après retour arrière.
Vérifié aussi : suites `jed_*`, `employee`, `payroll`, `horilla_views`, `offboarding` : 1 974 tests verts (1 échec attendu, marqué par Horilla).
Reste : cinquième relecture, accord du chef de projet.
Pour : jed-relecteur, puis le chef de projet.

### 2027-01-01 — Claude (session principale) — jed_socle : cinquième relecture
Fait : la cinquième relecture confirme la cloison (aucun chemin de lecture restant). Corrigé : un contrat précédent déjà pris par un autre complément provoquait une erreur serveur au lieu d'un message (unicité contrôlée par le formulaire, test ajouté) ; erreurs « agent inconnu » et « contrat inconnu » rattachées au formulaire entier (plus d'erreur serveur sur un champ exclu) ; traductions manquantes ; docstring contradictoire. Remarques traitées : contraintes en base différées (`DEFERRABLE INITIALLY DEFERRED`) ; suppression d'un agent ou d'un contrat par Horilla : le dossier ou le complément est supprimé par l'ORM avant, ce qui garde la ligne de suppression dans l'historique (test ajouté). Plan, point 9 : PostgreSQL seul, historique des suppressions, tests de cloison à rejouer à chaque montée de version de Horilla.
Vérifié : 103 tests de `jed_socle` verts ; contraintes différées présentes dans la base de test ; suites `jed_*`, `employee`, `payroll`, `horilla_views`, `offboarding` : 1 975 tests verts (1 échec attendu, marqué par Horilla).
Reste : sixième relecture, accord du chef de projet pour la mise en service.
Pour : jed-relecteur, puis le chef de projet.

### 2027-01-01 — Claude (session principale) — jed_socle : sixième relecture
Fait : sixième relecture sans point bloquant ; elle a vérifié par des tests jetables la suppression en masse, l'agent protégé, le retour arrière, le formulaire en modification, les contraintes différées et le retour arrière de la migration. Corrigé : le plan annonçait à tort que la migration ne posait ses contraintes que sur PostgreSQL ; il dit maintenant qu'elle exige PostgreSQL, et rappelle l'effet des contraintes différées sur un futur import en masse. Quatre tests ajoutés dans la branche (suppression en masse de contrats chaînés, agent protégé, retour arrière, modification qui garde son précédent). Remarques gardées comme limites : la remise à vide du précédent n'a pas de ligne d'historique ; signal non branché sur d'éventuels modèles proxy (aucun aujourd'hui) ; deux enregistrements simultanés du même précédent donneraient une erreur 500.
Vérifié : 107 tests de `jed_socle` verts.
Reste : accord du chef de projet pour la fusion et la mise en service (sauvegarde, migrate, paramétrage, compilemessages, collectstatic, redémarrage).
Pour : le chef de projet.

### 2027-01-01 — Claude (session principale) — jed_socle : mise en service
Fait : avec l'accord du chef de projet, sauvegarde (489 tables), fusion de lot-L2/jed-socle dans jedhr-20, `migrate` (jed_socle.0001_initial seule ; trois contraintes différées posées), `jed_socle_parametrage` (barème des parts 1, limites 1, types de contrat 6, types de pièce 3 ; valeurs non confirmées), `compilemessages`, `collectstatic`, redémarrage de horilla-web et horilla-scheduler.
Vérifié : services actifs ; page de connexion 200, pages JED redirigées vers la connexion sans session ; avec le compte administrateur (le groupe RH n'a aucun membre), page des alertes, onglet « Dossier JED » et lien depuis la fiche de l'agent en 200 ; groupes RH et Responsable RH : 27 droits jed_socle chacun ; aucune erreur dans le journal du service.
Reste : confirmation des valeurs des tables datées (comptable, RH) ; liste des catégories et échelons ; membres du groupe RH ; reprise des données du dossier et des vrais contrats.
Pour : le chef de projet, les RH, le comptable.

### 2027-01-01 — Claude (session principale) — reprise des champs du dossier JED
Fait : plan `docs/lots/L2/plan-reprise-socle.md` (décisions du chef de projet du 1er janvier 2027). `jed_reprise_complements` importe maintenant matricule du registre, N° IPRES, N° CSS, pièce d'identité, nationalité, classification et situation du dossier JED depuis le classeur des RH ; `jed_reprise_modele` les pré-remplit et liste les types de pièce. `jed_socle` : champs `matricule_registre` (unique) et `nationalite`, migration 0002 (deux colonnes, réversible), onglet et traductions. `--champs` : une anomalie sur un champ non retenu ne bloque plus.
Vérifié : 215 tests de `jed_reprise` et `jed_socle` verts (tests écrits avant le code) ; migration 0002 défaite puis réappliquée sur la base de test.
Reste : relecture ; mise en service (migration 0002) avec l'accord du chef de projet ; essai à blanc sur la base en service seulement après la migration.
Questions : forme des numéros IPRES, CSS et de pièce (RH) ; définition de l'enfant à charge (RH) ; convention et catégories (RH, comptable).
Pour : jed-relecteur, puis le chef de projet.

### 2027-01-01 — Claude (session principale) — reprise du dossier JED : première relecture
Fait : relecture sans point bloquant. Corrigé : les anomalies des champs écartés par `--champs` restent dans le rapport (section non bloquante) ; une référence désactivée n'est plus pré-remplie (le classeur renvoyé sans changement ne bloque plus) ; une catégorie se cherche par code avant le libellé ; une pièce incomplète en base est complétée ; un refus du dossier JED est dit comme tel. Plan : limites complétées.
Vérifié : 221 tests de `jed_reprise` et `jed_socle` verts.
Questions : normaliser le matricule du registre (casse) ? (chef de projet).
Reste : relecture des corrections, puis accord du chef de projet pour la mise en service.

### 2027-01-01 — Claude (session principale) — reprise du dossier JED : seconde relecture
Fait : seconde relecture sans point bloquant (19 scénarios jetables, aucune régression). Corrigé : une pièce à moitié saisie dans le dossier JED n'est plus pré-remplie (le classeur renvoyé tel quel ne bloque plus) ; mode d'emploi et plan mis à jour ; trois tests ajoutés (aller-retour d'une pièce à moitié saisie, pièce incomplète discordante, échelon désactivé).
Vérifié : 224 tests de `jed_reprise` et `jed_socle` verts.
Reste : accord du chef de projet pour la mise en service (migration jed_socle 0002) ; question sur la casse du matricule du registre.
Pour : jed-relecteur (dernière correction), puis le chef de projet.

### 2027-01-01 — Claude (session principale) — reprise du dossier JED : mise en service
Fait : avec l'accord du chef de projet, troisième relecture sans point bloquant ni à corriger ; sauvegarde (502 tables ; baisse de lignes expliquée par la purge du journal d'exécution des tâches planifiées et deux sessions expirées) ; fusion de lot-L2/reprise-socle ; `migrate` (jed_socle.0002 seule) ; `compilemessages`, `collectstatic`, redémarrage. Nouveau classeur des RH (`../donnees-jed/completude-dossiers-2027-01-01.xlsx`, mode d'emploi à jour, liste des types de pièce), hors dépôt, en 600.
Vérifié : services actifs, page de connexion 200, aucune erreur au journal ; essai à blanc sur la base en service avec le classeur du 31 décembre puis avec celui du 1er janvier : 184 lignes, 0 écart, 0 anomalie, aucun dossier créé, 105 contrats.
Reste : import réel quand le classeur rempli revient ; question sur la casse du matricule du registre ; migration en attente du cœur (`horilla_documents`), antérieure, à trancher par le chef de projet.
Pour : le chef de projet, les RH.

### 2027-01-01 — Claude (session principale) — import complet du personnel : procédure et scénarios
Fait : le chef de projet annonce que les RH préparent un nouveau fichier complet (les données actuelles ne sont pas fiables) et demande d'établir processus, principes et scénarios pour que ce prochain import passe. Décisions : garder référentiels et fiches, réécrire les agents par matricule, désactiver les absents ; agents fictifs de référence ; répétition sur une base séparée du serveur ; processus d'import d'abord, puis paie. Rédigés : `docs/procedures/import-du-personnel.md` (principes, format du classeur en trois feuilles, contrôles, déroulement, contrôles après import, six questions) et `docs/lots/L2/scenarios-parcours-agent.md` (16 scénarios fictifs). Le plan de reprise des contrats est marqué remplacé.
Vérifié : état de la base en service (totaux) : 184 agents liés à un compte, 1 220 droits à congé, aucune demande de congé, aucun bulletin, 5 pointages.
Reste : validation de la procédure et réponses aux six questions ; puis tests des scénarios, puis code.
Pour : le chef de projet, puis les RH.

### 2027-01-01 — Claude (session principale) — import complet du personnel : outillage
Fait : branche `lot-L2/import-personnel`.
- cas de référence fictifs (`tests/cas_reference/personnel/`, scénarios S1, S3, S7, S12, S13, S14, S16) ;
- contrôles du fichier (`jed_reprise/personnel.py`) ;
- recalcul des droits à congé (`jed_conges/attribution.py`) ;
- commande d'import `jed_import_personnel` (essai à blanc, tout ou rien) et modèle du classeur `jed_import_personnel_modele` ;
- outil de répétition `scripts/exploitation/jed_repetition.py` et sa section dans `docs/procedures/import-du-personnel.md`.
Vérifié : tests de jed_reprise, jed_socle, jed_conges et des outils d'exploitation (résultats dans la demande de fusion). Répétition sur une copie de la sauvegarde de 10 h 38 : migration 0002 appliquée à la copie, modèle pré-rempli (184 agents, 182 contrats depuis le registre), essai à blanc : 222 anomalies, 195 signalements, tous des manques connus. Copie supprimée ensuite.
Reste : relecture ; scénarios S2, S4 à S6, S8 à S11, S15 à écrire en cas ; le fichier des RH.
Questions : identifiant de connexion et Microsoft 365, âge minimum (chef de projet) ; statut Prestation et Vacation, définition de l'enfant à charge (RH).
Pour : jed-relecteur, puis le chef de projet.

### 2027-01-01 — Claude (session principale) — import du personnel : corrections après relecture
Fait : 1 point bloquant et 8 points à corriger de la relecture, avec les décisions du chef de projet (procédure, réponses 7 à 10).
- matricule de forme invalide : anomalie par rang de ligne ;
- contrat en cours absent du fichier : bloqué avant toute écriture, message clair ;
- date de début corrigée : rapprochement dans l'ordre ;
- contrat futur en brouillon ;
- comptes administrateurs protégés, seuil de 10 désactivations (`--desactivations`), désactivation sans créer de compte ;
- contrat en cours aligné sur la situation ;
- âge minimum à la date d'entrée ;
- compte orphelin au même courriel signalé ;
- listes du modèle acceptées par l'import, justificatifs cochés sans date comptés ;
- tests du tout ou rien pendant l'écriture, de l'essai à blanc sans effet, du nettoyage du courrier de la répétition.
Vérifié : voir la demande de fusion.
Reste : seconde relecture.
Pour : jed-relecteur.

### 2027-01-01 — Claude (session principale) — import du personnel : seconde relecture
Fait : seconde relecture sans point bloquant ; ses 4 points à corriger sont faits :
- rapprochement dans l'ordre seulement si l'ordre des contrats de Horilla suit celui du fichier, hors contrats terminés ;
- brouillon de Horilla face à un brouillon du fichier refusé avec un message clair (date de début du contrat) ; messages de Horilla repris quand ils n'ont pas de champ ;
- tests du tout ou rien à l'étape des contrats (création et désactivation annulées), du seuil exact, du renouvellement futur sur un agent existant, du brouillon qui passe en cours, du compte « staff », d'une fiche ancienne invalide ;
- agent désactivé encore responsable : signalé (remarque R-1).
Vérifié : voir la demande de fusion.
Pour : le chef de projet.

### 2027-01-01 — Claude (session principale) — import du personnel : mise en service
Fait : avec l'accord du chef de projet, sauvegarde horilla-20270101-124112 (502 tables), fusion de `lot-L2/import-personnel` dans `jedhr-20` (aucune migration), traductions et fichiers statiques, redémarrage de horilla-web et horilla-scheduler.
Vérifié : `check` sans remarque ; site en ligne ; aucune erreur dans les journaux après le redémarrage ; commande `jed_import_personnel` disponible.
Reste : fichier des RH (classeur `repetition-personnel-2027-01-01.xlsx` dans ../donnees-jed/, à leur remettre par un moyen sûr) ; essai à blanc, répétition, puis import réel avec l'accord du chef de projet.
Questions : identifiant de connexion et Microsoft 365 ; âge minimum ; casse des matricules (chef de projet) ; Prestation et Vacation, enfant à charge (RH).
Pour : le chef de projet et les RH.
