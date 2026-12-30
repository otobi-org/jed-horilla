# Revue du plan au 30 décembre 2026

Fin de la semaine 5 du plan (le cahier date du 27 novembre 2026). Comparaison du cahier des charges du projet (`docs/cahier-projet.md`) avec le dépôt et la base en service. Les chiffres viennent de comptages en lecture seule ; aucune donnée personnelle n'est reprise ici.

## En bref

- Les congés sont en service avant le jalon des phases précédentes : L3 est en avance, mais L0, L1 et L2 n'ont pas atteint leur critère d'acceptation. Le cahier dit qu'un jalon manqué décale la suite.
- Le dossier du personnel n'a pas son module `jed_socle` (numéros IPRES et CSS, parts, catégorie, statut cadre, alertes CDD). La paie (L4) en dépend.
- L'essai de la paie (L0) n'a pas été fait : les constats « à tester » du cahier restent des hypothèses.
- Trois écarts au socle demandent une décision rapide : un dépôt public au lieu d'un dépôt privé, aucune sauvegarde automatique hors de la machine, un seul serveur qui sert à la fois au développement, au test et à la production.
- Avec 93 jours estimés pour les lots L4 à L15 non commencés, une bascule de la paie sur janvier 2028 paraît plus réaliste qu'en cours d'année 2027, et elle évite la reprise des cumuls. Décision du commanditaire.

## Calendrier prévu

| Phase | Semaines | Dates (semaine 1 = 27 novembre 2026) | Lots |
| --- | --- | --- | --- |
| 0 Essai | 1 à 2 | 27 nov. au 10 déc. 2026 | L0 |
| 1 Socle et dossier du personnel | 3 à 7 | 11 déc. 2026 au 14 janv. 2027 | L1, L2 |
| 2 Vie de l'employé | 8 à 10 | 15 janv. au 4 févr. 2027 | L3 |
| 3 Moteur de paie | 11 à 18 | 5 févr. au 1er avr. 2027 | L4, L5, L6 |
| 4 Déclarations et analytique | 19 à 24 | 2 avr. au 13 mai 2027 | L7, L8 |
| 5 Paie en double | 25 à 36 | 14 mai au 5 août 2027 | L9, puis L11 à L14 |
| 6 Consolidation | 37 à 41 | 6 août au 9 sept. 2027 | L10, L15 |

Le travail a eu lieu du 27 novembre au 11 décembre, puis le 30 décembre.

## État des lots

| Lot | État | Ce qui est fait | Ce qui manque pour le critère d'acceptation |
| --- | --- | --- | --- |
| L0 Essai | Non fait | Horilla installé, en service, mis à jour en 2.5.0 | Rapport d'essai ; quatre bulletins de référence ; plafonds, part patronale, prorata, bulletin sur mobile vérifiés ; choix entre formule Python et `jed_paie_sn` |
| L1 Socle technique | Partiel | Dépôt Git ; installation manuelle avec HTTPS sur un domaine de JED ; mise en service décrite dans `CLAUDE.md` et `docs/procedures/reglages-jed.md` ; un dump restauré à blanc le 11 décembre ; catalogue français de Horilla sans libellé manquant | Dépôt privé ; trois environnements ; procédures écrites de déploiement et de restauration ; sauvegarde quotidienne hors de la machine (TR-06) ; écrans nouveaux de la 2.5.0 en anglais ; filtre des courriels (`lot-L1/courriels-adresses-provisoires`) non fusionné |
| L2 Dossier du personnel | Partiel | 1 société, 14 départements, 72 postes ; 184 agents et 105 contrats repris ; 28 fiches de poste (ajout hors cahier) ; 10 politiques et 5 types de sanction (DP-09), non publiés | Module `jed_socle` (DP-02 à DP-05) ; DP-06 ; DP-10 ; coordonnées bancaires (aucune) ; dates d'entrée (80 agents actifs sans), responsables (61), postes (5) ; module `jed_reprise`, qui a servi à la reprise, non fusionné ; contrôle des dossiers par les RH ; parts justes sur 20 dossiers |
| L3 Congés, demandes, documents | Partiel, congés en service | Jours fériés 2026 à 2028 ; 11 types de congé ; circuit à plusieurs niveaux ; soldes attribués au 1er janvier 2027 ; reliquat antérieur saisi par les RH | Salarié pilote sur mobile (TR-02) ; notifications du circuit (`lot-L3/conges-approbation`) ; notes de frais (CD-05), avances (CD-06), autres circuits (CD-07) ; documents (DO-01 à DO-03) ; majorations (CD-02) non lancées ; groupe « RH » vide |
| L4 à L15 | Non commencés | — | 93 jours estimés par le cahier ; `docs/cahier-paie.md` et `tests/cas_reference/` absents |

## Écarts au socle à trancher

1. **Dépôt public.** `otobi-org/jed-horilla` est une copie publique (fork) du dépôt de Horilla ; GitHub ne permet pas de rendre privée une copie d'un dépôt public. Le cahier demande un dépôt privé. Y sont lisibles aujourd'hui : référentiels internes (éthique et discipline, fiches de poste, règles de congés), journaux, procédures, noms de serveur et chemins de sauvegarde. Aucun secret ni donnée personnelle n'y a été trouvé (recherche du 30 décembre). Proposition : créer un dépôt privé de JED, y pousser toutes les branches, garder Horilla comme dépôt amont, puis supprimer ou vider la copie publique. À faire avant le cahier de paie et les tables de paie.
2. **Sauvegardes.** Aucune tâche automatique : seulement des dumps manuels sur la même machine que la base. Depuis le 1er janvier, la base porte les soldes et les demandes de congé réels. Proposition : dump quotidien de la base et de `media` vers un stockage Azure distinct, avec un essai de restauration écrit.
3. **Environnements.** Le répertoire servi est aussi celui où l'on développe : une branche de tâche ouverte par erreur y modifie le code servi au prochain redémarrage. Le cahier prévoit un poste de développement, un test et une production. Proposition : au minimum, une instance de test séparée (autre base, autre répertoire, autre service) avant la phase de paie, où la recette se fera sur des salaires réels.
4. **Installation sans conteneur.** Écart au cahier (« en conteneurs »), choisi par le chef de projet ; aucune décision écrite dans `docs/decisions/`.

## Suite proposée

Dans cet ordre, avant toute paie :

1. Décisions du socle : dépôt privé, sauvegardes, environnement de test.
2. Terminer L2 : fiche puis plan de `jed_socle` ; fusion de `jed_reprise` ; complétude des dossiers par les RH (dates d'entrée, responsables, banque, numéros IPRES et CSS) ; contrôle des dossiers ; parts sur 20 dossiers.
3. Faire L0 côté paie : exporter le cahier de paie dans `docs/cahier-paie.md` ; nommer le référent paie ; écrire les quatre cas de référence fictifs ; vérifier plafonds, part patronale, prorata et bulletin ; trancher formule Python ou `jed_paie_sn`.
4. En parallèle, finir L3 : notifications du circuit (reporter la branche sur la 2.5.0), salarié pilote sur mobile, documents, notes de frais et avances.
5. Puis L4 à L6, au rythme des validations du comptable.

## Date de bascule de la paie

Le plan donne une paie en double de mi-mai à début août 2027 et une bascule vers août ou septembre : en cours d'année, donc avec reprise des cumuls depuis janvier. Avec L0 et L2 à finir et 93 jours de lots non commencés (environ 31 semaines à trois jours par semaine), la phase de paie démarrerait au mieux en février et la paie en double au mieux en juin. Deux options pour le commanditaire :

- **Bascule en cours d'année 2027** : plus tôt, mais reprise et contrôle des cumuls de chaque salarié, et peu de marge.
- **Bascule sur la paie de janvier 2028** (recommandée) : paie en double d'octobre à décembre 2027, pas de reprise de cumuls, marge de plusieurs mois pour les jalons du comptable.

## Questions ouvertes du cahier

Leur réponse n'est pas dans le dépôt ; à confirmer par le chef de projet :

- Commanditaire à la direction et référent paie.
- Production actuelle de la paie et fiabilité de ses bulletins comme référence.
- Jours par semaine réellement disponibles pour le développement (le plan en suppose trois).
- Crédits Azure pour les ONG et administrateur de l'abonnement.
- Version d'Odoo et plan analytique par projet et bailleur.
- Règle de répartition exigée par les bailleurs.
- Règles de l'IPM et taux d'accident du travail.
- Mode de paiement des temporaires.
- Mois de bascule de la paie.

## À mettre à jour

- `CLAUDE.md`, tableau « Organisation du dépôt » : les modules en place sont `jed_config`, `jed_conges`, `jed_fiches_poste` et `jed_politiques` ; `jed_socle`, `jed_paie_sn` et les autres sont à créer.
- Fiches de lot : seules L2 et L3 ont des plans ; aucune fiche n'existe pour L0, L1 ni L4.

## Limites de cette revue

- Le document de lancement du 2 décembre 2026, qui fixe l'ordre de travail, n'a pas été lu (non exporté) : s'il a modifié l'ordre du cahier, cette revue est à corriger.
- Le cahier de paie n'a pas été lu.
- L'état de chaque exigence est tiré du dépôt, des journaux et de comptages ; aucun écran n'a été ouvert dans un navigateur.
