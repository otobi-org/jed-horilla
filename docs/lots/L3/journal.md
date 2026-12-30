# Journal du lot L3 — Congés, demandes et documents

### 2026-12-03 — Claude Code — jours fériés et congés (`lot-L3/conges`)
Fait : application `jed_conges` ; commandes `jed_jours_feries`, `jed_conges_parametrage`, `jed_conges_attribution`, `jed_conges_majorations`, `jed_conges_controle` ; circuit de validation par type de congé et contrôles à la demande ; tables `data/parametres/conges-types.csv` et `conges-majorations-anciennete.csv` ; documents de référence versés dans `data/referentiels/` ; plan (`docs/lots/L3/plan.md`) et procédure (`docs/procedures/conges.md`).
Vérifié : `manage.py test jed_conges --settings=jed_config.settings --keepdb` sous PostgreSQL : 117 tests, 116 verts, 1 sauté (cas de recette 10, reprise des soldes hors lot). Aucune migration induite dans le cœur.
Reste : rien n'a été exécuté sur la base en service (ni `migrate`, ni import, ni essai à blanc : les tables de `jed_conges` n'y existent pas). Reprise des soldes. Majoration pour les mères. Suite complète de Horilla non rejouée.
Questions (chef de projet, puis RH et Directeur exécutif) : décisions D1 à D7 ; noms courts ; date d'appréciation de l'ancienneté pour la majoration ; vacataires sous contrat de travail à distinguer des prestataires ; droits des stagiaires ; droit du titulaire RH à valider ; correctif du cœur sur l'ordre des niveaux ; les dix écarts listés dans le plan.
Pour : jed-relecteur, puis le chef de projet.

### 2026-12-03 — Claude Code — corrections après relecture (`lot-L3/conges`)
Fait : relecture de jed-relecteur, trois points bloquants dans le circuit, corrigés. (1) Double débit possible par l'API : les décisions s'exécutent en transaction (`jed_conges/middleware.py`), une décision refusée n'écrit rien. (2) Demande refusée ré-approuvable sans tous les niveaux : refusé. (3) Demande allongée après une validation : le circuit repart du premier niveau. La clôture propre à JED est retirée ; l'ordre des niveaux est rendu au cœur par `jed_conges/correctif_coeur.py`. Tests dépendants de la date corrigés ; jour férié saisi sans société pris en compte ; écarts et limites ajoutés au plan.
Vérifié : `test jed_conges` : 125 tests, 124 verts, 1 sauté. `test leave` (cœur, avec `jed_conges`) : 133 verts. Sous PostgreSQL.
Reste : seconde relecture des corrections. Points non bloquants de la relecture laissés en limites dans le plan (suppléance, refus par un responsable hors circuit, API et contrôles à la demande).
Questions (chef de projet) : accord sur le correctif à l'exécution du cœur (`docs/decisions/2026-12-03-ordre-des-niveaux-de-validation.md`) ; une demande refusée peut-elle être ré-approuvée, et par qui ; suppléance des niveaux RH et Directeur exécutif ; l'API est-elle utilisée à JED.
Pour : jed-relecteur (seconde passe), puis le chef de projet.

### 2026-12-03 — Claude Code — seconde relecture (`lot-L3/conges`)
Fait : seconde passe de jed-relecteur sur les corrections : les trois bloquants sont levés, aucun nouveau bloquant dans le code. Une variante corrigée (demande approuvée, refusée, puis ré-approuvée par le lot de l'API) : les validations d'une demande refusée sont remises à zéro. Limites ajoutées au plan.
Vérifié : `test jed_conges` : 126 tests, 125 verts, 1 sauté ; `test leave` : 133 verts. Sous PostgreSQL.
Reste : l'accord du chef de projet sur `jed_conges/correctif_coeur.py` bloque la fusion. Non vérifié : formulaires HTTP de modification, validations simultanées, suite Horilla hors `leave`, retour arrière de la migration, comportement sous gunicorn.
Questions : voir l'entrée précédente, plus : l'API de Horilla est-elle utilisée à JED (défaut du cœur sur le refus par l'API).
Pour : le chef de projet.

### 2026-12-03 — Claude Code — accord du chef de projet (`lot-L3/conges`)
Fait : le chef de projet approuve le correctif à l'exécution de l'ordre des niveaux, et les comportements actuels du circuit (déblocage par un administrateur en l'absence d'un titulaire ; demande refusée ré-approuvable par un administrateur seulement). Décision consignée.
Vérifié : rien de nouveau à vérifier (documentation et commentaire seulement).
Reste : fusion dans `jedhr-20`, `migrate` et mise en service, sur accord exprès. Signalement des deux défauts au projet Horilla.
Questions (chef de projet) : l'API de Horilla est-elle utilisée à JED ; date d'appréciation de l'ancienneté pour la majoration.
Pour : le chef de projet.

### 2026-12-03 — Claude Code — fusion et mise en service (`jedhr-20`)
Fait : sur accord du chef de projet, `lot-L3/conges` fusionnée dans `jedhr-20` ; `migrate jed_conges` (4 tables), `compilemessages`, `collectstatic`, redémarrage de `horilla-web` et `horilla-scheduler`. Essais à blanc sur la base en service : `jed_jours_feries` (42 jours fériés à créer, 10 dates estimées) et `jed_conges_parametrage` (10 types, dimanche, 4 lignes de barème à créer). Rien n'a été créé.
Vérifié : services actifs, page de connexion en 200. Signalé par l'essai à blanc : le titulaire du niveau « RH » n'a pas le droit de modifier les demandes de congé ; 61 agents actifs sans responsable.
Reste : imports réels (jours fériés, paramétrage, attribution), sur accord exprès. L'essai à blanc de `jed_conges_attribution` n'est possible qu'après le paramétrage réel. Pousser `jedhr-20` sur origin.
Questions : réponses du chef de projet — l'API de Horilla est utilisée à JED : le défaut du cœur sur le refus par l'API (solde recrédité à celui qui refuse) est à traiter avant l'ouverture des congés aux agents ; la date d'appréciation de l'ancienneté est à demander aux RH, avec D1 à D7.
Pour : le chef de projet.

### 2026-12-04 — Claude Code — imports réels (`jedhr-20`)
Fait : sur accord du chef de projet, sur la base en service : `jed_jours_feries` (42 jours fériés créés, dont 10 dates estimées) et `jed_conges_parametrage` (10 types de congé, dimanche en repos hebdomadaire, 4 lignes de barème).
Vérifié : second passage des deux commandes : 0 création, 42 jours fériés et 10 types inchangés. Essai à blanc de `jed_conges_attribution` au 04/12/2026 : 1 100 attributions à créer pour 120 permanents et 3 stagiaires ; congé annuel et permission familiale pour 104 permanents ; 16 permanents sans date d'entrée ; 61 agents hors champ (60 vacataires, 1 sans type d'emploi).
Reste : attribution réelle, sur accord exprès et à la date de démarrage voulue (le congé annuel crédite un mois dès l'attribution). Droit du titulaire RH à valider (groupe RH). Défaut du cœur sur le refus par l'API. Reprise des soldes.
Questions : date de démarrage des congés dans Horilla (chef de projet, RH).
Pour : le chef de projet.

### 2026-12-04 — Claude Code — droit du titulaire RH et refus par l'API (`lot-L3/refus-api`)
Fait : sur demande du chef de projet. (1) Dans la base en service, le titulaire du poste « Responsable ressources humaines » est placé dans le groupe « Leave Manager » de Horilla pour la société (choix du chef de projet ; le groupe « RH » de JED n'a aucun droit sur les congés). (2) Correctif à l'exécution : le refus d'un congé par l'API recrédite le demandeur (`jed_conges/correctif_coeur.py`). (3) Relevé par la relecture et traité : le lot de l'API ne redébite plus un congé dont l'annulation est demandée.
Vérifié : `test jed_conges leave` sous PostgreSQL : 263 tests, OK (1 ignoré : cas 10 de la recette). L'essai à blanc de `jed_conges_parametrage` ne signale plus de droit manquant. Relecture de jed-relecteur : aucun bloquant sur le correctif ; une phrase fausse de la décision corrigée.
Reste : fusion dans `jedhr-20` et redémarrage, sur accord exprès. Défauts de l'API laissés ouverts : voir `docs/decisions/2026-12-04-refus-de-conge-par-l-api.md`.
Questions : aucune nouvelle.
Pour : le chef de projet.

### 2026-12-04 — Claude Code — fusion et mise en service du refus par l'API (`jedhr-20`)
Fait : sur accord du chef de projet, `lot-L3/refus-api` fusionnée dans `jedhr-20` ; `compilemessages`, `collectstatic`, redémarrage de `horilla-web` et `horilla-scheduler`. Aucune migration en attente.
Vérifié : après fusion, `test jed_conges leave` sous PostgreSQL : 263 tests, OK (1 ignoré : cas 10 de la recette). Services actifs, page de connexion en 200, aucune erreur de démarrage dans les journaux des services (une seule erreur relevée : une requête extérieure sur l'adresse IP, refusée par `ALLOWED_HOSTS`, sans rapport avec la fusion). Non vérifié : un refus réel par l'API sur la base en service (aucun congé n'y est attribué).
Reste : pousser `jedhr-20` sur origin. Attribution réelle des congés, à la date de démarrage voulue. Reprise des soldes. Signalement des défauts au projet Horilla. Défauts de l'API laissés ouverts : voir `docs/decisions/2026-12-04-refus-de-conge-par-l-api.md`.
Questions : date de démarrage des congés dans Horilla (chef de projet, RH).
Pour : le chef de projet.

### 2026-12-04 — Claude Code — nombre de jours affiché par type de congé (`lot-L3/affichage-droits-conges`, puis `jedhr-20`)
Fait : constaté par le chef de projet : l'écran des types de congé affichait « 1 » jour pour tous les types. Horilla affiche le champ `count` et calcule les soldes sur `total_days` ; `jed_conges_parametrage` laissait `count` à 1. Corrigé : pour un type limité, `count` porte le même chiffre que `total_days`. Relecture de jed-relecteur : aucun bloquant ; tests complétés. Sur accord du chef de projet : fusion dans `jedhr-20`, passage réel de `jed_conges_parametrage` sur la base en service (4 types mis à jour : congé annuel 2, permission familiale 15, maternité 98, récupération 0), redémarrage des services. `jedhr-20` poussée sur origin (point resté ouvert dans l'entrée précédente).
Vérifié : `test jed_conges leave` sous PostgreSQL : 265 tests, OK (1 ignoré). Second passage de la commande : 10 types inchangés. Valeurs relues dans la base. Services actifs, page de connexion en 200. Aucun solde touché : aucune attribution en place, et `count` ne sert à aucun calcul du cœur (relecture). Non vérifié : l'affichage dans un navigateur ; un client de l'API qui lirait `count`.
Reste : les six types sans plafond affichent toujours « 1 » (Horilla n'affiche pas « illimité » sur cet écran) : valeur à convenir ou retouche du cœur, à trancher par le chef de projet. Le congé annuel affiche 2 (crédit mensuel), pas 24 : à expliquer dans le guide des RH. Attribution réelle : le chef de projet attend la date de démarrage donnée par les RH ; d'ici là le formulaire de demande ne propose aucun type.
Questions : date de démarrage des congés (RH) ; affichage des types sans plafond (chef de projet).
Pour : le chef de projet.

### 2026-12-09 — Claude Code — Règles de congés : démarrage au 1er janvier 2027 et reliquats
Fait : `data/referentiels/regles-conges-horilla.md` mis à jour d'après la version transmise par le chef de projet (décision du 9 décembre 2026) : mention du démarrage en tête, type « Reliquat antérieur à 2027 » (section 3), section 8 réécrite, cas de recette 10 remplacé et cas 11 ajouté. Le document des jours fériés transmis le même jour est identique à celui du dépôt, hors la sous-section « Adaptations pour Horilla » ajoutée ici le 3 décembre : il n'est pas modifié.
Vérifié : comparaison section par section des deux documents. Aucun code ni paramètre modifié, aucun test lancé.
Reste (aucun de ces points n'est fait) :
- `data/parametres/conges-types.csv` : ajouter le type « Reliquat antérieur à 2027 » ; le congé annuel est aujourd'hui réservé aux agents dont la date d'entrée est connue (`date_entree=oui`), ce que la section 8, point 6, contredit.
- Cas 11 (0 jour au 1er janvier 2027, 2 jours au 31 janvier) : `jed_conges_attribution` donne aujourd'hui le droit du mois dès l'attribution, et le plan prévoit un crédit le 1er de chaque mois. À vérifier par un test avant de conclure ; non vérifié à ce jour.
- Cas 10 : le test sauté de `jed_conges/tests/test_recette.py` (ancienne reprise des soldes) est à réécrire pour le reliquat.
- Saisie des reliquats par les RH avec date, auteur et pièce de validation.
Questions, pour le chef de projet :
1. « Consommé avant le congé annuel » : Horilla ne fixe aucun ordre entre deux types. Faut-il refuser une demande de congé annuel tant qu'il reste du reliquat, ou seulement la signaler aux RH ?
2. Plafond de report de 3 ans du reliquat : le reliquat non pris s'éteint-il à une date (laquelle), ou est-ce un simple contrôle annuel ?
3. Le reliquat suit-il le délai de demande de 15 jours (D4) et le seuil de 10 jours du Directeur exécutif (D5), comme le congé annuel ?
4. Une attribution des congés a-t-elle déjà été lancée sur la base en service ? Si oui, les soldes existants sont à remettre à zéro avant le 1er janvier 2027, par une opération à décider.
Pour : jed-architecte (mise à jour de `docs/lots/L3/plan.md`), puis jed-testeur, une fois les questions tranchées.

### 2026-12-10 — Claude Code — démarrage au 1er janvier 2027 et reliquat : tests et relecture (`lot-L3/demarrage-2027`)
Fait : le commit `4f8f4be00` du 9 décembre livre le crédit du congé annuel en fin de mois (compteur à zéro au démarrage), le type « Reliquat antérieur à 2027 », l'écran des RH `/conges/reliquats/` (pièce obligatoire, historique), le refus du congé annuel tant qu'il reste du reliquat, la migration `0002_reliquat_et_demarrage` et 27 tests (`jed_conges/tests/test_demarrage.py`) ; détail dans `docs/lots/L3/plan.md`. Relecture de jed-relecteur le 10 décembre : un point bloquant, corrigé — deux lignes de commentaire mal formées empêchaient la compilation de `jed_conges/locale/fr/LC_MESSAGES/django.po` (les écrans seraient restés en anglais après `compilemessages`).
Vérifié : `test jed_conges leave --settings=jed_config.settings --keepdb` sous PostgreSQL : 293 tests, OK, aucun ignoré (lancé avant la correction du fichier de langue, qui ne touche aucun code). `msgfmt --check-format` sur le fichier corrigé : 71 messages traduits. Relecture : cœur intact, migration réversible, aucun test assoupli, aucune donnée réelle. Non vérifié : l'écran et le menu dans un navigateur ; la base en service (aucune requête) ; `compilemessages` de Django lui-même.
Reste, relevé par la relecture et non corrigé (établi par lecture du code, non exécuté) :
- Le solde de reliquat n'est protégé que dans le formulaire unitaire de Horilla : la mise à jour en lot, le champ « Add Available Days », la suppression d'un solde et l'approbation d'une demande d'allocation le contournent. La phrase de `docs/procedures/conges.md` (« ne se modifie pas par l'écran des soldes ») est fausse pour ces chemins. Le contrôle annuel ne signale ni une baisse ni une suppression.
- Un reliquat saisi qui n'est pas multiple de 0,5 ne peut pas être soldé et bloque le congé annuel ; le serveur ne contrôle ni le pas ni un plafond.
- Une attribution lancée le dernier jour d'un mois perd le crédit de ce mois ; la docstring de la commande et l'écart 11 du plan disent le contraire.
- Pièce jointe sans contrôle de type ni de taille.
- Deux saisies simultanées pour un agent sans solde de reliquat : erreur 500.
- Historique à l'écran limité à 200 lignes, sans pagination.
- Tests manquants : accès anonyme, envoi sans pièce par l'écran, février bissextile, seuil D5 sur une demande de reliquat, saisie à 0 après un reliquat positif.
- Fusion dans `jedhr-20`, `migrate`, mise en service, paramétrage et attribution réels : sur accord exprès.
Questions, pour le chef de projet :
1. Faut-il bloquer les chemins de Horilla qui modifient ou suppriment un solde de reliquat, ou seulement les faire signaler par le contrôle ?
2. Granularité du reliquat : demi-journée, ou autre ?
3. Date de lancement des majorations d'ancienneté : lancées au 1er janvier 2027, elles donnent plus de 0 jour à un agent ancien, contre le cas 11.
4. Une demande de reliquat peut-elle porter sur des dates antérieures au 1er janvier 2027 (décembre 2026 est encore suivi hors de Horilla) ?
5. Un membre du groupe RH peut saisir son propre reliquat : faut-il un second regard ?
6. Restent ouvertes : vacataires, circuit du veuvage, composition du groupe « RH », lecture du plafond de 3 ans (voir `docs/decisions/2026-12-09-demarrage-des-conges-et-reliquat.md`).
Pour : le chef de projet (questions), puis jed-testeur et jed-dev-django pour les corrections retenues.

### 2026-12-10 — Claude Code — corrections après relecture du reliquat (`lot-L3/demarrage-2027`)
Fait : les sept points non bloquants de la relecture du 10 décembre, sur trois décisions du chef de projet du même jour (`docs/decisions/2026-12-10-reliquat-pas-piece-et-solde-signale.md`) : reliquat saisi par demi-journée (`JED_CONGES_PAS_RELIQUAT`) ; pièce PDF, JPG ou PNG de 10 Mo au plus, contrôlée sur l'extension, la taille et les premiers octets (`JED_CONGES_PIECE_EXTENSIONS`, `JED_CONGES_PIECE_TAILLE_MAX_MO`) ; chemins de Horilla qui modifient un solde de reliquat signalés par `jed_conges_controle` (reliquat supprimé après une saisie, reliquat plus bas que la dernière saisie congés pris déduits), sans être bloqués. Aussi : une attribution lancée le dernier jour d'un mois crédite ce mois ; verrou sur l'agent pour deux saisies simultanées ; historique par pages de 50 avec filtre par agent ; 17 tests ajoutés à `jed_conges/tests/test_demarrage.py` (44 au total). Procédure et plan corrigés ; 8 libellés français ajoutés.
Vérifié : `test jed_conges leave --settings=jed_config.settings --keepdb` sous PostgreSQL : 310 tests, OK. Les 17 tests ajoutés ont été lancés avant le code : 11 échouaient, 6 passaient déjà (cas déjà justes, non couverts jusque-là). `msgfmt --check-format` : 79 messages traduits. `makemigrations --check --dry-run jed_conges` : aucun changement. Non vérifié : le verrou sous une vraie concurrence ; l'écran, le filtre et la pagination dans un navigateur ; les quatre chemins de Horilla qui contournent la protection (établis par lecture du cœur).
Reste : la relecture de ces corrections par jed-relecteur est en cours au moment de ce commit ; son résultat n'est pas connu. Le contrôle déduit tous les congés pris sur le type, avant comme après la dernière saisie : une baisse plus petite que les congés pris avant cette saisie n'est pas vue. Fusion dans `jedhr-20`, `migrate`, mise en service, paramétrage et attribution réels : sur accord exprès.
Questions, pour le chef de projet : date de lancement des majorations d'ancienneté (contre le cas 11 si elles tournent au 1er janvier 2027) ; demandes de reliquat sur des dates antérieures au 1er janvier 2027 ; second regard quand un membre du groupe RH saisit son propre reliquat ; vacataires, veuvage, composition du groupe « RH », lecture du plafond de 3 ans.
Pour : jed-relecteur (relecture des corrections), puis le chef de projet.

### 2026-12-10 — Claude Code — seconde relecture et dernières corrections (`lot-L3/demarrage-2027`)
Fait : relecture par jed-relecteur des corrections du commit `9ab08d5f1` : aucun point bloquant, trois points à corriger, traités. (1) Le filtre `?agent=` de l'historique donnait une erreur 500 sur une valeur comme « ² » : corrigé, test complété. (2) et (3) Deux limites du signalement des reliquats étaient absentes ou imprécises : écrites dans la décision du 10 décembre, le plan, la procédure et la commande (hausse au plus égale aux congés pris depuis la saisie ; baisse au plus égale aux congés pris avant elle ; faux positif après une annulation). Pas `0.5` en dur retiré du formulaire.
Vérifié : le 30 décembre 2026, `test jed_conges leave --settings=jed_config.settings --keepdb` sous PostgreSQL (code Horilla 2.4.0 de la branche) : 310 tests, OK. La relecture a confirmé par lecture et calcul des dates : ni double crédit ni mois perdu pour une attribution en fin de mois ; les 8 libellés ajoutés sont identiques aux chaînes du code ; aucun test supprimé ni assoupli ; ni injection ni défaut d'échappement sur l'écran.
Reste, relevé par la relecture et non corrigé : tolérance de `au_pas` (4,5000001 accepté) ; `saisir()` appelée hors formulaire avec `nan` ou `inf` ; message trompeur pour un PDF au contenu invalide ; verrou sur l'agent plus large que nécessaire (`no_key=True` suffirait) et non testé sous concurrence ; un pas de 0,25 est accepté par le contrôle des réglages ; « 0.5 jour » avec un point décimal ; « Précédente / Suivante » peut s'afficher au masculin selon le catalogue de Horilla ; tests manquants (attribution un 31 décembre et un 28 février, contrôles des réglages, lignes d'export des deux constats). Ces dernières corrections n'ont pas été relues à leur tour.
Questions, pour le chef de projet : fréquence de `jed_conges_controle` (seul filet de la décision « signaler sans bloquer », prévu une fois par an) ; faut-il dater les congés par rapport à la saisie pour lever les deux limites ; les questions de l'entrée précédente restent ouvertes.
Pour : le chef de projet.

### 2026-12-30 — Claude Code — démarrage 2027 sur Horilla 2.5.0 et remise à zéro anticipée (`lot-L3/demarrage-2027-sur-2.5.0`)
Fait : sur accord du chef de projet (mise en service du démarrage au 1er janvier 2027, sans `lot-L3/conges-approbation`, sans majorations). Travail mis de côté le 11 décembre repris et commité sur `lot-L3/demarrage-2027` (`f0fb33a16`). Branche `lot-L3/demarrage-2027-sur-2.5.0` : `upgrade/horilla-2.5.0` puis `lot-L3/demarrage-2027`, fusion sans conflit (`a2a1ac584`). Relecture de jed-relecteur : un point bloquant propre à la 2.5.0, le bouton « Reset Now & Approve » qui crédite deux fois la même période. Décision du chef de projet : le refuser pour les types de JED (`jed_conges/correctif_coeur.py`, décision `docs/decisions/2026-12-30-remise-a-zero-anticipee.md`, tests `jed_conges/tests/test_remise_anticipee.py`).
Vérifié, sous PostgreSQL : les 9 tests ajoutés lancés avant le code (8 en échec, dont le témoin qui montre le défaut : date du prochain crédit ramenée à la fin du mois courant) ; après le code, `test jed_conges leave` : 523 tests, 11 en échec, tous dans `leave/tests/test_forecast_request.py`. Ces 11 échouent aussi sans aucun module JED (`--settings=horilla.settings`) : le test suppose que « aujourd'hui + 2 jours » tombe avant le 1er du mois suivant, faux les 30 et 31 décembre. Exception à la règle 8 constatée par le chef de projet le 30 décembre ; à rejouer le 1er janvier. Suite complète (Horilla et modules JED, avant le correctif) : 4 463 tests, 68 échecs ou erreurs ; tous échouent à l'identique sur `upgrade/horilla-2.5.0` sans la fusion, sauf `test_open_tab` (traductions non compilées dans le répertoire de travail ; vert après `compilemessages`). Causes : télémétrie et contrôle de version coupés dans `.env` (connu), données semées par les migrations du cœur (visites guidées, droits d'export) absentes de la base de test conservée par `--keepdb`, menu JED sans données de démonstration (connu), 11 tests dépendant de la date. `check` et `makemigrations --check jed_conges` sans remarque. Base en service, lecture seule : 0 solde, 0 demande, 42 jours fériés ; pour les 184 agents actifs, seul le dimanche est exclu du décompte en 2.5.0 (l'horaire vide n'a pas d'effet tant que personne n'y est rattaché).
Reste : relecture du correctif ; fusion dans `jedhr-20`, sauvegarde, `migrate`, mise en service, paramétrage et attribution réels. Après le 1er janvier : rejouer les 11 tests ; message de `jed_conges_parametrage` et ligne du plan faux en 2.5.0 sur le changement de jour de crédit (`LeaveType.save()` recale désormais les soldes existants ; sans effet tant qu'aucun solde n'existe) ; remarques mineures de la relecture (filtre `?agent=` à 10 chiffres, test du `step`, date du titre de l'entrée précédente) ; `lot-L3/conges-approbation` à reporter sur la 2.5.0 ; base de test à recréer pour les tests du cœur qui lisent des données semées par les migrations.
Questions : règle D3 (prise anticipée) — en 2.5.0, un congé annuel est accepté en comptant les crédits mensuels à venir jusqu'à sa date de fin, versés dès l'approbation ; le document parle de « jours déjà acquis ». Comportement gardé au démarrage, à confirmer par les RH.
Pour : jed-relecteur (relecture du correctif), puis le chef de projet.
