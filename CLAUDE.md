# SIRH JED sur Horilla

Système de gestion des ressources humaines de l'ONG JED (Jeunesse et Développement, Sénégal, environ 150 personnes), construit sur Horilla HR 2.4.0 (Django 5.2, licence LGPL 2.1) et étendu par des modules propres à JED, préfixés `jed_`.

Le document de lancement du 2 décembre 2026 fixe l'ordre de travail, l'équipe et les règles. Ce fichier en reprend les règles permanentes.

## Documents de référence

À lire avant toute contribution. Ils font foi en cas de doute.

| Document | Lien |
| --- | --- |
| Cahier des charges du projet SIRH sur Horilla (81 exigences, 16 lots) | https://claude.ai/artifact/XttymZ9QqhVmKz6YPpbuje |
| Cahier des charges paie et obligations sociales | https://claude.ai/artifact/NsFKsp8APbZghL2xxYaTzQ |
| Phase 1 : socle et dossier du personnel (lots L1 et L2) | https://claude.ai/artifact/4s4BhgciYPQnaHHYZE1Zhv |
| Catalogue des postes pour Horilla (72 postes, 14 départements) | https://claude.ai/artifact/5xPWVkuLTjzJyvWmugcp7v |
| Organigramme des fonctions | https://claude.ai/artifact/2qsE8SkXuLjwFwQn2bwnnb |

Une fois exportés, les deux cahiers sont dans `docs/cahier-projet.md` et `docs/cahier-paie.md`.

## Règles communes

Elles s'appliquent à tous, humains et agents, sans exception.

1. **Le cœur de Horilla reste intact.** Tout ce que JED ajoute vit dans les modules `jed_*`. Une retouche du cœur est une exception : petite, isolée dans un correctif documenté, approuvée par le chef de projet.
2. **Aucun taux dans le code.** Barèmes, plafonds, taux et échéances vivent dans des tables datées, modifiables depuis l'interface.
3. **Les tests d'abord.** Chaque règle a ses cas chiffrés, écrits avant le code et rejoués à chaque modification.
4. **Aucune donnée réelle dans le dépôt ni dans les échanges avec les agents.** Ni nom, ni salaire, ni numéro IPRES ou CSS, ni contact. Les fichiers réels restent dans un dossier hors du dépôt (par exemple `../donnees-jed/`), et les agents n'en rapportent que des totaux et des anomalies anonymes.
5. **Une règle absente se demande, elle ne s'invente pas.** Un agent qui ne trouve pas la règle s'arrête et pose la question au chef de projet.
6. **Ce qu'un agent ne décide jamais seul :** modifier le cœur de Horilla, changer une structure de données en production, supprimer ou assouplir un test qui échoue, trancher une règle de paie ou de RH.
7. **Tout est versionné.** Code, paramétrage exporté, référentiels et documentation sont dans le dépôt.
8. **Une branche par tâche, une relecture par fusion.** Aucune fusion sans tests verts et sans revue du relecteur.

Ne jamais présenter une hypothèse comme un fait, surtout en paie. Dire clairement ce qui manque, ce qui bloque et ce qui n'a pas été vérifié.

## Décisions de cadrage

- Une seule société dans Horilla : ONG JED.
- 14 départements, dont un seul département « Projets » ; les centres (CIFOP, CREPE, Radio Niayes FM, CICM et Multimédia, Ngoumsane) sont des départements.
- Projets et bailleurs sont gérés à part, pour la paie et l'analytique, pas comme des départements.
- Lien comptable : fichier d'écriture mensuel importé dans Odoo.
- La paie actuelle reste la paie officielle jusqu'à deux mois consécutifs de paie en double sans écart.

## Organisation du dépôt

| Chemin | Contenu |
| --- | --- |
| `CLAUDE.md` | Ce fichier |
| `.claude/agents/` | Définitions des dix agents `jed-*` |
| `docs/lots/<lot>/` | Fiche du lot, `plan.md`, `journal.md`, `recette.md` |
| `docs/decisions/` | Un court fichier par décision technique ou métier |
| `docs/regles/` | Règles RH et de paie écrites, avec leur source |
| `docs/procedures/` | Reprise, import, paie mensuelle, déploiement, restauration |
| `docs/guides/`, `docs/glossaire.md` | Guides utilisateurs, glossaire RH |
| `data/referentiels/` | Départements, postes, rôles, types de contrat et de congé, en CSV |
| `data/parametres/` | Tables de paie datées, en CSV |
| `scripts/reprise/` | Scripts de transformation et de contrôle |
| `jed_socle/`, `jed_paie_sn/`, `jed_declarations/`, `jed_analytique/`, `jed_documents/`, `jed_talents/` | Modules JED, chacun avec ses tests dans `tests/` |
| `tests/cas_reference/` | Salariés fictifs et résultats attendus |

Tous les autres dossiers à la racine (`base/`, `employee/`, `payroll/`, `horilla/`, `horilla_*/`, `static/`, `templates/`…) sont le cœur de Horilla.

## Branches et commits

- `2.0` suit la ligne stable de Horilla (dépôt amont : remote `upstream`). On n'y met rien de propre à JED.
- `jedhr-20` est la branche d'intégration de JED.
- Une branche par tâche, partie de `jedhr-20` : `lot-L2/organisation-import`, `lot-L4/tables-cotisations`.
- Messages de commit en français, à l'impératif : « Ajoute la table des plafonds IPRES datée ».
- Chaque demande de fusion cite le lot et la fiche, liste les tests ajoutés et dit ce qui n'est pas fait.

## Cycle d'une tâche

1. **Fiche** : le chef de projet et le documentaliste écrivent la fiche ; la personne du métier la relit.
2. **Plan** : l'architecte propose `docs/lots/<lot>/plan.md` ; le chef de projet le corrige.
3. **Tests** : le testeur écrit les tests à partir des cas de la fiche. Ils échouent.
4. **Code** : petites étapes, chacune terminée par des tests verts et un commit.
5. **Relecture** : revue du relecteur ; les points bloquants sont corrigés.
6. **Recette** : sur l'environnement de test, avec la personne du métier.
7. **Clôture** : le documentaliste met à jour fiche, procédures et décisions ; le chef de projet fusionne.

## Passation entre agents

Note laissée dans la demande de fusion ou dans `docs/lots/<lot>/journal.md` :

```markdown
### <date> — <agent> — <tâche>
Fait : ce qui est livré, fichiers principaux.
Vérifié : tests lancés et résultat.
Reste : ce qui n'est pas fait.
Questions : ce qui attend une personne, et laquelle.
Pour : l'agent ou la personne qui prend la suite.
```

## Commandes sur le poste de développement

Installation manuelle, sans conteneur : environnement Python 3.14 dans `venv/`, PostgreSQL et Redis locaux, configuration dans `.env` (jamais versionné).

```bash
./venv/bin/python manage.py check                 # contrôle de la configuration
./venv/bin/python manage.py test jed_socle        # tests d'un module
./venv/bin/python manage.py test <app> <app> ...  # la liste complète des applications Horilla est dans SMOKE_LABELS du Makefile
./venv/bin/python manage.py makemigrations jed_socle
./venv/bin/python manage.py migrate
./venv/bin/python manage.py compilemessages
./venv/bin/python manage.py collectstatic --noinput
```

- Les tests forcent l'anglais (`LANGUAGE_CODE = "en-us"` quand `test` est dans la commande) : les tests de Horilla comparent des libellés anglais.
- **Ce répertoire est celui que servent `horilla-web` (gunicorn) et `horilla-scheduler`.** Le code qui s'y trouve est exécuté au prochain redémarrage des services. Ne pas lancer `migrate` ni redémarrer les services depuis une branche de tâche sans accord du chef de projet. Après une fusion dans `jedhr-20` : `migrate`, `compilemessages`, `collectstatic --noinput`, puis `sudo systemctl restart horilla-web horilla-scheduler`.

## Brancher un module `jed_*` sur Horilla

- L'application s'ajoute à `INSTALLED_APPS` par les réglages (voir `horilla/settings/`), pas en modifiant une application du cœur.
- Liens vers les tables de Horilla par clé étrangère ou relation un-à-un depuis les modèles JED ; réactions par signaux.
- Migrations réversibles, uniquement dans le module JED.
- Libellés en français dans le fichier de langue du module (`jed_*/locale/fr/`).
