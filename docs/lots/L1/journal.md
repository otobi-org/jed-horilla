# Journal du lot L1 — Socle technique

### 2026-12-31 — Claude Code — sauvegardes automatiques (`lot-L1/sauvegardes`)
Fait : sur décision du chef de projet du 30 décembre (revue du plan) : sauvegarde quotidienne à 2 h 30, 30 jours sur le serveur, copie hors machine chiffrée par clé publique vers Azure, essai de restauration mensuel. `scripts/exploitation/jed_sauvegarde.py` (bibliothèque standard de Python), unités `scripts/exploitation/systemd/`, modèle de configuration, procédure `docs/procedures/sauvegarde-restauration.md`, décision `docs/decisions/2026-12-31-sauvegardes-automatiques.md`. Pas de fiche de lot L1 : la tâche part de la revue du plan.
Vérifié : 17 tests écrits avant le code, puis 21 ajoutés après la relecture (38 au total, tous verts, aucun sauté avec `JED_TESTS_COMPLETS=1`) : rotation, envoi contre un faux serveur, chiffrement et refus d'une clé privée, mot de passe hors de la ligne de commande, état, gardes de l'essai, chemins d'échec, codes de retour, sauvegarde puis restauration de la base de test. Sur la base en service, lancé à la main : sauvegarde (489 tables) et essai de restauration sans écart. Commande de restauration réelle de la procédure essayée sur une base jetable (489 tables au rôle de l'application, soldes de congé égaux à `comptes.tsv`).
Relecture de jed-relecteur : deux points bloquants, corrigés — mot de passe de la base lisible par tous les comptes dans la ligne de commande de `pg_dump` ; résultat de l'essai de restauration effacé par la sauvegarde suivante et ignoré par `etat`. Corrigés aussi : jeton SAS jamais dans un message (adresse mal formée, `http` refusé hors machine locale), délai maximal des unités et du verrou, restes d'une sauvegarde interrompue supprimés et arrêt propre sur SIGTERM, `media` absent arrête la sauvegarde, procédure de restauration (somme de contrôle bloquante, minuteurs arrêtés, mot de passe jamais tapé, contrôles et nettoyage après), jeton réduit au droit « Création ».
Reste : copie hors machine (clé et stockage à créer par le chef de projet) ; alerte par courriel (destinataire) ; durée de conservation hors machine ; essai de restauration complète d'une machine perdue ; droit « Création » seul à confirmer sur Azure. Mineurs de la relecture laissés : l'essai ne prouve pas que le dump vient de la bonne base ; pas de `Content-MD5` à l'envoi ; droits des fichiers de configuration non contrôlés par l'outil.
Questions : destinataire de l'alerte, durée de conservation hors machine (chef de projet).
Pour : jed-relecteur (seconde passe), puis le chef de projet.

### 2026-12-31 — Claude (session principale) — sauvegardes, suite de la seconde relecture
Fait : verrou sur `etat.json` (`.etat.verrou`) ; l'essai et la sauvegarde attendent le même verrou de dossier (les deux minuteurs peuvent partir ensemble au démarrage) ; essai interrompu noté dans l'état ; dossier absent : erreur propre ; `dropdb --force` en fin d'essai ; nom de l'outil exact dans les messages ; fichiers `.etat-*` orphelins nettoyés ; tests sans mot de passe en argument ; procédure de restauration bloc par bloc, sans `set -e`, avec retour arrière et contrôle des lignes avant `migrate`.
Vérifié : 43 tests verts (JED_TESTS_COMPLETS=1, aucun sauté) ; vraie sauvegarde et essai lancés en même temps : l'essai attend, 489 tables, 0 écart ; contrôle des lignes de la procédure et commandes de retour arrière essayés (base jetable pour le retour arrière).
Reste : copie hors machine (stockage Azure, jeton, clé publique), alerte par courriel, durée de conservation hors machine.
Questions : chef de projet, voir ci-dessus.
Pour : jed-relecteur, puis fusion.

### 2026-12-31 — Claude (session principale) — sauvegardes, suite de la troisième relecture
Fait : procédure de restauration — l'étape 2 enchaîne ses commandes (`&&`) et pose `RENOMMEE=oui` ; le retour arrière ne supprime `horilla_db` que si ce renommage a eu lieu et que `horilla_db_avant_restauration` existe ; contrôle préalable des restes d'une restauration précédente ; retour arrière des fichiers dans un bloc à part ; chemins absolus. Code : la sauvegarde est datée après l'attente du verrou ; un arrêt pendant l'attente du verrou est noté (essai) ; une sauvegarde interrompue est notée ; message « en attente » quand une autre opération tient le verrou.
Vérifié : 45 tests verts (JED_TESTS_COMPLETS=1, aucun sauté). Étape 2 et retour arrière rejoués sur des bases jetables (noms substitués) dans trois cas : échec de createdb, dump abîmé, reste d'une restauration précédente ; la base témoin « en service » est intacte ou remise dans les trois cas. La sauvegarde et l'essai réels du commit précédent ont été faits sur horilla_db (lecture seule) et la base jetable jed_essai_restauration.
Reste : copie hors machine (stockage Azure, jeton, clé publique), alerte par courriel, durée de conservation hors machine.
Pour : jed-relecteur, puis fusion.

### 2026-12-31 — Claude (session principale) — sauvegardes, suite de la quatrième relecture
Fait : la relecture du commit 544815178 ne relève aucun bloquant ; ses deux points à corriger sont traités. Procédure : marques `RENOMMEE` et `MEDIA_DEPLACE` remises à zéro (bloc 0, blocs 2 et 4) et exigées par le retour arrière ; message témoin « PAS DE RESTE BASE » ; conduite à tenir si le terminal est perdu ; `compilemessages` et `collectstatic` après un retour au code d'avant. Code : une sauvegarde arrêtée pendant l'attente du verrou est notée ; le test de la date rapporte les erreurs de son fil.
Vérifié : 46 tests verts (JED_TESTS_COMPLETS=1). Blocs de la procédure rejoués sur bases et dossiers jetables : cas E (marque héritée et reste de base) et M3 (reste media et marque héritée) — le retour arrière refuse, base et media « en service » intacts ; cas M1 (étape 4 puis retour) — media d'avant remis.
Reste : copie hors machine (stockage Azure, jeton, clé publique), alerte par courriel, durée de conservation hors machine.

### 2026-12-31 — Claude (session principale) — sauvegardes, mise en service
Fait : fusion de lot-L1/sauvegardes dans jedhr-20 (ffb60309d), sans redémarrage de Horilla (scripts et documents seulement). Unités copiées dans /etc/systemd/system, minuteurs activés : jed-sauvegarde.timer (chaque nuit à 2 h 30, heure de la machine UTC = heure de Dakar), jed-restauration-essai.timer (le 1er du mois à 4 h).
Vérifié : 46 tests verts après fusion ; `systemctl list-timers 'jed-*'` montre les deux minuteurs ; premier essai lancé par systemd : succès, 489 tables, 0 écart. `etat` signale seulement « dernière sauvegarde non envoyée hors machine ».
Reste : copie hors machine (stockage Azure, jeton SAS, clé publique GPG) ; alerte par courriel (destinataire) ; durée de conservation hors machine (90 jours proposés). jedhr-20 n'est pas poussé (dépôt public, décision en attente).
Questions : chef de projet.

### 2026-12-31 — Claude (session principale) — sauvegardes, approbation
Fait : le chef de projet approuve les commits du lot, y compris les dernières corrections (69b552482) fusionnées sans cinquième relecture : exception à la règle 8 approuvée.
Reste : pas de poussée vers origin tant que la décision sur le dépôt public n'est pas prise.
