# Sauvegarde et restauration de Horilla (JED)

Lot L1, exigence TR-06. Outil : `scripts/exploitation/jed_sauvegarde.py` (Python, bibliothèque standard). Décision : `docs/decisions/2026-12-31-sauvegardes-automatiques.md`.

## Ce qui tourne

| Quand | Unité systemd | Ce qu'elle fait |
| --- | --- | --- |
| Chaque nuit à 2 h 30 | `jed-sauvegarde.timer` | Sauvegarde dans `/home/ongadmin/sauvegardes/quotidiennes/horilla-AAAAMMJJ-HHMMSS/`, copie chiffrée hors machine, suppression des sauvegardes de plus de 30 jours |
| Le 1er du mois à 4 h | `jed-restauration-essai.timer` | Restaure la dernière sauvegarde dans une base jetable, compare le nombre de lignes de chaque table, supprime la base |

Les minuteurs sont `Persistent` : une échéance manquée machine éteinte est rattrapée au démarrage. Chaque unité est arrêtée au bout de 3 heures ; `pg_dump` abandonne s'il attend un verrou plus de 30 minutes (`ATTENTE_VERROU`). L'heure du serveur est UTC, qui est l'heure de Dakar.

Une sauvegarde contient : `horilla_db.dump` (pg_dump, format personnalisé), `media.tar.gz`, `env` (copie de `.env` : secrets compris), `comptes.tsv` (lignes par table, lues dans le dump lui-même), `version.txt` (commit, branche, nombre de fichiers modifiés non validés dans le répertoire servi), `SHA256SUMS`. Dossier en 700, fichiers en 600.

- Une sauvegarde est écrite sous un nom provisoire puis renommée : un dossier `horilla-…` est toujours complet. Les restes d'une sauvegarde interrompue sont supprimés au passage suivant.
- La rotation ne supprime jamais la sauvegarde la plus récente, ni la dernière dont l'essai de restauration a réussi, ni les sauvegardes manuelles d'autres noms (`avant-…`).
- Le mot de passe de la base ne passe jamais par la ligne de commande (visible de tous les comptes de la machine) : il est donné aux outils de PostgreSQL par un fichier `.pgpass` temporaire, en 600.
- L'essai de restauration utilise `sudo -n -u postgres` pour créer et supprimer la base jetable : l'utilisateur `ongadmin` doit garder ce droit.

## Configuration

Fichier `/home/ongadmin/.config/jed-sauvegarde/config`, droits 600, hors du dépôt. Modèle commenté : `scripts/exploitation/jed-sauvegarde.conf.exemple`.

```bash
install -d -m 700 /home/ongadmin/.config/jed-sauvegarde
install -m 600 /home/ongadmin/jed-horilla/scripts/exploitation/jed-sauvegarde.conf.exemple /home/ongadmin/.config/jed-sauvegarde/config
```

## Installer ou mettre à jour les unités

```bash
sudo cp /home/ongadmin/jed-horilla/scripts/exploitation/systemd/jed-*.service /home/ongadmin/jed-horilla/scripts/exploitation/systemd/jed-*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now jed-sauvegarde.timer jed-restauration-essai.timer
```

À la première installation, lancer un essai de restauration à la main (`sudo systemctl start jed-restauration-essai.service`) : sans essai, `etat` répond 1 jusqu'au 1er du mois suivant.

## Vérifier

```bash
J=/home/ongadmin/jed-horilla/scripts/exploitation/jed_sauvegarde.py
C=/home/ongadmin/.config/jed-sauvegarde/config
python3 $J --config $C etat
systemctl list-timers 'jed-*'
journalctl -u jed-sauvegarde -u jed-restauration-essai --since -35d
```

`etat` lit `/home/ongadmin/sauvegardes/quotidiennes/etat.json` et répond par le code 0 seulement si : la dernière sauvegarde a moins de 26 heures et a été envoyée hors machine ; aucune tentative n'a échoué depuis ; le dernier essai de restauration a réussi il y a moins de 35 jours. Sinon il liste les problèmes, puis le contenu de l'état.

## Lancer à la main

```bash
python3 $J --config $C sauvegarder
python3 $J --config $C essayer-restauration                     # la plus récente
python3 $J --config $C essayer-restauration --sauvegarde DOSSIER  # une autre
```

Code de retour 1 en cas d'échec ou d'écart ; l'échec est aussi noté dans l'état.

## Mettre en place la copie hors machine (une fois)

### 1. Clé de chiffrement

Le serveur chiffre avec une clé publique ; la clé privée, seule capable de déchiffrer, n'est pas sur le serveur. **Sans la clé privée, les copies hors machine sont illisibles, y compris pour JED.** La garder en deux endroits sûrs (gestionnaire de mots de passe de la direction, et une clé USB au coffre).

Créer la paire de clés de préférence sur un poste de confiance (pas sur le serveur) :

```bash
gpg --quick-gen-key "Sauvegardes SIRH JED" default default never   # une phrase secrète est demandée
gpg --armor --export "Sauvegardes SIRH JED" > cle-publique-sauvegardes.asc
gpg --armor --export-secret-keys "Sauvegardes SIRH JED" > cle-privee-sauvegardes.asc   # à mettre en lieu sûr
```

Copier `cle-publique-sauvegardes.asc` sur le serveur, mettre `GNUPGHOME=/home/ongadmin/.config/jed-sauvegarde/gnupg` dans la configuration, puis :

```bash
python3 $J --config $C importer-cle --cle cle-publique-sauvegardes.asc
```

La commande refuse une clé privée et affiche l'empreinte : la reporter dans `GPG_DESTINATAIRE`.

### 2. Stockage Azure

Dans le portail Azure :

1. Créer un compte de stockage dans un autre groupe de ressources que la machine, si possible dans une autre région ; redondance LRS suffisante ; accès public aux blobs désactivé.
2. Créer un conteneur privé, par exemple `sauvegardes-horilla`.
3. Activer la suppression réversible des blobs (soft delete) et, si possible, une règle d'immuabilité de durée limitée. Tant que ces protections ne sont pas actives, un jeton volé peut nuire aux copies.
4. Règle de cycle de vie : supprimer les blobs de plus de N jours (durée à fixer par le chef de projet ; 90 jours proposés).
5. Créer un jeton SAS **sur le conteneur**, avec le seul droit **Création** (pas Écriture, qui permettrait d'écraser une copie existante ; ni lecture, ni liste, ni suppression), HTTPS seul, expiration à un an ; noter la date d'expiration au calendrier. Le droit Création seul n'a pas encore été essayé sur Azure : si le premier envoi est refusé (code 403), ajouter Écriture et le noter dans la décision.
6. Écrire l'adresse du conteneur avec son jeton dans un fichier du serveur, sans la faire passer par une conversation :

```bash
install -m 600 /dev/null /home/ongadmin/.config/jed-sauvegarde/azure-sas
nano /home/ongadmin/.config/jed-sauvegarde/azure-sas   # une ligne : https://<compte>.blob.core.windows.net/<conteneur>?sv=...&sig=...
```

Puis `FICHIER_SAS=/home/ongadmin/.config/jed-sauvegarde/azure-sas` dans la configuration, et une sauvegarde à la main : elle doit finir par « hors machine : envoyée ». Vérifier dans le portail que le blob est arrivé.

## Restaurer pour de bon

Seulement sur décision du chef de projet : tout ce qui a été saisi depuis la sauvegarde est perdu. Faire d'abord une sauvegarde de l'état présent, même abîmé (`sauvegarder` à la main).

Le chef de projet tranche aussi le code à servir : **le code d'aujourd'hui** (cas normal : on garde `jedhr-20` et on lance `migrate`, qui applique les migrations postérieures à la sauvegarde) ou **le code de la date de la sauvegarde** (si le code d'aujourd'hui est en cause ; commit dans `version.txt`, puis retour à `jedhr-20` plus tard, avec `migrate`). Si `version.txt` indique des fichiers modifiés non validés, le code servi ce jour-là n'est pas exactement ce commit.

Depuis une sauvegarde du serveur, **bloc par bloc**, tous dans le même terminal (les blocs utilisent les variables du bloc 0) : coller un bloc, lire sa sortie, ne passer au suivant que si son message témoin s'affiche. Ne pas utiliser `set -e` dans un terminal : à la première erreur, il ferme la session.

```bash
# 0. Variables et vérification des fichiers. Les trois messages témoins doivent s'afficher ; sinon, s'arrêter.
unset RENOMMEE MEDIA_DEPLACE   # marques laissées par une restauration précédente dans ce terminal
J=/home/ongadmin/jed-horilla/scripts/exploitation/jed_sauvegarde.py
C=/home/ongadmin/.config/jed-sauvegarde/config
S=/home/ongadmin/sauvegardes/quotidiennes/horilla-AAAAMMJJ-HHMMSS
H=/home/ongadmin/jed-horilla
cd $H
(cd $S && sha256sum -c SHA256SUMS) && echo "FICHIERS OK"
# Aucun reste d'une restauration précédente : sinon, le chef de projet décide d'abord de son sort.
test "$(sudo -u postgres psql -XAt -c "select count(*) from pg_database where datname = 'horilla_db_avant_restauration'")" = 0 \
  && echo "PAS DE RESTE BASE"
test ! -e $H/media.avant_restauration && echo "PAS DE RESTE MEDIA"
```

```bash
# 1. Tout arrêter : minuteurs, sauvegarde ou essai en cours, application.
#    (Sinon une sauvegarde pourrait prendre une base à moitié restaurée.)
sudo systemctl stop jed-sauvegarde.timer jed-restauration-essai.timer \
  jed-sauvegarde.service jed-restauration-essai.service horilla-web horilla-scheduler
```

```bash
# 2. Base : l'ancienne est renommée, pas supprimée. Chaque commande ne part que si la précédente a réussi.
unset RENOMMEE
sudo -u postgres psql -v ON_ERROR_STOP=1 -c "ALTER DATABASE horilla_db RENAME TO horilla_db_avant_restauration;" \
  && RENOMMEE=oui && echo "BASE RENOMMÉE" \
  && sudo -u postgres createdb -O horilla_user horilla_db \
  && sudo -u postgres pg_restore --dbname horilla_db --role horilla_user --no-owner --exit-on-error < $S/horilla_db.dump \
  && echo "BASE RESTAURÉE"
```

Si `BASE RESTAURÉE` ne s'affiche pas, ne pas continuer. Si `BASE RENOMMÉE` ne s'est pas affiché non plus, la base en service n'a pas été touchée : relancer les services (dernière ligne du bloc 5) et prévenir le chef de projet. Sinon, voir « En cas d'échec » plus bas.

```bash
# 3. Contrôle des lignes, avant migrate : quelques tables comparées à comptes.tsv.
for t in public.employee_employee public.leave_availableleave public.django_migrations; do
  printf '%s attendu %s trouvé %s\n' "$t" "$(grep -P "^$t\t" $S/comptes.tsv | cut -f2)" \
    "$(sudo -u postgres psql -XAt -d horilla_db -c "select count(*) from $t")"
done
```

```bash
# 4. Fichiers déposés.
unset MEDIA_DEPLACE
test ! -e $H/media.avant_restauration && mv $H/media $H/media.avant_restauration && MEDIA_DEPLACE=oui \
  && tar -xzf $S/media.tar.gz -C $H && echo "MEDIA RESTAURÉ"
```

```bash
# 5. Code (voir plus haut), puis :
cd $H
./venv/bin/python manage.py migrate --settings=jed_config.settings
./venv/bin/python manage.py compilemessages --settings=jed_config.settings
./venv/bin/python manage.py collectstatic --noinput --settings=jed_config.settings
sudo systemctl start horilla-web horilla-scheduler jed-sauvegarde.timer jed-restauration-essai.timer
```

Le restaurateur passe par le compte `postgres` (`--role horilla_user` : les objets appartiennent au rôle de l'application) : aucun mot de passe à taper ni à laisser dans l'historique. Le dump est lu par l'entrée standard (`<`) : le compte `postgres` ne peut pas lire le fichier lui-même (droits 600). Les étapes 0 à 2 ont été essayées le 31 décembre 2026 sur une base jetable. Les noms `horilla_db` et `horilla_user` sont ceux de `DATABASE_URL` dans `.env` le 31 décembre 2026 ; les vérifier avant de commencer.

### En cas d'échec : revenir à l'état d'avant

**Base** (l'étape 2 a affiché `BASE RENOMMÉE` mais pas `BASE RESTAURÉE`, ou l'étape 5 a échoué) : la base en cours de restauration n'est supprimée que si le renommage de l'étape 2 a eu lieu dans ce terminal (`RENOMMEE=oui`) et que l'ancienne base existe bien.

```bash
test "$RENOMMEE" = oui \
  && test "$(sudo -u postgres psql -XAt -c "select count(*) from pg_database where datname = 'horilla_db_avant_restauration'")" = 1 \
  && sudo -u postgres dropdb --if-exists --force horilla_db \
  && sudo -u postgres psql -v ON_ERROR_STOP=1 -c "ALTER DATABASE horilla_db_avant_restauration RENAME TO horilla_db;" \
  && echo "BASE D'AVANT REMISE"
```

**Fichiers** (l'étape 4 a échoué, ou l'étape 5) : les fichiers actuels ne sont remplacés que si l'étape 4 a déplacé `media` dans ce terminal (`MEDIA_DEPLACE=oui`).

```bash
test "$MEDIA_DEPLACE" = oui && test -d $H/media.avant_restauration && rm -rf $H/media && mv $H/media.avant_restauration $H/media && echo "MEDIA D'AVANT REMIS"
```

Puis, si le code a été changé à l'étape 5, revenir au code d'avant et refaire `compilemessages` et `collectstatic --noinput` (commandes de l'étape 5, sans `migrate`). Relancer :

```bash
sudo systemctl start horilla-web horilla-scheduler jed-sauvegarde.timer jed-restauration-essai.timer
```

Puis noter l'erreur et prévenir le chef de projet avant tout nouvel essai.

Si le terminal a été perdu après `BASE RENOMMÉE` ou après le déplacement de `media`, les commandes ci-dessus refusent de s'exécuter dans un nouveau terminal : c'est voulu. Ne pas poser `RENOMMEE=oui` ou `MEDIA_DEPLACE=oui` à la main sans le chef de projet. Vérifier d'abord quelles bases existent (`sudo -u postgres psql -XAt -c "select datname from pg_database"`) et le contenu de `media` et de `media.avant_restauration`.

Contrôles après restauration :

- page de connexion en 200, connexion d'un compte, une fiche employé et une liste de congés ouvertes ;
- `python3 $J --config $C sauvegarder` puis `python3 $J --config $C etat`.

Quand tout est vérifié, et sur accord du chef de projet : supprimer `horilla_db_avant_restauration` (`sudo -u postgres dropdb horilla_db_avant_restauration`) et `media.avant_restauration`.

Depuis une copie hors machine (machine perdue) : télécharger le blob `horilla-….tar.gpg` depuis le portail, puis sur un poste qui a la clé privée :

```bash
gpg --decrypt horilla-AAAAMMJJ-HHMMSS.tar.gpg > horilla.tar && tar -xf horilla.tar
(cd horilla-AAAAMMJJ-HHMMSS && sha256sum -c SHA256SUMS)
```

On obtient le même dossier, `env` compris (secrets de l'application), à reprendre sur une machine réinstallée selon la procédure d'installation, puis les étapes ci-dessus.

## Limites

- Aucune alerte n'est envoyée en cas d'échec : la vérification passe par `etat` et le journal. Une alerte par courriel est à ajouter (destinataire à fixer).
- L'essai de restauration prouve que le dump se restaure et redonne les lignes qu'il contient ; il ne prouve pas que le dump vient de la bonne base. Le contrôle humain d'`etat` (nombre de lignes, taille du dump) reste utile.
- La restauration complète d'une machine perdue n'a pas été essayée ; seul l'essai mensuel (base jetable) l'est.
- La copie hors machine dépend d'un jeton SAS qui expire. Une fois expiré, `etat` le signale par « dernière tentative en échec », puis « dernière sauvegarde trop ancienne » après 26 heures. Tant que l'envoi échoue, la rotation est suspendue : le disque se remplit jusqu'à ce que le jeton soit renouvelé.
