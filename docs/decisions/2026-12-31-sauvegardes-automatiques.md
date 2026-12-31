# Sauvegardes automatiques et essai de restauration

31 décembre 2026. Lot L1, exigence TR-06. Décisions du chef de projet, données à Claude Code le 30 décembre 2026 en réponse à la revue du plan (`docs/revue-plan-2026-12-30.md`, point « Sauvegardes ») et consignées ici.

## Constat

Revue du plan du 30 décembre 2026 : aucune sauvegarde automatique ; seulement des dumps faits à la main, sur la même machine que la base. Depuis le 1er janvier 2027, la base porte les congés réels.

## Décisions

- Sauvegarde chaque nuit à 2 h 30 ; 30 jours gardés sur le serveur.
- Copie hors machine dans un compte de stockage Azure distinct, par un jeton SAS limité à la création (voir la procédure).
- Copie hors machine chiffrée avec une clé publique GPG ; la clé privée est conservée hors du serveur.
- Essai de restauration automatique chaque mois (critère de bascule : « sauvegarde restaurée avec succès dans le mois » ; le cahier demande au moins un essai par trimestre).

## Choix techniques

- `scripts/exploitation/jed_sauvegarde.py`, bibliothèque standard de Python seulement : l'outil ne dépend ni du venv de l'application ni d'un outil Azure à installer (l'envoi est un PUT HTTPS).
- Le module `horilla_backup` du cœur n'est pas utilisé (lecture du code de la 2.5.0) : sa sauvegarde locale planifiée est en commentaire, donc inactive ; sa copie vers Google Drive tourne dans les processus de l'application (une copie par processus gunicorn, d'après le commentaire de `horilla_backup/scheduler.py`) ; il ne chiffre pas et n'écrit pas dans Azure.
- Le nombre de lignes par table est lu dans le dump lui-même (même instantané que la sauvegarde), et l'essai de restauration le compare à la base restaurée.
- `.env` est sauvegardé, secrets compris : il porte la clé secrète de l'application, l'accès à la base, le serveur de courriel et les réglages de JED ; sans lui, il faut tout recréer sur une machine réinstallée. Sur le serveur il garde les droits 600 ; hors machine il est chiffré.

- Le mot de passe de la base passe par un fichier `.pgpass` temporaire (600), jamais par la ligne de commande (relecture du 31 décembre : un argument est lisible par tous les comptes de la machine).
- `etat` échoue si la dernière sauvegarde a plus de 26 heures, n'est pas partie hors machine, si une tentative a échoué depuis, ou si l'essai de restauration a échoué ou a plus de 35 jours. La rotation garde la dernière sauvegarde dont l'essai a réussi.

## Ce qui reste

- Créer le compte de stockage, le conteneur, le jeton SAS et la paire de clés (procédure `docs/procedures/sauvegarde-restauration.md`).
- Alerte par courriel en cas d'échec : destinataire à fixer.
- Durée de conservation hors machine (90 jours proposés) et immuabilité du conteneur.
- Essai de restauration complète d'une machine perdue, au moins une fois.
