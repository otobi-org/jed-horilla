# Mise à jour de Horilla 2.4.0 vers 2.5.0

Compte rendu de la mise à jour faite le 11 décembre 2026 sur l'environnement de
développement et de test (rh.jed.sn). La branche `upgrade/horilla-2.5.0` n'est
fusionnée nulle part et n'est pas poussée : la décision revient au chef de projet.

## État à la fin de l'intervention

| Élément | État |
| --- | --- |
| Code servi par `horilla-web` et `horilla-scheduler` | branche `upgrade/horilla-2.5.0`, Horilla 2.5.0 |
| Base `horilla_db` | migrée en 2.5.0 (16 migrations amont) |
| Branches `jedhr-20` et `2.0` | inchangées |
| Branches de lot (L1, L2, L3) | inchangées, non reportées sur la 2.5.0 |
| Travail en cours de `lot-L3/demarrage-2027` | 7 fichiers dans `git stash` (`stash@{0}`) |
| Dépôt distant | rien de poussé |

## Version de départ

- Horilla 2.4.0 : la branche `2.0` et la base commune avec `jedhr-20` sont le tag amont `2.4.0`.
- Point de départ de la fusion : `jedhr-20`, commit `94f9d0c47`, marqué par le tag local `avant-upgrade-2.5.0`.
- Cible : tag amont `2.5.0` du 8 décembre 2026 (215 commits depuis la 2.4.0).
- Installation : source, sans conteneur. Python 3.14, PostgreSQL 18, Redis, gunicorn derrière nginx, services systemd. Réglages : `jed_config.settings`.

## Conflits et résolutions

Fusion faite dans un répertoire de travail séparé, commit `766736368`.

Un seul conflit : `horilla/locale/fr/LC_MESSAGES/django.po`, 11 blocs.

| Blocs | Cause | Résolution |
| --- | --- | --- |
| 9 | L'amont écrit « Badge ID » au lieu de « Badge Id », « badge-id », « badge id » | Libellé source de la 2.5.0, traduction JED conservée |
| 1 | « H:MM, 8:30 » devient « HH:MM, 08:30 » | Libellé de la 2.5.0, traduction JED mise au même format |
| 1 | Entrée « Custom » ajoutée par l'amont en fin de fichier | Entrée ajoutée ; les entrées obsolètes que JED avait retirées ne sont pas réintroduites |

Le fichier compile sans erreur (`msgfmt --check`).

Sans conflit :

- `horilla/settings/base.py` et `.env.dist` ont fusionné automatiquement ; les retouches de JED (langue lue dans l'environnement, anglais forcé en test) sont conservées.
- Les commentaires `xgettext` ajoutés par JED dans `payroll/` et `report/` sont intacts.
- Aucun fichier des modules `jed_*` n'a été modifié.

Points de contact vérifiés :

- `jed_conges/correctif_coeur.py` remplace deux fonctions du cœur. `LeaveRequest.multiple_approvals` est identique en 2.5.0 ; `LeaveRequestRejectAPIView` ne change que la façon de recréditer. L'amont n'a corrigé aucun des deux défauts : le correctif reste nécessaire et s'applique tel quel.
- Tous les symboles du cœur importés par les modules JED existent encore en 2.5.0.

## Migrations appliquées

Seize migrations amont, aucune migration JED. Toutes appliquées sans erreur.

| Application | Migration | Effet |
| --- | --- | --- |
| `employee` | 0010 | Matricule (Badge ID) : libellé |
| `employee` | 0011 | Téléphone et genre facultatifs |
| `employee` | 0012 | E-mail facultatif ; fin de l'unicité nom + prénom + e-mail |
| `base` | 0023 | Planning : heures, durée minimale, source |
| `base` | 0024 | Tables de la notice d'usage, réseaux autorisés, traitements de pointage |
| `base` | 0025 | Réglage « forcer le changement de mot de passe » |
| `leave` | 0013 | Champ `provided_cycle` sur les demandes de congé |
| `attendance` | 0014 | Société facultative sur le réglage général |
| `payroll` | 0017 | Société facultative sur les réglages de paie |
| `report` | 0005 | Renomme « Badge Id » dans les modèles de rapport enregistrés |
| `asset` | 0013 | Événements du matériel |
| `geofencing` | 0002 | Périmètres et lieux |
| `additional_info` | 0001 | Nouvelles tables |
| `horilla_sso` | 0001 | Nouvelles tables |
| `surveys` | 0001, 0002 | Nouvelles tables |

Contrôles avant migration, en lecture seule sur la vraie base : aucun e-mail vide ni en double, aucun téléphone, genre ou matricule vide, aucun modèle de rapport enregistré. Les migrations de données n'avaient donc aucune ligne à modifier.

Les migrations JED s'enchaînent sans conflit : une seule feuille par application dans le graphe.

Dépendances du venv servi : seuls `reportlab` (4.0.9 vers 4.4.10) et `svglib` (1.5.1 vers 2.3.1) ont changé.

Configuration : `HORILLA_TELEMETRY=0` et `HORILLA_VERSION_CHECK=0` ajoutés à `.env` avant le premier démarrage en 2.5.0.

`horilla_firma` n'était pas utilisé : aucune table, aucune migration, aucune référence dans le code JED.

## Résultats des tests

### Tests automatisés

Suite complète (applications de `SMOKE_LABELS` et modules JED) sur le code fusionné, base SQLite en mémoire, réglages `jed_config.settings_tests` : 4 418 tests, 4 390 réussis, 1 ignoré, 1 échec attendu, 26 en échec ou en erreur.

| Tests | Nombre | Cause | Vérification |
| --- | --- | --- | --- |
| `base.tests.test_telemetry` | 12 | Lancés avec les deux variables de télémétrie à 0 | Rejoués sans ces variables : 103 sur 103 réussis |
| `payroll.tests.test_pay_adjustments` | 9 | Recherche `contains` non prise en charge par SQLite | Non rejoués sur PostgreSQL |
| `geofencing … test_the_legacy_tables…` | 1 | Lit `information_schema`, absent de SQLite | Non rejoué sur PostgreSQL |
| `payroll.tests.test_batch_parallel` | 1 | Quatre fils d'exécution sur une base SQLite en mémoire | Non rejoué sur PostgreSQL |
| `horilla_views.tests.test_open_tab` | 1 | Traductions non compilées dans le répertoire de travail | Rejoué après `compilemessages` : réussi |
| `base … test_inventory_covers_every_sidebar_app` | 1 | Le menu `jed_fiches_poste` n'a pas de données de démonstration | Test déjà présent en 2.4.0 ; propre à l'ajout d'un menu JED |
| `jed_politiques … test_publier_rend_les_politiques_visibles_et_charge_la_faq` | 1 | Une réponse de FAQ contient encore « Proposition » | Échoue à l'identique sur `jedhr-20` en 2.4.0 |

Aucun de ces échecs n'a été attribué à la 2.5.0. Onze tests n'ont de sens que sur PostgreSQL et n'y ont pas été rejoués : le rôle applicatif n'a pas le droit de créer une base de test.

Modules JED seuls : 271 tests, 269 réussis, 1 ignoré, 1 échec (celui de `jed_politiques`, antérieur à la mise à jour).

### Vérifications après redémarrage

Pages chargées en tant qu'administrateur, dans une transaction annulée à la fin : aucune donnée modifiée.

| Page | Résultat |
| --- | --- |
| Page de connexion (local et https://rh.jed.sn) | 200 |
| Tableau de bord | 200 |
| Liste des employés, fiche employé | 200 |
| Profil employé | 200 (onglets chargés par l'interface) |
| Organigramme | 200 |
| Fiches de poste JED : liste, détail, postes sans fiche, onglet employé | 200 |
| Fiche de poste JED en PDF | 200, PDF valide |
| Pointage : présences, mes présences | 200 |
| Congés : demandes, mes demandes, formulaire de demande | 200 |
| Paramètres : Géofencing, Restriction IP, Traitements de pointage | 200 |
| Paramètres : serveur de courriel | 200 |
| Notice d'usage à la connexion | absente |
| Serveur de courriel (Resend, SMTP) | connexion et authentification réussies, aucun message envoyé |

Journaux de `horilla-web` et `horilla-scheduler` depuis le redémarrage : aucune erreur.

Non vérifié :

- Parcours réels dans un navigateur : connexion par mot de passe, pointage effectif, dépôt d'une demande de congé. Ils auraient modifié des données.
- Envoi d'un e-mail de test : le destinataire n'a pas été fixé.
- Indicateurs JED du tableau de bord employé : aucun code JED correspondant n'a été trouvé dans `jedhr-20`. La page du tableau de bord répond, sans plus.

## Points restant à traiter

1. **Horaire sans jours travaillés.** Le seul horaire, « Tous les Agents », n'a aucun jour renseigné, et aucun des 184 employés actifs n'y est rattaché. En 2.5.0, un employé sans horaire est considéré au travail tous les jours ; un employé rattaché à un horaire sans jours est en repos tous les jours. Les jours et heures de travail sont à fournir par le métier et à saisir avant tout rattachement.
2. **Lot L3 « démarrage 2027 » plus servi.** La branche `lot-L3/demarrage-2027` (4 commits, migration `jed_conges 0002` jamais appliquée) et ses 7 fichiers en cours ne sont pas dans la branche de mise à jour. Les écrans de congés JED de ce lot ne sont donc plus servis sur rh.jed.sn. Les branches L1, L2 et L3 sont à reporter sur la 2.5.0 après décision de fusion.
3. **Reprendre le travail en cours** : `git switch lot-L3/demarrage-2027` puis `git stash pop`.
4. **Écrans 2.5.0 en anglais.** Enquêtes, Informations complémentaires, Géofencing, Restriction IP et Traitements de pointage n'ont pas de libellés français : l'amont n'a ajouté que 12 libellés au fichier français.
5. **Test `jed_politiques` en échec**, antérieur à la mise à jour : à traiter dans son lot.
6. **Test d'inventaire du cœur** qui échoue dès qu'un module JED ajoute un menu : à décider (données de démonstration ou exclusion du test).
7. **Onze tests propres à PostgreSQL** à rejouer sur une base de test PostgreSQL.
8. **Dépendances non figées.** Une installation neuve prend Django 5.2.20, `thinc` 10.0.0, `django-ipware` 9.0.1 et une quinzaine d'autres versions plus récentes que celles du venv servi. `polib` et `chardet` sont dans le venv servi mais dans aucun fichier de dépendances.
9. **`makemigrations --check` en français** signale une migration `horilla_documents 0004` qui ne porte que sur des libellés traduits ; en anglais, rien n'est signalé. Ne pas la générer.
10. **Tâche planifiée `top_up_roster_job`**, nouvelle en 2.5.0, qui alimente le planning : son effet est à observer une fois les horaires renseignés.
11. **Sauvegardes sur la même machine que la base** : une copie hors de la VM et une sauvegarde automatique restent à mettre en place.
12. **Répertoire de travail `/home/ongadmin/jed-horilla-upgrade`** (avec son venv) : à supprimer quand il ne sert plus, par `git worktree remove`.

## Procédure de retour arrière

Sauvegardes, hors du dépôt, accès réservé à `ongadmin` :

| Dossier | Moment | Contenu |
| --- | --- | --- |
| `/home/ongadmin/sauvegardes/avant-migrate-2.5.0-20261211-103921/` | services arrêtés, juste avant `migrate` | dump, archive `media`, `.env` d'avant, liste des paquets du venv |
| `/home/ongadmin/sauvegardes/avant-upgrade-2.5.0-20261211-091613/` | début de l'intervention | dump restauré à blanc avec succès (437 tables, mêmes nombres de lignes), archive `media`, `.env` d'avant |

Le dump à restaurer est celui de 10:39 UTC. Rien n'a pu être saisi entre ce dump et la migration : les services étaient arrêtés.

```bash
cd /home/ongadmin/jed-horilla
S=/home/ongadmin/sauvegardes/avant-migrate-2.5.0-20261211-103921

# 1. Arrêter les services
sudo systemctl stop horilla-web horilla-scheduler

# 2. Revenir au code d'avant
git switch lot-L3/demarrage-2027        # branche servie avant la mise à jour
git stash pop                           # ses 7 fichiers en cours
./venv/bin/pip install reportlab==4.0.9 svglib==1.5.1

# 3. Remettre la base à partir du dump (pas de migration inverse)
sudo -u postgres psql -c "ALTER DATABASE horilla_db RENAME TO horilla_db_250;"
sudo -u postgres createdb -O <rôle applicatif> horilla_db
pg_restore -d "<DATABASE_URL de .env>" --no-owner --exit-on-error $S/horilla_db.dump

# 4. Remettre media
mv media media.250 && tar -xzf $S/media.tar.gz

# 5. Relancer
./venv/bin/python manage.py compilemessages
./venv/bin/python manage.py collectstatic --noinput
sudo systemctl start horilla-web horilla-scheduler
```

- La base migrée est renommée, pas supprimée.
- Les deux variables de télémétrie peuvent rester dans `.env` : la 2.4.0 les ignore.
- Tout ce qui aura été saisi sur rh.jed.sn après la migration sera perdu par ce retour arrière.
