# Fiches de poste rattachées aux postes dans Horilla

3 décembre 2026. Instructions pour l'équipe de développement (Claude Code et agents). Ce document décrit une application JED à ajouter à Horilla et contient le texte complet des 28 fiches de poste existantes, à charger à son installation. Il ne contient aucune donnée personnelle : il peut être versé dans le dépôt, dans `data/referentiels/fiches-de-poste-horilla.md`.

Il remplace la version du même jour qui chargeait les fiches comme offres d'emploi du module Recrutement : cette piste est abandonnée.

## 1. Objet et décision

JED veut un endroit unique où, pour chaque poste, on trouve la mission, les tâches, les compétences et le profil attendus. Cette fiche sert à :

- informer chaque agent de ce qu'on attend de lui, sur son profil ;
- identifier ou proposer une personne pour un poste ;
- créer une offre d'emploi quand JED recrute ;
- en phase 2, fonder l'évaluation : les tâches de la fiche serviront de base aux objectifs du module Performance.

Décision : créer une application Django JED, `jed_fiches_poste`, qui ajoute à Horilla une **fiche de poste** rattachée aux postes (`JobPosition`). Le cœur d'Horilla n'est pas modifié : l'application s'y branche par ses propres modèles, vues, gabarits et points d'extension.

Le module Recrutement et le module Performance ne servent pas de référentiel : une offre d'emploi n'est liée qu'à un recrutement, et un objectif de performance qu'à un employé et une période.

## 2. Avant d'écrire du code

Lire le code d'Horilla 2.4.0 et rendre compte avant de coder :

1. Le modèle `JobPosition` (`base/models.py`) : champs, lien au département et à la société, et la page qui l'affiche.
2. Les points d'extension de la fiche employé : comment ajouter un onglet ou un bloc sans modifier les gabarits d'Horilla (gabarits surchargés, onglets déclarés, signaux, etc.).
3. Le modèle des offres d'emploi (`recruitment/models.py`) : champs obligatoires, publication, étapes créées automatiquement. Il sert au bouton « Créer une offre » (section 4).
4. Le module Performance (`pms`) : modèles d'objectifs et de résultats clés, pour préparer la phase 2. Rien n'est développé dans ce lot.
5. Le système de droits d'Horilla (permissions Django, groupes, décorateurs utilisés par les vues) et le mécanisme d'historique s'il existe (`django-simple-history` ou équivalent).
6. Les conventions JED du dépôt (`CLAUDE.md`, autres applications JED) : nommage, traductions, tests.

## 3. Modèle de données

**FichePoste**

| Champ | Type | Remarque |
| --- | --- | --- |
| reference | texte court, unique | `FP-01`, `FP-02`… ; attribuée automatiquement aux nouvelles fiches |
| intitule | texte court (100) | Intitulé du poste, sans le nom de l'entité |
| mission | texte riche | |
| taches | texte riche | Liste des tâches principales |
| competences | texte riche | Compétences nécessaires |
| profil | texte riche | Formation, expérience, permis, langues |
| conditions | texte riche | Lieu, nature du contrat, obligations, indicateurs, moyens mis à disposition |
| horaires | texte court | Tels que la fiche les indique |
| categorie | texte court | Catégorie de la convention collective (9A, 7B, 6e, 3e…) |
| rattachement_texte | texte court | Supérieur indiqué par la fiche, tel quel |
| fiche_superieure | lien vers FichePoste, facultatif | Poste supérieur dans l'organigramme des postes |
| contenu_integral | texte riche | Texte complet de la fiche, tel qu'importé ; référence en cas de doute sur le découpage |
| fichier_source | fichier, facultatif | Version Word ou PDF signée, si les RH la joignent |
| statut | choix | `brouillon`, `validee`, `archivee` |
| version | entier | 1 à la création, +1 à chaque nouvelle validation |
| validee_par, date_validation | utilisateur, date | Remplis à la validation |
| societe | lien vers Company | ONG JED |
| cree_le, modifie_le, modifie_par | | |

**Rattachement aux postes** : une table de liaison `FichePoste` ↔ `JobPosition`. Un même intitulé existe dans plusieurs départements (Gardien dans cinq départements, par exemple) : une fiche peut donc être rattachée à plusieurs postes. Règle : un poste a **au plus une fiche non archivée**. La contrainte est vérifiée en base et dans le formulaire.

**Historique** : toute modification d'une fiche validée est tracée (qui, quand, quoi). Utiliser le mécanisme d'historique d'Horilla s'il existe ; sinon, la modification d'une fiche validée crée une nouvelle version en brouillon, et la version validée précédente est archivée à la validation de la nouvelle.

Les libellés des champs et des écrans passent par les fichiers de traduction de l'application, pas par des chaînes en dur.

## 4. Écrans et fonctions

| Écran ou fonction | Contenu | Qui |
| --- | --- | --- |
| Liste des fiches | Référence, intitulé, statut, version, nombre de postes rattachés, nombre d'agents concernés. Filtres : statut, département, recherche | RH |
| Postes sans fiche | Liste des postes Horilla qui n'ont aucune fiche non archivée, avec le nombre d'agents | RH |
| Détail d'une fiche | Toutes les rubriques, postes rattachés, agents qui occupent ces postes, historique | RH ; responsables pour les postes de leur équipe |
| Créer, modifier, dupliquer | Formulaire de la fiche et choix des postes rattachés. « Dupliquer » crée un brouillon à partir d'une fiche proche, pour les postes sans fiche | RH |
| Valider, archiver | Passe le statut à « validée » (renseigne validée par, date, version) ou à « archivée » | RH (responsable RH) |
| Onglet « Fiche de poste » sur la page du poste | La fiche rattachée, en lecture | Tous ceux qui voient le poste |
| Bloc « Ma fiche de poste » sur la fiche employé | La fiche rattachée au poste de l'agent, en lecture ; « aucune fiche » sinon | L'agent, son responsable, les RH |
| Créer une offre d'emploi | Bouton sur une fiche validée : crée une offre du module Recrutement, **non publiée**, avec le titre, une description reprenant mission, tâches, compétences et profil, et les postes rattachés. Les RH la complètent puis la publient | RH |
| Exporter | Fiche en PDF, pour signature ou affichage | RH, agent pour sa propre fiche |

Droits : définir des permissions propres à l'application (voir, ajouter, modifier, valider) et les donner au groupe RH. Un agent ne voit que la fiche de son propre poste ; un responsable, celles des postes de son équipe.

## 5. Import initial des 28 fiches

Commande :

```
python manage.py jed_fiches_poste_import --source data/referentiels/fiches-de-poste-horilla.md --dry-run
python manage.py jed_fiches_poste_import --source data/referentiels/fiches-de-poste-horilla.md
```

Règles :

- **Source** : ce document. Le manifeste (section 8) donne la référence, l'intitulé, les postes à rattacher, le supérieur, la catégorie et les horaires. Le texte de chaque fiche (section 9) commence par une ligne `### FP-xx | Intitulé` et va jusqu'au titre `### FP-` suivant ou jusqu'à la section 10.
- **Contenu intégral** : le texte de la section 9, converti de Markdown en HTML, va dans `contenu_integral`.
- **Découpage** : la commande répartit aussi le texte entre `mission`, `taches`, `competences`, `profil` et `conditions`, d'après les intertitres en gras (« Mission », « Mission principale », « Missions », « Principales tâches », « Tâches principales », « Responsabilités et principales tâches », « Attributions et responsabilités », « Compétences nécessaires », « Profil et compétences requises », « Compétences requises pour le poste », « Indicateurs de performance et livrables », « Moyens mis à disposition », etc.). Ce qui n'est pas reconnu reste dans `contenu_integral` seulement. Le rapport indique, pour chaque fiche, les rubriques remplies et celles restées vides, pour que les RH complètent.
- **Statut** : `brouillon`, version 1. Aucune fiche n'est validée par l'import.
- **Postes** : rattacher les postes du manifeste, retrouvés par le couple (département, intitulé harmonisé). Un poste introuvable est signalé, jamais créé. FP-25 à FP-28 n'ont pas de poste : ce sont des postes absents du catalogue, chargés sans rattachement.
- **Fiche supérieure** : laisser vide à l'import ; les RH la renseignent à la validation. Le supérieur indiqué par la fiche va dans `rattachement_texte`.
- **Rejouable** : la fiche est retrouvée par sa référence. Relancer la commande met à jour une fiche encore en brouillon ; une fiche validée n'est jamais modifiée par l'import (signalée dans le rapport).
- **Contrôle de cohérence** : la commande échoue si une référence du manifeste n'a pas de texte en section 9, ou l'inverse.
- **Texte** : repris des fiches d'origine ; seules les coupures de mots dues à l'extraction ont été corrigées, et les en-têtes administratifs et données nominatives retirés. La commande ne réécrit pas le texte.

Le rapport final donne le nombre de fiches créées, mises à jour, ignorées (déjà validées) et en erreur, et la liste des postes Horilla restés sans fiche.

## 6. Tests et recette

1. Tests d'abord, sur une base de test :
   - modèle : un poste ne peut pas avoir deux fiches non archivées ; une fiche peut couvrir plusieurs postes ;
   - validation : statut, version, validée par et date renseignés ; la version précédente est archivée ;
   - droits : un agent voit sa fiche et pas celle d'un autre poste ; seul le groupe RH crée, modifie et valide ;
   - fiche employé : le bloc affiche la fiche du poste de l'agent, ou « aucune fiche » ;
   - « Créer une offre » : l'offre est créée non publiée, absente de la page publique des offres, avec les postes de la fiche ;
   - import : 28 références lues, deuxième passage sans doublon, fiche validée non modifiée, poste introuvable signalé et non créé, FP-11 contenant la version du CREPE.
2. Lancer les tests sous PostgreSQL, comme la base en service.
3. Import en `--dry-run`, puis import réel après accord du chef de projet.
4. Relecture par jed-relecteur avant fusion.
5. Recette RH : relire chaque fiche dans Horilla, compléter les rubriques vides, renseigner la fiche supérieure, puis valider.

## 7. Hors périmètre de ce lot

- Phase 2 : création des objectifs du module Performance à partir des tâches d'une fiche.
- Phase 3 : rattachement de la catégorie à la grille de salaires.
- Rédaction des fiches manquantes (47 postes du catalogue) : les RH les créent dans l'application, en partant de « Dupliquer » ou d'une fiche vide.
- Organigramme graphique des postes : la fiche supérieure le prépare, l'affichage viendra plus tard.

## 8. Manifeste des fiches

| Réf. | Intitulé | Postes à rattacher (département : poste) | Supérieur selon la fiche | Catégorie | Horaires selon la fiche |
| --- | --- | --- | --- | --- | --- |
| FP-01 | Responsable suivi-évaluation de projet | Suivi-évaluation : Responsable suivi-évaluation de projet | Coordonnateur de projet | — | 40 h par semaine, lundi à vendredi |
| FP-02 | Stagiaire en suivi-évaluation | Suivi-évaluation : Stagiaire en suivi-évaluation | Responsable suivi-évaluation de projet | — | 8 h par jour ouvré |
| FP-03 | Chef comptable | Administration et finances : Chef comptable | Secrétaire exécutif (ancienne appellation) | 9A | 9 h à 18 h |
| FP-04 | Comptable de projet | Administration et finances : Comptable de projet | Coordonnateur de projet, supervision du chef comptable | — | 8 h par jour ouvré |
| FP-05 | Caissier de projet | Administration et finances : Caissier de projet | Comptable de projet | — | 8 h par jour ouvré |
| FP-06 | Coordonnateur de projet | Projets : Coordonnateur de projet | Directeur exécutif | — | 8 h par jour ouvré |
| FP-07 | Responsable du bureau conseil | Projets : Responsable du bureau conseil | Coordonnateur de projet | — | 9 h à 18 h, samedi 9 h à 13 h |
| FP-08 | Responsable exécution et planification | Projets : Responsable exécution et planification | Coordonnateur de projet | — | 9 h à 18 h, samedi 9 h à 13 h |
| FP-09 | Responsable du suivi | Projets : Responsable du suivi | Coordonnateur de projet | — | 9 h à 18 h, samedi 9 h à 13 h |
| FP-10 | Superviseur de l'alphabétisation fonctionnelle | Projets : Superviseur de l'alphabétisation fonctionnelle | Coordonnateur de projet | — | 9 h à 18 h, samedi 9 h à 13 h |
| FP-11 | Responsable administratif de centre | CIFOP : Responsable administratif de centre ; CREPE : Responsable administratif de centre | Directeur de centre | — | — |
| FP-12 | Surveillant général | CIFOP : Surveillant général | Directeur des études | — | 9 h à 18 h, samedi 9 h à 13 h |
| FP-13 | Responsable de section | CIFOP : Responsable de section | Directeur des études | — | 9 h à 18 h, samedi 9 h à 13 h |
| FP-14 | Infirmier | CIFOP : Infirmier | Directeur des études | — | 8 h à 17 h, samedi 8 h à 13 h |
| FP-15 | Responsable de l'entretien et de la maintenance | CIFOP : Responsable de l'entretien et de la maintenance | Directeur des études | — | — |
| FP-16 | Gardien | CIFOP, CREPE, CICM et Multimédia, Ngoumsane, Services généraux : Gardien | Directeur de centre | 3e | — |
| FP-17 | Responsable pédagogique | CIFOP : Responsable pédagogique ; CREPE : Responsable pédagogique | Coordonnateur de projet | — | 8 h par jour ouvré |
| FP-18 | Moniteur socio-éducatif | CREPE : Moniteur socio-éducatif ; CIFOP : Moniteur socio-éducatif | Responsable administratif de centre et responsable pédagogique | — | 8 h à 17 h, samedi 8 h à 13 h |
| FP-19 | Chargé de programme | Programmes et mobilisation de ressources : Chargé de programme | Coordonnateur de projet | 7B | 8 h par jour ouvré |
| FP-20 | Animateur de projet | Projets : Animateur de projet | Coordonnateur de projet | 6e | 40 h par semaine, lundi à vendredi |
| FP-21 | Assistant suivi-évaluation | Suivi-évaluation : Assistant suivi-évaluation | Responsable suivi-évaluation | — | 8 h par jour ouvré |
| FP-22 | Chargé d'insertion | Projets : Chargé d'insertion | Directeur du CIFOP | — | 9 h à 17 h |
| FP-23 | Animateur radio | Radio Niayes FM : Animateur radio | Directrice de la radio | Contrat de prestation | 8 h par jour ouvré |
| FP-24 | Responsable technique de projet | Projets : Responsable technique de projet | Directeur exécutif | — | 8 h par jour ouvré |
| FP-25 | Responsable des installations solaires et de la formation photovoltaïque | Aucun (poste absent du catalogue) | Coordonnateur régional | — | — |
| FP-26 | Assistant chargé de projet | Aucun (poste absent du catalogue) | Directeur exécutif | — | 8 h par jour ouvré |
| FP-27 | Assistant de projet | Aucun (poste absent du catalogue) | Chargé de projet | — | 40 h par semaine, lundi à vendredi |
| FP-28 | Chargé de projet | Aucun (poste absent du catalogue) | Directeur exécutif | — | 8 h par jour ouvré |

Les colonnes « Supérieur », « Catégorie » et « Horaires » servent au contrôle de la recette RH. L'import les reprend dans les champs « catégorie », « horaires » et « rattachement indiqué par la fiche ».

## 9. Texte des fiches

### FP-01 | Responsable suivi-évaluation de projet

**Intitulé du poste :** Responsable suivi et évaluation du projet

**Catégorie salariale :** non renseignée

**Relation fonctionnelle :** le chargé du suivi et évaluation est placé sous l'autorité du coordinateur du projet.

**Mission**

- Assurer la mise en œuvre du dispositif de suivi-évaluation du projet.
- Élaborer les rapports de suivi du projet.
- Veiller au respect des contraintes et obligations du projet pour l'atteinte des indicateurs assignés.

**Principales tâches**

- Mettre en place un dispositif clair de suivi.
- Coordonner la mise en œuvre du dispositif de suivi.
- Planifier et mettre en œuvre les descentes de suivi du projet.
- Faciliter à la comptabilité le suivi financier du projet.
- Assurer l'analyse des données de suivi.
- Informer régulièrement l'équipe de coordination du projet sur l'évolution des indicateurs.
- Participer aux actions de recherche de moyens.
- Élaborer des rapports de suivi mensuels et annuels.
- Concevoir et mettre en œuvre les outils et mécanismes de suivi et d'évaluation adaptés au projet.
- Élaborer le plan de suivi-évaluation (PSE) et le cadre logique.
- Suivre les indicateurs de performance (quantitatifs et qualitatifs) du projet.
- Organiser la collecte, l'analyse et l'interprétation des données (quantitatives et qualitatives).
- Produire régulièrement des rapports de suivi, d'évaluation et d'impact.
- Appuyer l'équipe dans la capitalisation des bonnes pratiques et des leçons apprises.
- Contribuer à l'organisation des évaluations internes et externes (à mi-parcours, finales…).
- Former et accompagner les équipes terrain dans les méthodes de suivi-évaluation.
- Assurer la qualité, la fiabilité et la traçabilité des données collectées.
- Collaborer avec les partenaires et parties prenantes pour renforcer les dispositifs de redevabilité.
- Participer aux réunions de coordination et de planification.

**Compétences nécessaires**

- Compétences en analyse de données et en suivi-évaluation.
- Capacité à adapter des outils de suivi au projet.
- Capacité de communication et de représentation de la structure partout où de besoin.
- Capacité d'organisation.

**Horaires de travail convenus :** 40 h hebdomadaires du lundi au vendredi.

### FP-02 | Stagiaire en suivi-évaluation

**Intitulé du poste :** Stagiaire en suivi-évaluation

**Structure :** ONG JED – PFPI (Thiès)

**Nature du contrat :** stage (8 mois)

**Lieu d'affectation :** Thiès

**Relation hiérarchique :** le/la stagiaire est placé(e) sous la supervision directe du/de la responsable du suivi-évaluation du projet.

**Mission principale**

Le/la stagiaire en suivi-évaluation appuie la mise en œuvre du système de suivi-évaluation du projet, en contribuant à la collecte, l'analyse, la gestion et la diffusion des données, afin d'assurer un suivi efficace des activités et des résultats.

**Responsabilités et principales tâches**

Sous la supervision du/de la chargé(e) du suivi-évaluation :

- Participer à la collecte, la vérification et la saisie des données et indicateurs du projet (enrôlement, insertion, apprentissage, etc.).
- Contribuer à l'alimentation et à la mise à jour régulière de la base de données du projet.
- Veiller à la qualité, à la fiabilité et à la cohérence des données collectées.
- Participer à l'analyse des données et à la production de tableaux de bord.
- Contribuer à l'élaboration des rapports mensuels, trimestriels et annuels.
- Appuyer la réalisation des études, enquêtes, recherches et évaluations du projet.
- Contribuer à la documentation, au classement et à l'archivage des données et documents du projet.
- Exécuter toute autre tâche confiée dans le cadre de ses compétences.

**Profil et compétences requises**

- Formation en statistiques, économie, gestion de projet, suivi-évaluation ou domaine similaire.
- Connaissances en collecte, traitement et analyse des données.
- Maîtrise des outils informatiques (Microsoft Office : Excel, Word, PowerPoint) et des outils de collecte de données.
- Esprit d'équipe et bonnes capacités relationnelles.
- Sens de l'organisation, rigueur et autonomie.

**Horaires de travail convenus et obligations professionnelles**

- Horaires de travail : 8 heures par jour ouvré, conformément au règlement intérieur de JED.
- Disponibilité pour des déplacements fréquents sur le terrain.
- Respect des valeurs, du code de conduite, des politiques et procédures internes de JED.

### FP-03 | Chef comptable

**Intitulé du poste :** Chef comptable de l'ONG

**Catégorie salariale :** 9A

**Relation fonctionnelle :** placé sous la tutelle du Secrétaire exécutif, il est chargé de gérer et d'animer le service administratif et comptable.

**Mission**

- Assurer une gestion des avoirs de l'ONG.
- Exécuter les actions financières de l'ONG.
- Rendre compte périodiquement et régulièrement aux mandants de l'ONG.

**Principales tâches**

- Élaborer les budgets prévisionnels de l'ONG avec le Secrétaire exécutif.
- Participer au montage des dossiers de recherche de moyens.
- Suivre et superviser les sorties de fonds et la gestion des caisses des différents projets.
- Élaborer les rapports financiers des projets en fonction des échéances convenues par les bailleurs.
- Établir le bilan financier annuel de l'ONG.
- Suivre les comptes bancaires de l'ONG et gérer la relation de partenariat avec les institutions financières.
- Suivre les performances des employés placés sous sa responsabilité.
- Classer et conserver les pièces, archives et autres documents financiers et comptables.
- Participer à la représentation de l'ONG et à la relation partenariale.

**Compétences nécessaires**

- Capacité de communication interne et externe à l'ONG.
- Compétences en comptabilité.
- Maîtrise de l'informatique.

**Horaires de travail convenus :** 9 h à 18 h.

### FP-04 | Comptable de projet

**Intitulé du poste :** Comptable du projet

**Catégorie salariale :** non renseignée

**Relation fonctionnelle :** le/la comptable du projet est placé(e) sous l'autorité du coordinateur du projet, sous la supervision du/de la chef comptable de l'ONG, à qui il/elle doit transmettre toute requête liée à l'exercice de son travail.

**Mission**

- Traitement des factures et autres pièces.
- Saisies comptables.
- Participation au suivi des caisses du projet.
- Effectuer des opérations d'achat, de réception et d'inventaire.
- Participer aux actions de recherche de moyens.
- Élaboration des rapports financiers mensuels et annuels.

**Principales tâches**

- Respecter les heures de travail convenues.
- Tenir la comptabilité du projet.
- Assister le/la chef comptable dans la gestion administrative du projet.
- Examiner les pièces et autres documents comptables du projet avant classement.
- Assurer le classement correct des documents comptables du projet.
- Accompagner les responsables financiers des OCB dans l'exercice de leurs tâches.
- Rendre compte journalièrement au/à la chef comptable et au coordinateur des difficultés et perspectives d'amélioration.

**Compétences nécessaires**

- Maîtrise des normes et procédures de gestion financière et comptable.
- Capacité à communiquer et à représenter la structure dans de multiples situations.
- Maîtrise de l'outil informatique.

**Horaires de travail convenus :** 8 h par jour ouvré.

### FP-05 | Caissier de projet

**Intitulé du poste :** Caissier de projet

**Catégorie salariale :** non renseignée

**Relation fonctionnelle :** le caissier/la caissière du projet est placé(e) sous l'autorité du comptable du projet, à qui il/elle doit transmettre toute requête liée à l'exercice de son travail.

**Mission**

- Traitement des factures et autres pièces.
- Saisies dans le journal de caisse.
- Participation au suivi de la caisse du projet.
- Effectuer des opérations d'achat, de réception et d'inventaire.
- Effectuer les paiements des fournisseurs et autres.
- Participer aux actions de recherche de moyens.

**Principales tâches**

- Respecter les heures de travail convenues.
- Tenir la caisse du projet.
- Assister le comptable et le coordonnateur éducation formation du projet dans la gestion administrative du projet.
- Examiner les pièces et autres documents comptables du projet avant classement.
- Assurer le classement correct des documents comptables du projet.
- Rendre compte journalièrement au comptable et au coordonnateur des difficultés et perspectives d'amélioration.

**Compétences nécessaires**

- Maîtrise des normes et procédures de gestion financière et comptable.
- Capacité à communiquer et à représenter la structure dans de multiples situations.
- Maîtrise de l'outil informatique (Excel).

**Horaires de travail convenus :** 8 h par jour ouvré.

### FP-06 | Coordonnateur de projet

**Intitulé du poste :** Coordinateur(trice) de projet

**Catégorie salariale :** non renseignée (une version antérieure de la fiche indiquait 9B)

**Rattachement hiérarchique :** le/la coordinateur(trice) de projet est placé(e) sous l'autorité du Directeur exécutif de l'ONG.

**Relations fonctionnelles**

- Responsable programme et mobilisation des ressources.
- Responsable suivi-évaluation.
- Département administratif, financier et comptable.
- Partenaires techniques et financiers.
- Partenaires régionaux et locaux.

**Mission principale**

Assurer la coordination opérationnelle et stratégique du projet, en veillant à la bonne exécution des activités, à la qualité du suivi technique et financier, à la communication avec les partenaires, ainsi qu'à la performance globale de l'équipe projet.

**Tâches principales**

- Appui permanent aux responsables du suivi et aux équipes chargées de la collecte et de l'analyse des données du projet.
- Appui permanent au département administratif et financier dans la gestion comptable et budgétaire du projet.
- Coordination des réunions de planification, de suivi et de revue des activités du projet.
- Contribution à la planification opérationnelle et au suivi du plan de travail annuel.
- Préparation de notes d'information et de rapports internes à l'attention de la Direction.

**Attributions et responsabilités**

- Appuyer les responsables suivi-évaluation et administratif et financier dans l'exécution de leurs missions liées au projet.
- Assurer une communication régulière et professionnelle avec les partenaires techniques et financiers, ainsi qu'avec les partenaires régionaux et locaux.
- Informer périodiquement la Direction exécutive de l'état d'avancement et d'exécution du projet.
- Participer aux initiatives de mobilisation de ressources et de recherche de financements.
- Superviser l'élaboration, la qualité et la transmission des rapports techniques de suivi et des rapports financiers du projet.
- Assurer le suivi de la performance du personnel du projet, conformément aux outils d'évaluation du personnel de JED.
- Veiller au respect des procédures internes de JED, des engagements contractuels et des délais.
- Mettre en place et animer une dynamique d'équipe favorisant la collaboration, la redevabilité et l'atteinte des résultats.

**Compétences nécessaires**

- Bonne maîtrise des outils de gestion de projets et de planification.
- Connaissance des procédures administratives et financières des ONG.
- Maîtrise des outils informatiques (Word, Excel, PowerPoint, outils collaboratifs).
- Excellentes capacités de communication, de négociation et de représentation institutionnelle.
- Capacité d'anticipation et de gestion des conflits.
- Leadership, sens de l'organisation et esprit d'équipe.
- Bilinguisme (atout).

**Horaires de travail convenus et obligations professionnelles**

- Horaires de travail : 8 heures par jour ouvré, conformément au règlement intérieur de JED.
- Disponibilité pour des déplacements fréquents sur le terrain.
- Respect des valeurs, du code de conduite, des politiques et procédures internes de JED.

### FP-07 | Responsable du bureau conseil

**Intitulé du poste :** Responsable du bureau conseil (projet Jappoo)

**Catégorie salariale :** non renseignée

**Relation fonctionnelle :** le responsable du bureau conseil travaille sous l'autorité directe du coordinateur de projet.

**Mission**

- Assurer le bon fonctionnement et la dynamisation du bureau conseil.
- Assurer le suivi et les activités de conseil auprès des populations vulnérables.
- Planifier les activités et gérer leur exécution.

**Principales tâches**

- Travailler à la redynamisation du bureau conseil pour une hausse de sa fréquentation.
- Suivre et accompagner les personnes vulnérables dans leurs prises de décisions.
- Sensibiliser et accompagner les personnes à risque (PVVIH, TS…).
- Travailler avec le chargé de l'exécution des activités dans la formation continue.
- Travailler à la conception d'outils de travail.
- Coordonner la planification des activités du bureau conseil.

**Compétences nécessaires**

- Capacité de communication.
- Capacité de management d'équipe.
- Compétences en animation et en suivi.
- Maîtrise de l'outil informatique.
- Maîtrise des problématiques adolescentes et VIH.

**Horaires de travail convenus :** 9 h – 18 h du lundi au vendredi et 9 h – 13 h le samedi.

### FP-08 | Responsable exécution et planification

**Intitulé du poste :** Responsable de l'exécution et de la planification (projet Jappoo)

**Catégorie salariale :** non renseignée

**Relation fonctionnelle :** le responsable de l'exécution et de la planification travaille sous les directives du coordinateur de projet.

**Mission**

- Assurer une bonne animation du lieu de travail.
- Mettre en place une bonne planification des activités.
- Veiller au respect de la planification et au bon déroulement des activités.
- Participer à l'évaluation régulière des réalisations.

**Principales tâches**

- Mettre en place un système d'animation hebdomadaire au projet pour les jeunes de Mboro.
- Mettre en place une mise à jour de l'exposition permanente.
- Identifier les besoins en formation des relais et/ou des jeunes de Mboro.
- Suivre efficacement les indicateurs déclinés dans l'accord-cadre avec le responsable du suivi.
- Appuyer la coordination des activités planifiées : préparation, mise en œuvre, évaluation.

**Compétences nécessaires**

- Capacité d'organisation et de mise en place d'outils de travail.
- Formation en APP (approche participative de prévention).
- Maîtrise de l'outil informatique.
- Compétences en management de projet et gestion de projet.
- Compétence en communication.

**Horaires de travail convenus :** 9 h – 18 h du lundi au vendredi et de 9 h à 13 h le samedi.

### FP-09 | Responsable du suivi

**Intitulé du poste :** Responsable du suivi (projet Jappoo)

**Catégorie salariale :** non renseignée

**Relation fonctionnelle :** le responsable du suivi travaille sous l'autorité du coordinateur du projet.

**Mission**

- Assurer le suivi des activités.
- Assurer la collecte des données et leur traitement.

**Principales tâches**

- Mettre en place une collecte, une compilation et une analyse efficaces des informations issues des activités.
- Veiller à un bon archivage des données.
- Assurer le contrôle de l'effectivité des activités.
- Asseoir une stratégie efficace de suivi des indicateurs.
- Concevoir des outils de suivi.
- Formuler des recommandations concernant l'élaboration des planifications futures.
- Définir une planification régulière des activités de suivi.

**Compétences nécessaires**

- Capacité de suivi des activités.
- Compétence en collecte et traitement de données.
- Maîtrise de l'outil informatique.
- Compétences en système de management.
- Compétences en conception d'outils d'analyse.

**Horaires de travail convenus :** de 9 h à 18 h du lundi au vendredi et de 9 h à 13 h le samedi.

### FP-10 | Superviseur de l'alphabétisation fonctionnelle

**Intitulé du poste :** Responsable de la supervision de l'alphabétisation fonctionnelle

**Catégorie salariale :** non renseignée

**Relation fonctionnelle :** le responsable de la supervision de l'alphabétisation fonctionnelle travaille sous l'autorité du coordinateur de projet.

**Mission**

- Assurer le suivi intégral du programme d'alphabétisation fonctionnelle.
- Assurer l'encadrement des facilitatrices en alphabétisation fonctionnelle.
- Faciliter le lien entre le comité de gestion des CAF et le projet.

**Principales tâches**

- Assurer la coordination, le suivi et l'évaluation des activités d'alphabétisation fonctionnelle.
- Encadrer les monitrices d'alphabétisation sur le plan pédagogique.
- Mettre en place un dialogue entre les CAF et le projet.
- Participer à l'exécution des activités du projet Jappoo.
- Rédiger un rapport mensuel ou trimestriel sur le déroulement des activités.

**Compétences nécessaires**

- Compétences en management et communication interne et externe au projet.
- Compétences en pédagogie.
- Maîtrise des techniques d'animation.

**Horaires de travail convenus :** de 9 h à 18 h du lundi au vendredi et de 9 h à 13 h le samedi.

### FP-11 | Responsable administratif de centre

**Intitulé du poste :** Responsable administratif (CIFOP)

**Catégorie salariale :** non renseignée

**Relation hiérarchique :** le responsable administratif est placé sous l'autorité du directeur du centre.

**Relation fonctionnelle :** le/la responsable administratif du centre est placé(e) sous la tutelle du directeur des études. Il/elle collabore avec les différents départements dans le cadre de l'exercice de ses fonctions.

**Mission**

Sous la supervision du directeur des études, le responsable administratif s'occupe de la planification, de l'organisation, de la coordination et de l'évaluation des aspects administratifs du CIFOP, en étroite collaboration avec les autres responsables de départements.

Assurant les relations et la communication avec le siège, le responsable administratif gère la conservation des contrats, des protocoles d'accord et des documents-cadres des bailleurs de fonds.

**Principales tâches**

1. **Centralisation des informations :** le responsable administratif centralise les informations des services opérationnels (archivage, standard, communication, présence dans les réseaux sociaux, réception de courriers et autres services de bureau).
2. **Planification des activités :** il planifie les rendez-vous, organise les réunions du staff administratif et tient les agendas en notant chaque rendez-vous et réunion, la raison, l'ordre du jour, le nom et la fonction des personnes qui doivent y assister ; il rappelle les points clés à discuter et partage les données utiles aux discussions, afin que les personnes concernées disposent de toutes les informations nécessaires.
3. **Gestion des ressources humaines :** il met à jour les dossiers du personnel en collaboration avec la Direction (recrutement, formation, évaluation, conditions de travail, suivi des mouvements…) pour permettre à la fois l'atteinte des objectifs du centre et l'épanouissement des employés. Il gère, en rapport avec la surveillance, le dossier des apprenants et les notes des devoirs et compositions.

Pour une bonne gestion des relations humaines et du matériel, le responsable administratif doit avoir ou établir :

- Au plan interne :
  - la base de données du personnel, des formateurs et des apprenants ;
  - l'organigramme du centre ;
  - les fiches de poste du personnel ;
  - le contenu pédagogique ;
  - le calendrier des examens ;
  - l'inventaire du matériel administratif (ordinateurs, imprimantes, scanners, meubles se trouvant dans les locaux, archives, etc.) ;
  - les règles de fonctionnement du dispensaire et sa dépendance vis-à-vis des autres structures de santé du département ;
  - les règles de fonctionnement du site d'hébergement ;
  - la localisation des différents terrains du centre et les documents justifiant qu'ils sont patrimoine du CIFOP.
- Au plan externe :
  - les règles de fonctionnement et le point sur la gestion du forage (papiers, statuts, liste des membres du comité de gestion, nombre d'abonnés) ;
  - la situation du partenariat de proximité (autorités locales, chefs de village, mairie, gendarmerie, entreprises…) et du partenariat national (ministère de la Formation professionnelle, ministère de la Culture…) ;
  - le point sur le partenariat international.

**Compétences nécessaires**

- Maîtriser les techniques de gestion administrative.
- Maîtriser les techniques de communication interpersonnelle.
- Maîtriser les techniques d'archivage et de conservation des documents.
- Savoir établir les outils de gestion des immobilisations et suivre la circulation du matériel.
- Savoir produire des rapports documentés sur l'administration du centre.
- Avoir des compétences en gestion et traitement de données de base (notes, absences, pointage, etc.).
- Avoir des compétences rédactionnelles en français et des notions poussées en anglais.

**Horaires de travail convenus :** non renseignés.

#### Version du CREPE (à fusionner avec la version ci-dessus)

**Intitulé du poste :** Responsable de l'administration et du suivi du Centre de ressources éducationnelles et de promotion des enfants (CREPE)

**Relation fonctionnelle :** le/la responsable administratif du centre est placé(e) sous l'autorité du responsable de suivi des projets.

**Mission**

- Asseoir une bonne politique de gestion et de classement des courriers.
- Gérer le budget mensuel du projet.
- Rassembler les factures des activités et des dépenses de fonctionnement.
- Asseoir une bonne politique de planification de la ressource humaine et des activités du centre.
- Suivre la dynamique de groupe des moniteurs socio-éducatifs.
- Respecter et faire respecter les règles de vie du centre.
- Veiller à une utilisation efficiente et à l'entretien du matériel.
- Gérer les partenariats du centre.
- Coordonner le comité local de gestion du projet.

**Principales tâches**

- Élaborer les rapports pédagogiques et financiers d'activités.
- Présenter les rapports pédagogiques et financiers mensuels.
- Tenir à jour le fichier des immobilisations (identification et suivi du mouvement du matériel).
- Gérer le budget mensuel du projet au niveau local.
- Veiller à récupérer régulièrement les factures lors des activités et dépenses de fonctionnement.
- Coordonner le comité de gestion du projet.
- Assurer la liaison entre le projet, les autorités et les partenaires locaux.
- Gérer le matériel mis à disposition.
- Assurer la gestion des fichiers et classements du centre.
- Veiller à l'accompagnement des enfants.

**Compétences nécessaires :** non renseignées.

**Horaires de travail convenus :** non renseignés.

### FP-12 | Surveillant général

**Intitulé du poste :** Surveillant général

**Catégorie salariale :** non renseignée

**Relation hiérarchique :** directeur des études.

**Relation fonctionnelle :** le surveillant général est un collaborateur direct du directeur des études. Il assiste ce dernier dans l'accomplissement de sa mission.

**Mission**

Assurer une bonne gestion de la discipline dans l'établissement et une bonne coordination des emplois du temps des élèves et des professeurs.

**Principales tâches**

- Suivre l'application correcte des emplois du temps.
- Assurer la gestion de la discipline au sein de l'institution.
- Assurer le suivi de la ponctualité et de la régularité des stagiaires et du corps enseignant.
- Gérer les relations et correspondances entre le centre et les parents des stagiaires.
- Assurer la tenue et la mise à jour des dossiers des stagiaires et des enseignants.
- Assurer l'organisation matérielle des examens, concours et diverses évaluations.
- Procéder à la collecte et à la préparation de toutes les données pédagogiques résultant du cycle de formation des stagiaires (report des notes, calcul des moyennes, préparation des bulletins de notes, etc.).
- Gérer les relations socio-pédagogiques avec les stagiaires sur des problèmes spécifiques.
- Assurer le suivi quotidien du déroulement des cours et de la suppléance des enseignants empêchés.
- Coordonner l'animation des programmes socioculturels.
- Assumer toute autre tâche qui lui est confiée par le directeur des études.

**Compétences nécessaires**

- Avoir des compétences en gestion administrative.
- Avoir des compétences en écoute active, gestion des groupes et gestion de conflit.
- Avoir des compétences en gestion pédagogique.
- Avoir des compétences informatiques, au moins en Word et Excel.
- Maîtriser le système d'administration d'enseignement et de gestion scolaire.
- Avoir un niveau de langue et de production correct.

**Horaires de travail convenus :** de 9 h à 18 h du lundi au vendredi et de 9 h à 13 h le samedi.

### FP-13 | Responsable de section

**Intitulé du poste :** Responsable de section

**Catégorie salariale :** non renseignée

**Relation hiérarchique :** directeur des études.

**Relation fonctionnelle :** les responsables de section sont placés sous l'autorité du directeur des études.

**Mission**

Le chef d'atelier a pour mission de coordonner et gérer toutes les activités pédagogiques et de production déroulées au sein de l'atelier. Il est en outre responsable de la logistique et de la sécurité des personnes confiées.

**Principales tâches**

- Coordonner les activités de leur section.
- Assurer la formation pratique et théorique des apprenants en charge.
- Assurer la gestion de la matière d'œuvre de la section.
- Initier tous projets et règlements visant à améliorer les compétences des stagiaires et la productivité de la section.
- Aider à la recherche de marchés et coordonner la réalisation des travaux correspondants.
- Faire respecter le règlement intérieur et la discipline au sein de la section.
- Assurer l'entretien du matériel et l'application des conditions de sécurité au sein de la section.
- Assurer la production des devis.
- Exécuter les marchés du centre.
- Assurer l'encadrement des stagiaires dans l'élaboration des projets de fin d'études.

**Compétences nécessaires**

- Compétences techniques avérées sur le domaine en charge.
- Expérience fournie dans le domaine.
- Capacité d'écoute et de communication.
- Compétence dans la production de devis.
- Capacité de travail en équipe et sous pression.
- Assidu, dynamique, volontariste, rigoureux, créatif et méthodique.

**Horaires de travail convenus :** 9 h – 18 h du lundi au vendredi et 9 h – 13 h le samedi.

### FP-14 | Infirmier

**Intitulé du poste :** Infirmier

**Catégorie salariale :** non renseignée

**Relation fonctionnelle :** l'infirmier est placé sous l'autorité du directeur des études.

**Mission**

L'infirmerie a pour mission l'administration de soins de premier niveau au personnel et aux stagiaires du centre. Elle est ouverte aux populations des localités environnantes, qui sont d'ailleurs les principales bénéficiaires de son activité.

**Principales tâches**

Le responsable du poste est chargé de :

- Assurer les soins des élèves, des populations vivant autour et de toute autre personne sollicitant les services de l'infirmerie.
- Effectuer la gestion des visites médicales des stagiaires, du personnel et des membres des familles du personnel.
- Organiser les évacuations sanitaires en relation avec le médecin chef du district de Tivaouane et l'Inspection médicale des écoles.
- Assurer la gestion du stock de médicaments et de fournitures médicales du centre.
- Assurer la gestion de l'hygiène dans le centre.
- Afficher périodiquement des mesures d'hygiène et de santé pour la prévention.
- Procéder régulièrement à des sensibilisations pour prévenir les maladies.
- Proposer un plan de gestion des risques au niveau des ateliers, des maisons et des dortoirs.
- Respecter les règles et mesures des autorités sanitaires sur la nature des actes à poser dans une infirmerie.
- Actualiser les informations et protocoles de soins en lien avec le district sanitaire.
- Assurer une gestion du matériel et des ressources financières produites par le centre.
- Toute autre tâche confiée par le directeur ou son mandataire, en relation avec la santé des stagiaires, du personnel, des familles du personnel et des populations locales.

**Compétences nécessaires**

- Avoir les compétences pour prodiguer des soins infirmiers.
- Savoir travailler dans un environnement de jeunes et scolaire.
- Maîtriser les techniques d'animation et de sensibilisation.
- Avoir des capacités d'écoute active, de counselling et d'accompagnement des jeunes.
- Être disponible pour être sollicité à n'importe quel moment pour des urgences.
- Savoir travailler sous pression.

**Horaires de travail convenus :** 8 h – 17 h du lundi au vendredi et 8 h – 13 h le samedi.

### FP-15 | Responsable de l'entretien et de la maintenance

**Intitulé du poste :** Responsable de l'entretien et de la maintenance

**Catégorie salariale :** non renseignée

**Relation hiérarchique :** directeur des études.

**Relation fonctionnelle :** le/la responsable de l'entretien et de la maintenance est sous l'autorité du directeur des études.

**Mission**

La maintenance est confiée à un agent du CIFOP sous la supervision du directeur des études. Elle concerne aussi bien les interventions ponctuelles que les opérations de prévention. Elle se rapporte à tout le matériel technique, propriété ou simplement sous la responsabilité du centre, et vise le matériel dans :

- les ateliers ;
- les bureaux ;
- les unités de production ;
- les salles de cours ;
- les dortoirs, etc.

Sa responsabilité s'étend également aux logements du centre : entretien et grosses réparations.

Le responsable de l'entretien et de la maintenance est chargé de :

- Sauvegarder le patrimoine du CIFOP.
- Assurer une gestion prospective du matériel, de la logistique et des équipements.

**Principales tâches**

- Assurer la gestion, l'entretien et la réparation du matériel technique du centre.
- Gérer la planification et la coordination de toute intervention réalisée par des tiers sur le matériel technique du CIFOP.
- Coordonner la planification et la supervision de tous les travaux d'entretien et de maintenance sur le site.
- Assurer la diffusion et le respect des normes d'utilisation des engins et matériels.
- Veiller à l'application des consignes de sécurité et de prévention dans les ateliers et salles de cours.
- Assurer la gestion et le respect des normes d'utilisation du matériel en service dans les différentes sections.
- Assumer toute autre tâche confiée par le directeur des études en relation avec ses attributions.

**Compétences nécessaires**

- Compétence en gestion logistique.
- Compétences en Excel.
- Rigoureux, méthodique, assidu et organisé.
- Savoir travailler en équipe.

**Horaires de travail convenus :** non renseignés.

### FP-16 | Gardien

**Intitulé du poste :** Gardien

**Catégorie salariale :** 3e

**Relation hiérarchique :** le gardien est placé sous la tutelle du directeur du centre.

**Relation fonctionnelle :** le gardien est placé sous l'autorité du directeur des études.

**Mission**

- Assurer la sécurité du centre et du matériel.
- Veiller au respect des règles édictées pour la sécurité.
- Assurer une veille permanente sur les ressources du centre.

**Principales tâches**

- Tenir un registre d'entrée et de sortie des personnes et du matériel du centre.
- Effectuer des rondes permanentes dans le site du centre.
- Participer aux différentes activités du centre.
- Rendre compte à la hiérarchie de toute anomalie notée dans la gestion du matériel ou la sécurité du centre.
- Respecter les horaires de travail édictés par le centre.

**Compétences nécessaires**

- Jouir d'une expérience professionnelle d'au moins 3 ans.
- Avoir au moins 3 ans dans un poste similaire.
- Savoir lire, écrire et parler français.
- Posséder une bonne acuité visuelle.
- Ponctuel, assidu, dynamique, savoir travailler sous pression, disponible.
- Fiabilité, ponctualité.
- Éthique professionnelle, respect de la confidentialité et de la réserve nécessaires à l'exercice de la fonction.

**Horaires de travail convenus :** non renseignés.

### FP-17 | Responsable pédagogique

**Intitulé du poste :** Responsable pédagogique du centre (version du CREPE)

**Catégorie salariale :** non renseignée

**Rattachement hiérarchique :** le/la responsable pédagogique du centre est placé(e) sous l'autorité du coordinateur de projet et travaille en étroite collaboration avec le/la responsable administratif(ve) du centre.

**Relations fonctionnelles**

- Directeur/directrice du CREPE.
- Les moniteurs, animateurs et personnes-ressources.
- Les partenaires éducatifs et les familles des bénéficiaires.

**Mission principale**

Le/la responsable pédagogique assure la coordination, la qualité et le suivi des activités pédagogiques du centre. Il/elle veille à la mise en œuvre effective du projet éducatif du centre, à l'encadrement des moniteurs et au suivi des enfants bénéficiaires.

**Tâches principales**

- Planifier, organiser et superviser les activités pédagogiques du centre.
- Assurer la mise en œuvre du programme éducatif conformément aux objectifs du projet.
- Harmoniser les outils pédagogiques et les méthodes d'animation.
- Veiller à la qualité des enseignements et des apprentissages.
- Animer et coordonner l'équipe des moniteurs.
- Assurer le suivi technique et pédagogique des moniteurs et personnes-ressources.
- Identifier les besoins en formation et organiser des sessions de renforcement des capacités.
- Promouvoir une dynamique d'équipe positive et collaborative.
- Assurer le suivi régulier des apprentissages et des productions des enfants.
- Veiller à l'orientation et au suivi des enfants placés dans des structures éducatives partenaires.
- Suivre la dynamique de groupe et favoriser un environnement inclusif.
- Veiller au respect des règles de vie du centre et mettre en place des dispositifs de rappel si nécessaire.
- Assurer une utilisation rationnelle et un bon entretien du matériel pédagogique.
- Produire un rapport hebdomadaire sur l'état et l'utilisation du matériel.
- Élaborer des rapports mensuels sur les activités pédagogiques.
- Contribuer à la planification stratégique et opérationnelle du centre.
- Proposer des stratégies et méthodes pour garantir le respect des délais et des objectifs.

**Compétences nécessaires**

- Bonne maîtrise des méthodes pédagogiques et d'animation.
- Capacité de planification et d'organisation.
- Maîtrise des outils informatiques (Word, Excel, PowerPoint, outils de suivi).
- Capacités rédactionnelles (rapports).
- Leadership et capacité de management d'équipe.
- Excellentes capacités de communication.
- Sens de l'organisation et rigueur.
- Esprit d'initiative et capacité d'adaptation.
- Sens de l'éthique et de la responsabilité.

**Horaires de travail convenus et obligations professionnelles**

- Horaires de travail : 8 heures par jour ouvré, conformément au règlement intérieur de JED.
- Disponibilité pour des déplacements fréquents sur le terrain.
- Respect des valeurs, du code de conduite, des politiques et procédures internes de JED.

### FP-18 | Moniteur socio-éducatif

**Intitulé du poste :** Moniteur socio-éducatif du Centre de ressources et de promotion des enfants

**Catégorie salariale :** non renseignée

**Relation fonctionnelle :** le moniteur socio-éducatif est placé sous l'autorité du/de la responsable administratif du centre et du/de la responsable pédagogique.

**Mission**

- Participer efficacement à la bonne exécution du planning d'animation des séances en dehors et dans le centre.
- Veiller au suivi des acquisitions des jeunes sur le plan du programme du centre.
- Participer à l'instauration et à la préservation d'une dynamique du groupe des animateurs et des jeunes.
- Appuyer la stratégie de suivi sanitaire des enfants admis au programme.
- Appuyer la stratégie de parrainage des talibés.

**Principales tâches**

- Mettre en œuvre la journée type.
- Participer aux séances d'animation avec les enfants.
- Suivre régulièrement les carnets des jeunes de son groupe (progression individuelle et collective).
- Médiation des situations susceptibles de mener à un problème entre jeunes.
- Appui aux séances de consultation médicale organisées pour les enfants.
- Participation aux activités prévues de parrainage.

**Compétences nécessaires**

- Maîtrise des techniques d'animation.
- Capacités relationnelles.
- Compétences pédagogiques.

**Horaires de travail convenus :** 8 h – 17 h du lundi au vendredi et 8 h – 13 h le samedi.

### FP-19 | Chargé de programme

**Intitulé du poste :** Chargé de programme

**Catégorie salariale :** 7B

**Relation fonctionnelle :** le chargé de programme est placé sous l'autorité du coordonnateur de projet.

**Mission**

- Assurer l'exécution du projet en charge et l'atteinte des objectifs assignés.
- Participer à la communication et au branding de l'ONG.
- Participer à la réflexion et à l'animation stratégique de l'ONG.

**Principales tâches**

- Planifier les actions à mettre en œuvre dans le cadre du projet.
- Assurer la mise en œuvre des activités liées au projet en charge.
- Mobiliser les acteurs et partenaires autour de la réussite du projet.
- Participer à l'élaboration des projets et identifier les partenaires potentiels.
- Assurer une veille pour la mobilisation d'information nécessaire à la mise en œuvre du projet.
- Élaborer les rapports périodiques et informer la direction et les partenaires des avancées du projet.
- Définir une stratégie de mobilisation d'information en rapport avec le département suivi et recherche pour l'élaboration de projets centrés sur les besoins.
- Assurer une représentation de l'ONG dans les différentes plateformes utiles pour le développement de JED.

**Compétences nécessaires**

- Maîtrise des outils de gestion d'une organisation.
- Maîtrise de la gestion du cycle de projet.
- Capacité à négocier avec les partenaires et à communiquer.
- Capacité de représentation de qualité de la structure partout où de besoin.
- Capacité d'anticipation et de gestion des conflits.
- Maîtrise de l'outil informatique et des logiciels utiles.
- Bilinguisme (atout).
- Capacité de travail sous pression.
- Capacité rédactionnelle confirmée.

**Horaires de travail convenus :** 8 h par jour ouvré.

### FP-20 | Animateur de projet

**Intitulé du poste :** Animateur de projet

**Nature du contrat :** CDD

**Catégorie salariale :** 6e

**Lieu d'affectation :** Dakar

**Relation fonctionnelle :** l'animateur est placé sous l'autorité du coordonnateur du projet.

**Mission**

- Planifier et exécuter les activités du projet en collaboration avec les acteurs communautaires.
- Encadrer et renforcer les capacités des parties prenantes communautaires dans les thématiques.
- Mobiliser les leaders et autres acteurs ainsi que les bénéficiaires du projet.
- Collecter régulièrement les données de suivi des activités et résultats du projet en général, notamment pour répondre aux besoins les plus urgents pour l'exécution des activités du projet pour lequel il a été recruté.

**Principales tâches**

Sous la supervision du coordonnateur de projet :

- Faire le diagnostic et l'étude du milieu en vue d'une meilleure connaissance du terrain.
- Élaborer les plans d'action et plans de travail pour la réalisation des activités de terrain.
- Encadrer et participer à l'animation des organisations communautaires, comités de gestion, comités de veille et parties prenantes du projet.
- Animer les structures de jeunes, clubs et CAF.
- Encadrer les volontaires et bénévoles du projet.
- Fournir un appui technique pour la mise en œuvre des plans d'action.
- Faire la collecte des données et contribuer à la mise à jour des fiches de collecte de données sur le terrain.
- Contribuer aux différentes études, enquêtes et évaluations.
- Développer et encourager les solutions nouvelles et novatrices.
- Informer régulièrement la hiérarchie sur le déroulement des activités du projet.
- Représenter l'ONG dans sa zone d'intervention.
- Rédiger des rapports périodiques de suivi des activités de terrain.
- Contribuer à la visibilité du projet à travers des actions de communication en relation avec les radios rurales et communautaires.
- Participer à la planification, la bonne exécution et la supervision sur le terrain des activités du projet.
- Assurer un suivi de proximité des activités du projet et collecter les informations nécessaires au système de suivi-évaluation et capitalisation.
- Maintenir de bonnes relations de travail avec tout le personnel du projet ainsi que les acteurs sur le terrain.
- Assurer d'autres tâches assignées selon ses compétences.

**Compétences nécessaires**

- Autonomie et esprit d'équipe.
- Être engagé et dynamique.
- Avoir le sens de l'organisation et des priorités.
- Aimer le travail de terrain et en milieu rural et être disposé à résider en milieu rural.
- Savoir faire preuve d'empathie.
- Avoir une bonne capacité de communication écrite et orale.
- Avoir une bonne connaissance des organisations communautaires.
- Endurance, aptitude à travailler sous pression.
- Avoir l'aptitude à collecter et compiler à temps des données fiables auprès des parties prenantes du projet.
- Savoir développer et entretenir un environnement de travail basé sur le respect de la diversité, de la dignité et de la valeur de chaque individu.
- Parler couramment le français et avoir des notions en anglais.
- Une connaissance du terrain et de la zone d'intervention du programme est un plus.
- Savoir conduire une moto ou un véhicule.
- Avoir un permis de conduire moto ou véhicule.

**Horaires de travail convenus :** 40 h hebdomadaires du lundi au vendredi.

### FP-21 | Assistant suivi-évaluation

**Intitulé du poste :** Assistant de suivi – capitalisation / recherche

**Catégorie salariale :** non renseignée

**Relation fonctionnelle :** l'assistant de suivi – capitalisation / recherche est placé sous l'autorité du responsable suivi-évaluation.

**Mission principale**

- Assurer le suivi technique des projets, la capitalisation des expériences et la conduite d'activités de recherche afin d'appuyer la prise de décision, l'apprentissage organisationnel et la valorisation des résultats des interventions de JED.
- Assurer le suivi de la mise en œuvre des activités des projets conformément aux cadres logiques et plans de travail.
- Appuyer la collecte, l'analyse et la consolidation des données de suivi des projets.
- Contribuer à l'élaboration et à la mise à jour des outils de suivi (indicateurs, tableaux de bord, bases de données).
- Participer aux missions de suivi de terrain et produire des rapports de mission.
- Identifier, documenter et analyser les bonnes pratiques, leçons apprises et innovations issues des projets.
- Produire des notes de capitalisation, études de cas, fiches d'expériences et autres supports de valorisation.
- Contribuer à la diffusion interne et externe des résultats et connaissances produits par JED.
- Contribuer à la conception et à la mise en œuvre d'études, enquêtes et recherches thématiques en lien avec les domaines d'intervention de JED.
- Appuyer l'analyse qualitative et quantitative des données de recherche.
- Participer à la rédaction de rapports de recherche, notes analytiques et documents de plaidoyer.
- Contribuer à l'élaboration des rapports techniques périodiques (mensuels, trimestriels, annuels) des projets.
- Travailler en étroite collaboration avec les équipes projets, le service suivi-évaluation et les partenaires.
- Participer aux réunions techniques et cadres de concertation liés aux projets.

**Compétences nécessaires**

- Bonne maîtrise des outils de suivi-évaluation et de collecte de données.
- Capacités avérées d'analyse, de synthèse et de rédaction de rapports.
- Maîtrise des méthodes de capitalisation et de recherche sociale.
- Bonne connaissance des outils informatiques (Word, Excel, PowerPoint, outils de collecte digitale).
- Esprit d'analyse et de rigueur.
- Bonnes capacités organisationnelles et respect des délais.
- Aptitude au travail en équipe et en milieu multiculturel.
- Bonnes capacités de communication écrite et orale.

**Horaires de travail convenus et obligations professionnelles**

- Horaires de travail : 8 heures par jour ouvré, conformément au règlement intérieur de JED.
- Disponibilité pour des déplacements fréquents sur le terrain.
- Respect des valeurs, du code de conduite, des politiques et procédures internes de JED.

### FP-22 | Chargé d'insertion

**Intitulé du poste :** Chargé(e) d'insertion du CIFOP

**Affectation :** CIFOP, Mboro

**Horaires :** 9 h – 17 h

**Missions**

- Identifier les opportunités d'emploi adaptées aux besoins des apprenants.
- Identifier des entreprises et des secteurs porteurs pour le placement des apprenants en observation ou en stage dans les entreprises et le secteur public.
- Recueillir et analyser les données relatives aux programmes d'insertion professionnelle pour améliorer leur efficacité et leur pertinence.
- Contribuer au développement du partenariat avec les entreprises du secteur formel et non formel et également avec les chambres des métiers.
- Informer les apprenants sur les possibilités de stage.
- Conseiller et orienter les apprenants dans leurs recherches, les aider pour la rédaction du CV et de la lettre de motivation.
- Diffuser les offres de stage par voie d'affichage, courrier électronique et mise en ligne sur le site internet du CIFOP.
- Organiser des rencontres avec des professionnels (rencontres, visites, carrefour des métiers…).
- Développer une activité de veille sur les problématiques d'insertion professionnelle et d'évolution du marché du travail.
- Informer les entreprises, les administrations et les collectivités sur le contenu des enseignements du CIFOP et sur les compétences des apprenants ayant suivi les enseignements, en fonction des filières offertes.
- S'approprier la base de données des sortants du CIFOP et la mettre à jour au besoin.
- Étudier et analyser l'insertion professionnelle des apprenants sortants du CIFOP en s'appuyant sur la base de données.
- Participer à la redynamisation de la CAI.
- Orienter les apprenants par rapport aux métiers porteurs de la zone.
- Former les jeunes apprenants aux techniques de recherche d'emploi et à l'entrepreneuriat.
- Identifier des hommes et des femmes rôles modèles parmi les sortants du CIFOP et les préparer à orienter les apprenants lors des journées de carrière et des journées portes ouvertes.
- Fournir des conseils personnalisés aux candidats sur leur orientation professionnelle et les aider à élaborer des projets professionnels.
- Développer la rubrique insertion professionnelle sur le site internet du CIFOP et de JED en collaboration avec le chargé de communication.
- Renforcer la visibilité des filières du CIFOP sur les réseaux sociaux.
- Organiser différentes manifestations contribuant à l'insertion professionnelle des apprenants (carrefour des métiers, fora, journées de carrière, journées portes ouvertes, etc.).
- Élaborer des rapports de synthèse mensuels sur les activités d'insertion.
- Faire toute tâche qui lui est confiée dans le cadre de ses compétences.

**Relations fonctionnelles du poste**

Sous la direction du directeur du CIFOP. Le/la chargé(e) d'insertion travaille en collaboration avec le directeur des études, le surveillant général et la CAI.

**Indicateurs de performance et livrables**

1. Une base des sortants stabilisée.
2. Le démarchage d'au moins 7 entreprises pour le placement en stage des apprenants et la signature d'au moins trois conventions.
3. La détection d'un rôle modèle chaque trimestre parmi les anciens du CIFOP.
4. Une amélioration de 5 % du taux d'insertion des sortants (taux d'insertion = 100 × nombre de sortants en emploi / nombre total de sortants).
5. La participation à toutes les activités (et l'organisation de journées) liées à l'insertion des sortants.
6. L'organisation de séances de coaching chaque trimestre avec les futurs sortants.
7. Des rapports mensuels sur les activités d'insertion.
8. Des tendances semestrielles et annuelles du taux d'insertion du CIFOP.
9. Nombre de formations en entrepreneuriat et recherche d'emploi.

**Compétences requises pour le poste**

- Bonne connaissance de l'environnement socio-économique et des différents acteurs de la formation et de l'emploi.
- Bonne connaissance des méthodes et outils d'orientation et d'insertion professionnelle, bilan de compétences et techniques d'entretien et de recherche d'emploi.
- Maîtrise des techniques de l'entretien individuel.
- Maîtrise des techniques d'expression orale et écrite, NTIC, outils de bureautique (Word, Excel, PowerPoint, internet, etc.).
- Aptitude à gérer ses activités en fonction du flux et des priorités, à proposer des investigations nouvelles en tenant compte à la fois de l'activité du projet, des demandes individuelles et de l'environnement.
- Aptitude à sensibiliser et à susciter l'adhésion des différents acteurs au projet.
- Aptitude à entretenir et développer des réseaux de partenaires.
- Très bonnes capacités rédactionnelles.

**Moyens mis à disposition**

- Techniques : ressources documentaires, supports techniques.
- Matériels : selon le besoin exprimé.
- Accessoires de sécurité : selon le besoin exprimé.

### FP-23 | Animateur radio

**Intitulé du poste :** Reporter – animateur/animatrice

**Catégorie salariale :** contrat de prestation

**Rattachement hiérarchique :** le/la reporter – animateur(trice) est placé(e) sous l'autorité directe du directeur/de la directrice de la radio Niayes FM.

**Relations fonctionnelles**

- L'équipe technique.
- Les animateurs.
- L'ONG JED pour la production et la diffusion des contenus.

**Mission principale**

Le/la reporter – animateur(trice) a pour mission de produire et diffuser des contenus radiophoniques de qualité, d'animer des émissions, de présenter les journaux radio et de contribuer au développement des supports numériques (Web TV). Il/elle participe également à la diffusion des informations et activités de l'ONG JED auprès des communautés.

**Tâches principales**

- Réaliser des reportages terrain (interviews, micros-trottoirs, couvertures d'événements).
- Collecter, vérifier et traiter les informations locales.
- Rédiger des scripts et contenus adaptés au format radio.
- Monter les éléments audio (si compétence technique).
- Proposer des sujets en lien avec l'actualité locale et les thématiques de l'ONG JED.
- Animer des émissions interactives (débats, magazines, émissions thématiques).
- Présenter les journaux parlés et bulletins d'information.
- Assurer la conduite d'antenne selon la grille de programmation.
- Dynamiser l'antenne et favoriser la participation des auditeurs.
- Assurer la vulgarisation des projets et activités de l'ONG JED.
- Participer aux campagnes de sensibilisation (santé, environnement, citoyenneté, etc.).
- Couvrir les activités et événements organisés par JED.
- Contribuer à renforcer l'image et la notoriété de la radio et de l'ONG.
- Participer à la conception et à la mise en place de la Web TV.
- Contribuer à la production de contenus audiovisuels.
- Participer aux directs en ligne (si nécessaire).
- Collaborer à la stratégie digitale (réseaux sociaux, diffusion en ligne).

**Compétences nécessaires**

- Bonne maîtrise des techniques journalistiques (reportage, interview, rédaction).
- Bonne élocution et aisance à l'antenne.
- Capacité de rédaction en français (et langues locales souhaitées).
- Connaissance des outils d'enregistrement et de montage audio (atout).
- Notions en production audiovisuelle (atout).

**Horaires de travail convenus et obligations professionnelles**

- Horaires de travail : 8 heures par jour ouvré, conformément au règlement intérieur de JED.
- Disponibilité pour des déplacements fréquents sur le terrain.
- Respect des valeurs, du code de conduite, des politiques et procédures internes de JED.

### FP-24 | Responsable technique de projet

**Intitulé du poste :** Responsable technique (projet Eguilay)

**Rattachement hiérarchique :** le responsable technique du projet est placé sous l'autorité du Directeur exécutif.

**Relations fonctionnelles**

- Responsable programme et mobilisation des ressources.
- Responsable suivi-évaluation.
- Département administratif, financier et comptable.

**Mission principale**

Assurer la mise en œuvre technique efficace du projet, garantir l'atteinte des résultats et indicateurs définis dans le cadre logique, assurer la qualité des données, le respect des normes techniques, environnementales et de redevabilité, et contribuer au renforcement de l'ancrage institutionnel et communautaire du projet et des programmes de JED.

**Tâches principales**

- Assurer la coordination technique globale du projet mis en œuvre, conformément aux orientations stratégiques de JED et aux exigences des partenaires techniques et financiers.
- Coordonner la réalisation des actions prévues et veiller à l'atteinte des résultats et objectifs des programmes de JED développés dans la zone d'intervention.
- Assurer la planification, la mise en œuvre et le suivi des activités liées au programme de JED.
- Gérer, encadrer et accompagner les équipes techniques, animateurs et volontaires mis à sa disposition.
- Assurer une présence permanente sur le site du projet et l'animation de l'équipe technique.
- Assurer le suivi technique de la production dans la chaîne de valeur agricole et proposer des mesures correctives en cas de difficultés.
- Participer à la conception, à l'adaptation et à la mise en œuvre des modules de formation technique liés à la chaîne de valeur agricole.
- Mobiliser les partenaires locaux et nationaux ainsi que les services techniques de l'État pour renforcer l'ancrage institutionnel du projet.
- Assurer la transmission régulière des informations techniques et opérationnelles à la direction et aux partenaires.
- Contribuer à l'élaboration de nouveaux projets et à la mise en œuvre d'initiatives de mobilisation de ressources.
- Élaborer les rapports techniques périodiques et annuels du projet.
- Vérifier la qualité des données collectées, leur cohérence et leur archivage, en lien avec le service suivi-évaluation.
- Assurer la sécurisation et la gestion des locaux, équipements et matériels mis à disposition du projet.
- Réaliser régulièrement l'inventaire du matériel et des productions, et tenir à jour les registres d'entrées et de sorties.
- Assurer un lien étroit entre le projet, les communautés villageoises et les autorités locales.
- Participer aux réunions techniques, cadres de concertation et activités institutionnelles de JED.

**Compétences nécessaires**

- Solides compétences techniques en agriculture, agroécologie, production durable et gestion de sites.
- Bonne maîtrise de la planification, de la coordination et du suivi de projets de développement.
- Connaissance des approches de gestion axée sur les résultats et des cadres logiques.
- Capacités avérées d'analyse, de synthèse et de rédaction de rapports techniques.
- Aptitude à encadrer des équipes pluridisciplinaires et à travailler avec les communautés rurales.
- Bonne maîtrise des outils informatiques courants (Word, Excel, outils de reporting).
- Sens de l'organisation, rigueur et autonomie.
- Bonnes capacités de communication, de leadership et de travail en équipe.

**Horaires de travail convenus et obligations professionnelles**

- Horaires de travail : 8 heures par jour ouvré, conformément au règlement intérieur de JED.
- Disponibilité pour des déplacements fréquents sur le terrain.
- Respect des valeurs, du code de conduite, des politiques et procédures internes de JED.

### FP-25 | Responsable des installations solaires et de la formation photovoltaïque

**Intitulé du poste :** Responsable des installations solaires et de la formation en électricité photovoltaïque

**Relation fonctionnelle :** le responsable est placé sous l'autorité du coordonnateur régional et collabore fonctionnellement avec le coordonnateur du projet Éclat, PAMA, ainsi qu'avec le directeur du CIFOP.

**Mission**

1. Facilitation des installations solaires
   - Coordonner et superviser l'installation des systèmes solaires photovoltaïques.
   - Assurer l'adéquation des équipements installés aux besoins des bénéficiaires.
2. Suivi et maintenance des installations
   - Mettre en place un plan de suivi et d'entretien des installations solaires.
   - Diagnostiquer les pannes et assurer les réparations nécessaires.
   - Former les bénéficiaires à l'utilisation et à l'entretien des équipements.
   - Effectuer des visites régulières pour contrôler la performance des systèmes installés.
3. Formation des jeunes au CIFOP en électricité photovoltaïque
   - Élaborer et dispenser des formations pratiques et théoriques.
   - Former et accompagner les étudiants dans l'apprentissage des techniques d'installation et de maintenance.
   - Mettre en place des évaluations pour mesurer les acquis.
   - Développer du matériel pédagogique et des supports de formation adaptés.
4. Sensibilisation aux normes de sécurité pendant les installations
   - Veiller au respect strict des normes de sécurité en vigueur.
   - Former les installateurs et bénéficiaires aux bonnes pratiques.
   - Effectuer des contrôles de conformité sur les installations.
   - Rédiger des guides et procédures de sécurité pour les équipes terrain.
5. Appui à la transition écologique
   - Promouvoir l'adoption des énergies renouvelables auprès des communautés.
   - Sensibiliser aux bénéfices environnementaux des installations solaires.
   - Contribuer à l'élaboration de stratégies pour une transition énergétique durable.
   - Participer à des campagnes de sensibilisation et d'éducation environnementale.
   - Accompagner les communautés dans l’utilisation et la compréhension des « senties vertes » (terme de la fiche d’origine, à préciser par les RH).
   - Assurer un appui aux initiatives locales liées à la promotion des énergies vertes.

**Compétences, horaires et catégorie :** non renseignés dans la fiche.

### FP-26 | Assistant chargé de projet

**Intitulé du poste :** Assistant(e) chargé(e) de projet

**Catégorie salariale :** non renseignée

**Rattachement hiérarchique :** l'assistant(e) chargé(e) de projet est placé(e) sous l'autorité du Directeur exécutif de l'ONG.

**Relations fonctionnelles**

- Coordinateur(trice) de la zone d'intervention.
- Responsable programme et mobilisation des ressources.
- Responsable suivi-évaluation.
- Département administratif, financier et comptable.

**Mission principale**

Appuyer la coordination opérationnelle du projet dans la zone d'intervention, en contribuant à la bonne exécution des activités, au suivi technique et financier, à la communication avec les partenaires institutionnels et les leaders locaux, ainsi qu'à la performance globale de l'équipe projet.

**Tâches principales**

- Contribuer à la représentation institutionnelle de l'organisation dans la région.
- Participer à l'élaboration de la planification opérationnelle du projet.
- Appuyer la mise en œuvre des activités prévues dans le PTA et les plans opérationnels périodiques.
- Contribuer à l'animation et au bon fonctionnement du bureau conformément aux règles de gestion en vigueur.
- Assister dans la supervision de l'équipe projet et veiller à son implication effective.
- Contribuer au suivi de la performance du personnel selon les outils d'évaluation internes.
- Appuyer la mise en place du système de volontariat dans la coordination de Thiès.
- Participer à la gestion efficace et transparente du matériel, des équipements et des ressources mis à disposition.
- Assurer la collecte, le traitement et l'analyse des données du projet.
- Participer à la rédaction des rapports techniques et financiers périodiques.
- Préparer des notes d'information et des rapports internes à l'attention de la Direction.
- Assurer une communication permanente et fluide avec les différents services (administration et finances, suivi-évaluation, programme, communication).
- Appuyer la coordination des réunions de planification, de suivi et de revue des activités.
- Participer aux initiatives de mobilisation de ressources et de recherche de financements.
- Veiller au respect des procédures internes, des engagements contractuels et des délais.
- Contribuer à instaurer une dynamique d'équipe favorisant la collaboration, la redevabilité et l'atteinte des résultats.

**Compétences nécessaires**

- Bonne maîtrise des outils de gestion de projets et de planification.
- Connaissance des procédures administratives et financières des ONG.
- Maîtrise des outils informatiques (Word, Excel, PowerPoint, outils collaboratifs).
- Excellentes capacités de communication, de négociation et de représentation institutionnelle.
- Capacité d'anticipation et de gestion des conflits.
- Leadership, sens de l'organisation et esprit d'équipe.
- Bilinguisme (atout).

**Horaires de travail convenus et obligations professionnelles**

- Horaires de travail : 8 heures par jour ouvré, conformément au règlement intérieur de JED.
- Disponibilité pour des déplacements fréquents sur le terrain.
- Respect des valeurs, du code de conduite, des politiques et procédures internes de JED.

### FP-27 | Assistant de projet

**Intitulé du poste :** Assistant de projet

**Catégorie salariale :** non renseignée

**Relation fonctionnelle :** l'assistant de projet est chargé de participer à la mise en œuvre du projet. Il est placé sous l'autorité du chargé de projet.

**Mission**

- Assister le chargé de projet dans la mise en œuvre des activités du projet.
- Tenir la caisse du projet.
- Assurer une exécution correcte des décisions et orientations déclinées par le chargé de projet.
- Veiller au respect des contraintes et obligations du projet pour l'atteinte des indicateurs assignés.

**Principales tâches**

- Veiller à la qualité des pièces comptables et des données.
- Participer à la mise en œuvre du projet.
- Participer à la planification et à la mise en œuvre des activités du projet.
- Faciliter à la comptabilité le suivi financier du projet en collectant et transmettant toutes les pièces comptables du projet.
- Assurer l'analyse des données du projet.
- Informer régulièrement le chargé du projet sur l'évolution des indicateurs.
- Faciliter l'élaboration des rapports techniques et financiers.

**Compétences nécessaires**

- Compétences en finance.
- Capacité à collecter et archiver des données.
- Capacité de communication et de représentation de la structure partout où de besoin.
- Capacité d'organisation.

**Horaires de travail convenus :** 40 h hebdomadaires du lundi au vendredi.

### FP-28 | Chargé de projet

**Intitulé du poste :** Chargé(e) de projet

**Catégorie salariale :** non renseignée

**Rattachement hiérarchique :** le/la chargé(e) de projet est placé(e) sous l'autorité du Directeur exécutif de l'ONG.

**Relations fonctionnelles**

- Responsable programme et mobilisation des ressources.
- Responsable suivi-évaluation.
- Département administratif, financier et comptable.

**Mission principale**

Assurer la coordination opérationnelle du projet dans la zone d'intervention, en veillant à la bonne exécution des activités, à la qualité du suivi technique et financier, à la communication avec les partenaires institutionnels et les leaders locaux, ainsi qu'à la performance globale de l'équipe projet placée sous sa responsabilité.

**Tâches principales**

- Assurer une bonne représentation de JED dans la région et promouvoir son positionnement stratégique.
- Élaborer la planification opérationnelle du projet dans la zone d'intervention.
- Mettre en œuvre les activités prévues dans le PTA et les PO périodiques.
- Assurer l'animation du bureau et son fonctionnement selon les règles de gestion édictées par la direction exécutive et les textes de base de JED.
- Manager l'équipe placée sous sa responsabilité en veillant à son efficacité, son assiduité et sa totale implication dans la poursuite des résultats escomptés.
- Assurer la gestion efficace et transparente du matériel, des équipements et des ressources mis à sa disposition dans le respect des procédures de JED.
- Assurer une communication permanente et fluide avec les différents services de la direction exécutive (administration et finances, suivi, programme, communication).
- Assurer la collecte, le traitement, l'analyse et la rédaction des rapports périodiques en relation avec les responsables centraux.
- Coordonner les réunions de planification, de suivi et de revue des activités du projet.
- Préparer des notes d'information et des rapports internes à l'attention de la Direction.
- Participer aux initiatives de mobilisation de ressources et de recherche de financements.
- Assurer le suivi de la performance du personnel du projet, conformément aux outils d'évaluation du personnel de JED.
- Veiller au respect des procédures internes de JED, des engagements contractuels et des délais.
- Mettre en place et animer une dynamique d'équipe favorisant la collaboration, la redevabilité et l'atteinte des résultats.

**Compétences nécessaires**

- Bonne maîtrise des outils de gestion de projets et de planification.
- Connaissance des procédures administratives et financières des ONG.
- Maîtrise des outils informatiques (Word, Excel, PowerPoint, outils collaboratifs).
- Excellentes capacités de communication, de négociation et de représentation institutionnelle.
- Capacité d'anticipation et de gestion des conflits.
- Leadership, sens de l'organisation et esprit d'équipe.
- Bilinguisme (atout).

**Horaires de travail convenus et obligations professionnelles**

- Horaires de travail : 8 heures par jour ouvré, conformément au règlement intérieur de JED.
- Disponibilité pour des déplacements fréquents sur le terrain.
- Respect des valeurs, du code de conduite, des politiques et procédures internes de JED.

## 10. Versions écartées

Ces fiches existent dans SharePoint mais ne sont pas chargées. Les RH diront s'il faut en garder une à la place de la version retenue.

| Poste | Version écartée | Raison |
| --- | --- | --- |
| Coordonnateur de projet | Trois autres versions, dont une propre à un projet de lutte contre le VIH/sida | Versions plus anciennes ou propres à un projet. L'une indique la catégorie 9B |
| Responsable suivi-évaluation de projet | Version courte (« Charg.suivieval ») | FP-01 est plus complète |
| Responsable pédagogique | Version antérieure du CREPE | FP-17 est plus récente |
| Stagiaire en suivi-évaluation | Version antérieure (« stag suivi 1 ») | FP-02 est plus récente |
| Animateur de projet | Variante d'un projet, avec visites à domicile et accompagnement aux soins | FP-20 est la version générale |
| Responsable technique de projet | Version de travail | FP-24 est la version marquée « OK » |
| — | Fiche de répartition des tâches du projet Eguilay | Pas une fiche de poste |
