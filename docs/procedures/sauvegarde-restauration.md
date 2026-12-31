# Sauvegarde et restauration de Horilla (JED)

Lot L1, exigence TR-06. Outil : `scripts/exploitation/jed_sauvegarde.py` (Python, bibliothèque standard). Décision : `docs/decisions/2026-12-31-sauvegardes-automatiques.md`.

## Ce qui tourne

| Quand | Unité systemd | Ce qu'elle fait |
| --- | --- | --- |
| Chaque nuit à 2 h 30 | `jed-sauvegarde.timer` | Sauvegarde dans `/home/ongadmin/sauvegardes/quotidiennes/horilla-AAAAMMJJ-HHMMSS/`, copie chiffrée hors machine, suppression des sauvegardes de plus de 30 jours |
| Le 1er du mois à 4 h | `jed-restauration-essai.timer` | Restaure la dernière sauvegarde dans une base jetable, compare le nombre de lignes de chaque table, supprime la base |

Les deux minuteurs sont `Persistent` : une échéance manquée machine éteinte est rattrapée au démarrage. L'heure du serveur est UTC, qui est l'heure de Dakar.

Une sauvegarde contient : `horilla_db.dump` (pg_dump, format personnalisé), `media.tar.gz`, `env` (copie de `.env` : secrets compris, droits 600), `comptes.tsv` (lignes par table, lues dans le dump lui-même), `version.txt` (commit et branche servis), `SHA256SUMS`. Elle est écrite sous un nom provisoire, puis renommée : un dossier `horilla-…` est toujours complet. Les sauvegardes manuelles d'autres noms (`avant-…`) ne sont jamais supprimées par la rotation.

## Configuration

Fichier `/home/ongadmin/.config/jed-sauvegarde/config`, droits 600, hors du dépôt. Modèle commenté : `scripts/exploitation/jed-sauvegarde.conf.exemple`.

## Vérifier

```bash
J=/home/ongadmin/jed-horilla/scripts/exploitation/jed_sauvegarde.py
C=/home/ongadmin/.config/jed-sauvegarde/config
python3 $J --config $C etat                     # code 0 : sauvegarde de moins de 26 h, envoyée hors machine
systemctl list-timers 'jed-*'                     # prochaines échéances
journalctl -u jed-sauvegarde -u jed-restauration-essai --since -2d
```

`etat` lit `/home/ongadmin/sauvegardes/quotidiennes/etat.json` : dernière sauvegarde et dernier essai de restauration.

## Lancer à la main

```bash
python3 $J --config $C sauvegarder
python3 $J --config $C essayer-restauration                     # la plus récente
python3 $J --config $C essayer-restauration --sauvegarde DOSSIER  # une autre
```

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
3. Activer la suppression réversible des blobs (soft delete) et, si possible, une règle d'immuabilité de durée limitée : un jeton volé ne peut alors ni effacer ni écraser les copies.
4. Règle de cycle de vie : supprimer les blobs de plus de N jours (durée à fixer par le chef de projet ; 90 jours proposés).
5. Créer un jeton SAS **sur le conteneur**, droits **Création et Écriture seulement** (ni lecture, ni liste, ni suppression), HTTPS seul, expiration à un an ; noter la date d'expiration au calendrier.
6. Écrire l'adresse du conteneur avec son jeton dans un fichier du serveur, sans la faire passer par une conversation :

```bash
install -m 600 /dev/null /home/ongadmin/.config/jed-sauvegarde/azure-sas
nano /home/ongadmin/.config/jed-sauvegarde/azure-sas   # une ligne : https://<compte>.blob.core.windows.net/<conteneur>?sv=...&sig=...
```

Puis `FICHIER_SAS=/home/ongadmin/.config/jed-sauvegarde/azure-sas` dans la configuration, et une sauvegarde à la main pour vérifier : elle doit finir par « hors machine : envoyée ».

## Restaurer pour de bon

Seulement sur décision du chef de projet : tout ce qui a été saisi depuis la sauvegarde est perdu. Faire d'abord une sauvegarde de l'état présent, même abîmé.

Depuis une sauvegarde du serveur `S=/home/ongadmin/sauvegardes/quotidiennes/horilla-…` :

```bash
cd /home/ongadmin/jed-horilla
(cd $S && sha256sum -c SHA256SUMS)
sudo systemctl stop horilla-web horilla-scheduler
git switch --detach "$(awk '/^commit/{print $2}' $S/version.txt)"   # code de la date de la sauvegarde
sudo -u postgres psql -c "ALTER DATABASE horilla_db RENAME TO horilla_db_avant_restauration;"
sudo -u postgres createdb -O horilla_user horilla_db
pg_restore -d "<DATABASE_URL de .env>" --no-owner --exit-on-error $S/horilla_db.dump
mv media media.avant_restauration && tar -xzf $S/media.tar.gz
./venv/bin/python manage.py compilemessages --settings=jed_config.settings
./venv/bin/python manage.py collectstatic --noinput --settings=jed_config.settings
sudo systemctl start horilla-web horilla-scheduler
```

Depuis une copie hors machine (machine perdue) : télécharger le blob `horilla-….tar.gpg` depuis le portail, puis sur un poste qui a la clé privée :

```bash
gpg --decrypt horilla-AAAAMMJJ-HHMMSS.tar.gpg > horilla.tar && tar -xf horilla.tar
```

On obtient le même dossier, `env` compris (secrets de l'application), à reprendre sur une machine réinstallée selon la procédure d'installation.

## Limites

- Aucune alerte n'est envoyée en cas d'échec : la vérification passe par `etat` et le journal. Une alerte par courriel est à ajouter (destinataire à fixer).
- La restauration complète d'une machine perdue n'a pas été essayée ; seul l'essai mensuel (restauration de la base dans une base jetable) l'est.
- La copie hors machine dépend d'un jeton SAS qui expire ; une fois expiré, `etat` le signale par « non envoyée hors machine ».
