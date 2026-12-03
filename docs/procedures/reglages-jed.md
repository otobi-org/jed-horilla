# Mettre en service les réglages JED (`jed_config.settings`)

Les applications JED sont ajoutées à Horilla par `jed_config/settings.py`, sans modifier le cœur. Horilla utilise ce module dès que la variable d'environnement `DJANGO_SETTINGS_MODULE` vaut `jed_config.settings` : `manage.py`, `horilla/wsgi.py` et `horilla/asgi.py` ne posent `horilla.settings` que par défaut.

État au 3 décembre 2026 : procédure appliquée sur le serveur (variable posée dans `.env`).

## Sur le poste de développement

```bash
export DJANGO_SETTINGS_MODULE=jed_config.settings
./venv/bin/python manage.py check
```

Pour une seule commande : `./venv/bin/python manage.py <commande> --settings=jed_config.settings`.

Dépendances : `./venv/bin/pip install -r jed_config/requirements.txt` (celles de Horilla, plus `Markdown`).

## Tests

```bash
# Rapide, sur SQLite en mémoire (environ 5 minutes, dont les migrations de Horilla)
./venv/bin/python manage.py test jed_fiches_poste --settings=jed_config.settings_tests

# Sur PostgreSQL, comme la base en service
./venv/bin/python manage.py test jed_fiches_poste --settings=jed_config.settings --keepdb
```

Le rôle PostgreSQL de l'application n'a pas le droit de créer une base. Avant le premier passage sur PostgreSQL, un administrateur crée la base de test vide (remplacer `<base>` et `<role>` par les valeurs de `.env`) :

```bash
sudo -u postgres createdb -O <role> test_<base>
```

## Sur le serveur (services systemd)

À faire par le chef de projet ou l'agent jed-devops, après fusion dans `jedhr-20`.

1. Changer la variable dans `.env`, que les deux services lisent par `EnvironmentFile` :

   ```ini
   DJANGO_SETTINGS_MODULE=jed_config.settings
   ```

   Un complément d'unité (`systemctl edit` avec `Environment=`) ne suffit pas : systemd applique `EnvironmentFile` après `Environment=`, et la valeur de `.env` l'emporterait.

2. Installer les dépendances : `./venv/bin/pip install -r jed_config/requirements.txt`.
3. Appliquer, avec la variable posée dans le terminal :

   ```bash
   export DJANGO_SETTINGS_MODULE=jed_config.settings
   ./venv/bin/python manage.py migrate
   ./venv/bin/python manage.py compilemessages
   ./venv/bin/python manage.py collectstatic --noinput
   sudo systemctl restart horilla-web horilla-scheduler
   ```

4. Contrôler : le menu « Fiches de poste » apparaît pour un membre du groupe « RH ».

## Avec Docker

L'installation de JED n'utilise pas de conteneur. Si elle en utilise un jour, passer la variable au conteneur, par exemple dans un fichier `docker-compose.override.yml` (non versionné dans le cœur) :

```yaml
services:
  server:
    environment:
      DJANGO_SETTINGS_MODULE: jed_config.settings
```

Le nom du service (`server` ici) est à vérifier dans le `docker-compose.yaml` de Horilla : il n'a pas été testé.

## Groupes « RH » et « Responsable RH »

Après chaque `migrate`, `jed_fiches_poste` crée les deux groupes s'ils n'existent pas et leur redonne leurs droits sur les fiches (un droit retiré à la main revient donc au `migrate` suivant). Horilla donne les groupes **par société** : on place une personne dans un groupe depuis sa fiche employé, onglet « Groupes et permissions », pour la société ONG JED. Ajouter un utilisateur à un groupe par l'administration Django seule ne suffit pas.

## Import initial des fiches de poste

```bash
./venv/bin/python manage.py jed_fiches_poste_import --source data/referentiels/fiches-de-poste-horilla.md --dry-run
./venv/bin/python manage.py jed_fiches_poste_import --source data/referentiels/fiches-de-poste-horilla.md
```

L'essai à blanc n'écrit rien. L'import réel se fait après accord du chef de projet.

## Import des politiques, des types de sanction et de la FAQ

```bash
./venv/bin/python manage.py jed_politiques_import --source data/referentiels/ethique-discipline-horilla.md --dry-run
./venv/bin/python manage.py jed_politiques_import --source data/referentiels/ethique-discipline-horilla.md
```

Tant que le document n'est pas validé, les politiques sont chargées sans « visible par tous » et la FAQ n'est pas chargée. Après validation par le Directeur exécutif et le responsable RH, ajouter `--publier`. Les pièces jointes se chargent à la main dans Horilla, **après** validation : une pièce jointe se lit par tout utilisateur connecté, que la politique soit publiée ou non. L'API de Horilla montre aussi le texte des politiques non publiées à tout utilisateur connecté. Les règles et les limites sont dans `docs/lots/L2/plan-politiques-discipline.md`.
