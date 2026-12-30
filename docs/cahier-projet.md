# JED — Cahier des charges du projet SIRH sur Horilla

27 novembre 2026. Exporté le 30 décembre 2026 depuis le document de référence (https://claude.ai/artifact/XttymZ9QqhVmKz6YPpbuje), qui fait foi. Mention de l'auteur retirée (règle 4 de `CLAUDE.md`) ; le graphique du plan d'implémentation n'est pas exporté.

## Objet et périmètre

Le projet consiste à doter JED d'un système de gestion des ressources humaines complet, construit sur le logiciel libre Horilla et étendu avec Claude Code, pour un coût récurrent proche de zéro.

| Élément | Décision |
| --- | --- |
| Base technique | Horilla HR, version 2.4.0, branche stable 2.0 |
| Cible de référence | dossier du personnel, recrutement, performance, documents, demandes et validations, temps, paie |
| Ajouts propres à JED | Déclarations IPRES, CSS et DGID ; ventilation des salaires par projet et bailleur ; écriture comptable vers Odoo |
| Population | Environ 150 personnes, permanents et temporaires, sur plusieurs sites |
| Utilisateurs | Environ 5 gestionnaires au quotidien ; tous les salariés en libre-service sur mobile |
| Hébergement | Machine virtuelle Azure, financée par les crédits accordés aux ONG |
| Mode de réalisation | Développement interne avec Claude Code, par lots, du plus prioritaire au moins prioritaire |

### Ce que le projet doit livrer

1. Un dossier du personnel unique, source des autres modules.
2. Une paie conforme au droit sénégalais, avec bulletins, déclarations et écritures comptables par projet.
3. Le libre-service des salariés : congés, demandes, documents, bulletins, pointage.
4. Les modules de recrutement, d'évaluation et de formation, dans un second temps.
5. Une documentation et des tests suffisants pour qu'une autre personne puisse reprendre l'outil.

### Document associé

Les règles de calcul de la paie, les barèmes, les échéances déclaratives et les cas de test figurent dans le cahier « JED — Cahier des charges paie et obligations sociales (Sénégal) ». Le présent document ne les répète pas : il décrit le projet, les écarts et le plan. Les réserves de validation par un comptable qui y sont listées restent entières.

## Ce que Horilla contient réellement

L'examen du code source montre un outil plus avancé en paie que ne le laissait penser sa documentation publique : rubriques à formules, plafonds, parts patronales et lots de paie existent déjà. En revanche, il n'y a ni règles sénégalaises, ni déclarations, ni aucune notion de projet comptable ou de bailleur dans la paie.

Cet examen porte sur le dépôt public de Horilla, version 2.4.0, dernier changement du 10 novembre 2026. Le code a été lu, pas exécuté : chaque constat reste à confirmer sur un site d'essai.

### Fiche technique

| Point | Constat |
| --- | --- |
| Technologie | Python 3.12, Django 5.2, image Docker officielle |
| Licence | LGPL 2.1 |
| Branches | 2.0 stable, dev/v2.0 pour le développement ; la version 1 n'est plus maintenue activement |
| Tests fournis | Environ 48 000 lignes de tests, dont 64 fichiers pour la paie |
| Traduction française | Environ 9 400 libellés, dont près de 900 non traduits |
| Interface de programmation | API par module, dont une dédiée à l'application mobile |
| Champs personnalisés | Ajout de champs texte, nombre, date ou fichier sans programmer |

### Modules présents

| Module | Ce que le code contient |
| --- | --- |
| Personnel | Fiche salarié avec situation matrimoniale et nombre d'enfants, informations de poste, coordonnées bancaires, notes, actions disciplinaires, politiques internes |
| Organisation | Sociétés, départements, postes, types d'employé, équipes et horaires, rotations, jours fériés, annonces, validations à plusieurs niveaux |
| Congés | Types de congé paramétrables, soldes, report, remise à zéro mensuelle ou annuelle, congés monnayables, demandes et validations |
| Présence | Pointage, heures supplémentaires avec validation, retards, appareils biométriques, géorepérage et reconnaissance faciale en option |
| Paie | Contrats, rubriques de gains et de retenues à formules, structures de salaire, lots de paie, ajustements, prêts, remboursements, tranches d'impôt |
| Projets | Projets, tâches et feuilles de temps par salarié |
| Documents | Demandes de documents, dépôt, validation, date d'expiration avec rappel |
| Recrutement | Offres, étapes, candidats, entretiens, questionnaires, CV, viviers de compétences, lien LinkedIn |
| Intégration et départ | Parcours d'arrivée par étapes et tâches, portail candidat, démission, préavis, tâches de sortie |
| Performance | Objectifs et résultats clés, évaluations à 360 degrés, retours anonymes, réunions |
| Support interne | Tickets, catégories, foire aux questions |
| Matériel | Inventaire, affectations, demandes |
| Rapports | Modèles, vues enregistrées, export, envoi programmé par courriel |
| Administration | Journal d'audit, import de données par tableur, sauvegardes, automatisations de courriels |

### La paie, en détail

| Capacité | Présente | Remarque pour le Sénégal |
| --- | --- | --- |
| Rubrique avec code, ordre de calcul et formule | Oui | Permet de chaîner brut, bases et cotisations |
| Montant maximum par rubrique | Oui | Un plafond de base se traduit en plafond de montant |
| Taux ou formule de part patronale | Oui | À tester pour les cotisations sans part salariale |
| Conditions d'application | Oui | Par département, poste, champ du salarié, tranche de montant |
| Paliers d'heures avec multiplicateur | Oui | Base des majorations d'heures supplémentaires |
| Prorata des mois incomplets | Oui | À tester pour les journaliers |
| Tranches d'impôt annuelles par statut fiscal | Oui | Le barème progressif se saisit sans code |
| Abattement en montant fixe avant barème | Oui | Insuffisant : l'abattement sénégalais est un pourcentage plafonné |
| Remise d'impôt sous un seuil de revenu | Oui | Conçue pour l'Inde, ne correspond pas à la réduction familiale |
| Formule Python pour l'impôt | Oui, désactivée par défaut | Voie possible pour la réduction familiale |
| Modèles fiscaux prêts à l'emploi | Inde, États-Unis, Royaume-Uni | Aucun pour le Sénégal |
| Lots de paie avec compteurs et totaux | Oui | Brut, retenues, net et coût employeur par lot |
| Prêts et avances retenus sur salaire | Oui | — |
| Bulletin en PDF | Oui | Modèle générique à adapter |
| États déclaratifs | Non | À développer |
| Centre de coût, projet ou bailleur sur la paie | Non | À développer |
| Écriture comptable | Non | À développer |

### Conséquence

Cet examen corrige l'évaluation faite avant lecture du code, qui classait presque toute la paie en programmation. En réalité, les cotisations plafonnées et le barème se paramètrent ; le développement se concentre sur l'abattement, la réduction pour charges de famille, la TRIMF selon les parts, les déclarations et l'analytique.

## Cible fonctionnelle et écarts

Sur 81 exigences, Horilla en couvre d'origine ou par simple paramétrage près de la moitié (38). Le développement se concentre sur trois domaines : la fiscalité sénégalaise, les déclarations et l'analytique par projet.

Lecture des tableaux :

- Action : Garder (utilisable tel quel), Paramétrer (configuration sans code), Améliorer (modifier ou étendre l'existant), Développer (fonction nouvelle), Écarter (hors périmètre).
- Priorité : P1 indispensable à la mise en service, P2 nécessaire dans l'année, P3 souhaitable.
- Horilla : constat tiré de la lecture du code. Frappe HR : connaissance générale du produit, non vérifiée dans le code, donnée à titre de comparaison.

### Dossier du personnel

| Réf. | Exigence | Horilla | Frappe HR | Action | Priorité |
| --- | --- | --- | --- | --- | --- |
| DP-01 | Fiche complète : identité, contacts, poste, banque | Présent | Présent | Garder | P1 |
| DP-02 | Matricule, pièce d'identité, numéros IPRES et CSS | Absent, champs personnalisés possibles | Champs personnalisés | Paramétrer | P1 |
| DP-03 | Situation familiale détaillée et calcul des parts fiscales et TRIMF | Partiel : statut matrimonial et nombre d'enfants | Partiel | Développer | P1 |
| DP-04 | Contrats : type, essai, renouvellements, alertes sur les limites du CDD | Partiel : contrat et date de fin | Présent | Améliorer | P1 |
| DP-05 | Catégorie, échelon, statut cadre ou non-cadre | Absent | Partiel | Développer | P1 |
| DP-06 | Affectation à un ou plusieurs projets et bailleurs, en pourcentage | Absent | Présent | Développer | P1 |
| DP-07 | Organisation : sites, départements, responsables | Présent | Présent | Paramétrer | P1 |
| DP-08 | Reprise initiale par tableur | Présent | Présent | Garder | P1 |
| DP-09 | Sanctions disciplinaires | Présent | Partiel | Garder | P2 |
| DP-10 | Historique des changements de poste et de salaire | Partiel : journal d'audit | Présent | Améliorer | P2 |

### Paie

| Réf. | Exigence | Horilla | Frappe HR | Action | Priorité |
| --- | --- | --- | --- | --- | --- |
| PA-01 | Rubriques de gains et de retenues | Présent | Présent | Paramétrer | P1 |
| PA-02 | Prime d'ancienneté automatique | Formule, à tester | Formule | Paramétrer | P1 |
| PA-03 | IPRES général et cadres, plafonnés | Présent : plafond de montant | Formule | Paramétrer | P1 |
| PA-04 | CSS et CFCE, entièrement patronales | Part patronale présente, à tester | Présent | Paramétrer | P1 |
| PA-05 | IPM selon les règles de l'institution | Présent | Présent | Paramétrer | P1 |
| PA-06 | Abattement de 30 % plafonné | Absent : montant fixe seulement | Formule | Développer | P1 |
| PA-07 | Barème progressif annuel | Présent | Présent | Paramétrer | P1 |
| PA-08 | Réduction pour charges de famille | Absent | Absent | Développer | P1 |
| PA-09 | TRIMF par tranche et par parts | Partiel : conditions par tranche | Formule | Développer | P1 |
| PA-10 | Tables de taux et plafonds datées | Absent | Partiel | Développer | P1 |
| PA-11 | Bulletin au format sénégalais, avec cumuls annuels | Partiel : modèle générique | Partiel | Améliorer | P1 |
| PA-12 | Paie des journaliers et des mois incomplets | Prorata présent, à tester | Présent | Paramétrer | P1 |
| PA-13 | Lots de paie, validation distincte de la préparation, clôture | Présent : lots et statuts | Présent | Améliorer | P1 |
| PA-14 | Livre de paie et état de paiement par banque et mobile money | Partiel : exports | Partiel | Développer | P1 |
| PA-15 | Heures supplémentaires majorées | Présent : paliers d'heures | Partiel | Paramétrer | P2 |
| PA-16 | Avances et prêts retenus sur salaire | Présent | Présent | Garder | P2 |
| PA-17 | Régularisation annuelle de l'impôt | Absent | Absent | Développer | P2 |
| PA-18 | Solde de tout compte et indemnités de rupture | Partiel : parcours de départ | Partiel | Développer | P2 |
| PA-19 | Simulateur de budget salarial | Absent | Absent | Écarter | — |

### Déclarations

| Réf. | Exigence | Horilla | Frappe HR | Action | Priorité |
| --- | --- | --- | --- | --- | --- |
| DE-01 | État mensuel DGID : impôt, TRIMF, CFCE | Absent | Absent | Développer | P1 |
| DE-02 | États mensuels IPRES et CSS, export pour la plateforme | Absent | Absent | Développer | P1 |
| DE-03 | États annuels DGID et IPRES | Absent | Absent | Développer | P2 |
| DE-04 | Contrôle de concordance entre bulletins, mensuel et annuel | Absent | Absent | Développer | P2 |
| DE-05 | Calendrier des échéances avec rappels | Absent | Absent | Développer | P2 |
| DE-06 | Archivage des accusés et quittances par période | Absent | Partiel | Développer | P2 |

### Analytique ONG et lien avec Odoo

| Réf. | Exigence | Horilla | Frappe HR | Action | Priorité |
| --- | --- | --- | --- | --- | --- |
| ON-01 | Référentiel des projets et bailleurs aligné sur Odoo | Partiel : projets sans code comptable | Présent | Développer | P1 |
| ON-02 | Clé de répartition mensuelle par salarié | Absent | Partiel | Développer | P1 |
| ON-03 | Ventilation du coût complet employeur | Absent | Présent | Développer | P1 |
| ON-04 | Écriture comptable importable dans Odoo | Absent | Absent | Développer | P1 |
| ON-05 | Feuilles de temps par projet, validées | Présent : feuilles de temps avec statut | Présent avec ERPNext | Améliorer | P2 |
| ON-06 | Clé calculée à partir des temps validés | Absent | Absent | Développer | P2 |
| ON-07 | Masse salariale par projet et bailleur, face au budget | Absent | Paramétrage | Développer | P2 |
| ON-08 | Provisions de congés et de fin de contrat | Absent | Absent | Développer | P3 |

### Congés et demandes

| Réf. | Exigence | Horilla | Frappe HR | Action | Priorité |
| --- | --- | --- | --- | --- | --- |
| CD-01 | Types de congé, acquisition mensuelle, maternité | Présent | Présent | Paramétrer | P1 |
| CD-02 | Majoration de congés pour ancienneté | À vérifier | Présent | Améliorer | P2 |
| CD-03 | Validation à plusieurs niveaux | Présent | Présent | Paramétrer | P1 |
| CD-04 | Jours fériés sénégalais, fêtes mobiles comprises | Présent, à saisir chaque année | Présent | Paramétrer | P1 |
| CD-05 | Notes de frais et remboursements | Présent | Présent | Paramétrer | P2 |
| CD-06 | Demandes d'avance et de prêt | Présent | Présent | Paramétrer | P2 |
| CD-07 | Autres circuits : ordre de mission, demande de matériel | Partiel : tickets et matériel | Présent | Améliorer | P3 |
| CD-08 | Valorisation du solde de congés en francs | Partiel : congés monnayables | Partiel | Développer | P3 |

### Temps et présence

| Réf. | Exigence | Horilla | Frappe HR | Action | Priorité |
| --- | --- | --- | --- | --- | --- |
| TP-01 | Plannings, équipes, rotations | Présent | Présent | Paramétrer | P2 |
| TP-02 | Pointage sur mobile avec géorepérage | Présent, en option | Présent | Paramétrer | P2 |
| TP-03 | Heures supplémentaires validées, reprises en paie | Présent | Partiel | Paramétrer | P2 |
| TP-04 | Appareils biométriques | Présent | Partiel | Paramétrer | P3 |
| TP-05 | Pointage par QR code | Absent | Absent | Écarter | — |

### Documents

| Réf. | Exigence | Horilla | Frappe HR | Action | Priorité |
| --- | --- | --- | --- | --- | --- |
| DO-01 | Documents rattachés au dossier du salarié | Présent | Présent | Garder | P1 |
| DO-02 | Demandes de documents avec validation | Présent | Absent | Garder | P2 |
| DO-03 | Échéances et rappels : pièces, habilitations | Présent | Partiel | Paramétrer | P2 |
| DO-04 | Génération d'attestations, certificats et contrats depuis des modèles | Partiel : modèles de courriel | Présent | Développer | P2 |
| DO-05 | Signature électronique | Absent | Absent | Écarter | — |

### Recrutement, intégration et départ

| Réf. | Exigence | Horilla | Frappe HR | Action | Priorité |
| --- | --- | --- | --- | --- | --- |
| RE-01 | Offres, étapes, candidats, entretiens | Présent | Présent | Paramétrer | P3 |
| RE-02 | Tri et notation des CV | Présent | Absent | Garder | P3 |
| RE-03 | Conversion du candidat retenu en salarié | Présent | Présent | Garder | P3 |
| RE-04 | Parcours d'intégration | Présent | Présent | Paramétrer | P3 |
| RE-05 | Parcours de départ : préavis, tâches, restitutions | Présent | Présent | Paramétrer | P2 |

### Performance, formation et carrières

| Réf. | Exigence | Horilla | Frappe HR | Action | Priorité |
| --- | --- | --- | --- | --- | --- |
| PF-01 | Objectifs et entretiens périodiques | Présent | Présent | Paramétrer | P3 |
| PF-02 | Évaluation à 360 degrés | Présent | Partiel | Garder | P3 |
| PF-03 | Plan de formation, sessions, présences, évaluation | Absent | Présent | Développer | P3 |
| PF-04 | Référentiel de compétences et écart attendu contre acquis | Absent | Partiel | Développer | P3 |
| PF-05 | Promotions et mobilités tracées | Absent | Présent | Développer | P3 |

### Fonctions transversales

| Réf. | Exigence | Horilla | Frappe HR | Action | Priorité |
| --- | --- | --- | --- | --- | --- |
| TR-01 | Interface entièrement en français | Partiel : près de 900 libellés manquants | Partiel | Améliorer | P1 |
| TR-02 | Libre-service salarié sur mobile | Présent : application et API | Présent : application web | Garder | P1 |
| TR-03 | Bulletin consultable par le salarié | À vérifier sur mobile | Présent | Améliorer | P1 |
| TR-04 | Droits par rôle, séparation des tâches | Présent | Présent | Paramétrer | P1 |
| TR-05 | Journal des modifications | Présent | Présent | Garder | P1 |
| TR-06 | Sauvegardes externalisées | Partiel : local et Google Drive | — | Améliorer | P1 |
| TR-07 | Rapports et tableaux de bord RH | Présent | Présent | Paramétrer | P2 |
| TR-08 | Annonces internes | Présent | Absent | Garder | P3 |
| TR-09 | Connexion avec le compte Microsoft 365 | À vérifier : module Outlook en option | — | Améliorer | P3 |
| TR-10 | Assistant d'intelligence artificielle | Absent | Absent | Écarter | — |

### Bilan des écarts

| Action | Nombre d'exigences | Principaux sujets |
| --- | --- | --- |
| Garder | 12 | Fiche salarié, documents, recrutement, mobile, audit |
| Paramétrer | 26 | Rubriques et cotisations, congés, validations, temps, rôles |
| Améliorer | 11 | Contrats, bulletin, lots de paie, traduction, sauvegardes |
| Développer | 28 | Fiscalité, déclarations, analytique, Odoo, fin de contrat, formation |
| Écarter | 4 | Simulateur, QR code, signature électronique, assistant |

Par rapport à Frappe HR, Horilla part avec un retard net sur l'analytique par projet, la formation et les carrières, et une avance sur les demandes de documents, le tri des CV et les annonces. Sur la fiscalité sénégalaise et les déclarations, les deux outils sont au même point : tout est à construire.

## Architecture et règles de développement

La règle centrale est de ne pas modifier le cœur de Horilla : tout ce que JED ajoute vit dans des modules séparés, posés à côté. C'est ce qui permettra de suivre les nouvelles versions de Horilla sans perdre le travail accompli.

### Modules JED à créer

| Module | Rôle | Exigences couvertes |
| --- | --- | --- |
| jed_socle | Champs sénégalais du salarié, catégories, statut cadre, parts ; tables de paramètres datées | DP-02 à DP-05, PA-10 |
| jed_paie_sn | Fiscalité sénégalaise, jeu de rubriques, bulletin, livre de paie, états de paiement, fin de contrat | PA-06 à PA-18 |
| jed_declarations | États DGID, IPRES et CSS, calendrier, contrôles de concordance, archivage | DE-01 à DE-06 |
| jed_analytique | Projets et bailleurs, clés de répartition, ventilation, écriture pour Odoo, rapports | DP-06, ON-01 à ON-08 |
| jed_documents | Génération d'attestations, certificats et contrats | DO-04 |
| jed_talents | Formation, compétences, carrières | PF-03 à PF-05 |

### Règles de développement

1. Le cœur reste intact. Les modules JED se rattachent à Horilla par des liens entre tables et par les mécanismes d'extension de Django, sans réécrire ses fichiers.
2. Une retouche du cœur est une exception. Si elle est inévitable, elle est petite, isolée dans un correctif documenté, et proposée aux mainteneurs de Horilla pour ne plus avoir à la porter.
3. Aucun taux dans le code. Barèmes, plafonds, taux et échéances vivent dans des tables datées, modifiables depuis l'interface par un gestionnaire habilité.
4. Un test par règle. Chaque règle de paie est couverte par des cas chiffrés validés par le comptable, rejoués automatiquement à chaque modification.
5. Aucune donnée réelle dans le développement. Les tests et les échanges avec Claude Code utilisent des salariés fictifs ; les vrais bulletins ne servent qu'en recette, sur l'environnement de test.
6. Tout est versionné. Code, paramétrage exporté et documentation sont dans un dépôt Git privé de JED.

### Choix technique à trancher en phase d'essai

Pour l'abattement et la réduction familiale, deux voies existent. La première utilise la formule Python que Horilla accepte pour l'impôt, désactivée par défaut et à activer par un réglage. La seconde place le calcul dans jed_paie_sn, avec ses propres tables. La seconde est préférable si elle peut se brancher sans retoucher le cœur, car elle garde les taux hors du code ; l'essai doit le confirmer.

### Environnements

| Environnement | Usage | Données |
| --- | --- | --- |
| Poste de développement | Écriture et tests avec Claude Code | Fictives |
| Test, sur Azure | Recette par les gestionnaires et le comptable, paie en double | Copie anonymisée, puis réelles en recette de paie |
| Production, sur Azure | Usage quotidien | Réelles |

### Hébergement

- Une machine virtuelle Linux à 2 processeurs et 4 Go de mémoire, Horilla et sa base PostgreSQL en conteneurs.
- Accès en HTTPS sur un nom de domaine de JED.
- Sauvegarde quotidienne de la base et des fichiers vers un stockage Azure distinct, avec un essai de restauration par trimestre.
- Alerte de budget, puisque tout dépassement des crédits est débité sur la carte.
- La machine de test est éteinte hors des périodes de recette.

### Mises à jour de Horilla

- Suivre les versions publiées de la branche stable, jamais la branche de développement.
- Monter de version d'abord sur l'environnement de test, rejouer tous les tests JED, puis seulement passer en production.
- Ne jamais mettre à jour entre l'ouverture et la clôture d'une paie.

### Lien avec Odoo

Le premier palier est un fichier d'écriture mensuel, généré à la clôture de la paie et importé à la main dans Odoo. Une connexion automatique ne sera envisagée qu'une fois ce circuit stable, et seulement si le gain le justifie.

## Lots de développement

Le travail est découpé en seize lots, chacun livrable et vérifiable séparément, pour un total estimé à 118 jours de travail. Ces charges sont des ordres de grandeur pour une personne travaillant avec Claude Code ; elles n'incluent ni le temps du comptable ni celui des gestionnaires en recette.

| Lot | Contenu | Exigences | Dépend de | Critère d'acceptation | Jours |
| --- | --- | --- | --- | --- | --- |
| L0 Essai | Site d'essai, les quatre bulletins de référence, vérification des plafonds, de la part patronale, du prorata et du bulletin sur mobile | — | — | Rapport d'essai écrit ; décision de poursuivre sur Horilla | 5 |
| L1 Socle technique | Dépôt, trois environnements, déploiement, sauvegardes, traduction des écrans utilisés | TR-01, TR-06 | L0 | Une modification passe du poste à la production par une procédure écrite ; une restauration réussie | 6 |
| L2 Dossier du personnel | Module jed_socle, champs sénégalais, catégories, parts, contrats et alertes, rôles, reprise des dossiers | DP-01 à DP-10, TR-04, TR-05 | L1 | Tous les dossiers repris et contrôlés par les RH ; parts calculées justes sur 20 dossiers | 8 |
| L3 Congés, demandes, documents | Types de congé, validations, jours fériés, remboursements, demandes de documents, libre-service mobile | CD-01 à CD-07, DO-01 à DO-03, TR-02 | L2 | Un salarié pilote pose un congé sur mobile et le voit validé ; soldes repris justes | 6 |
| L4 Paramètres et rubriques | Tables datées, jeu de rubriques, cotisations plafonnées, ancienneté, IPM, journaliers | PA-01 à PA-05, PA-07, PA-10, PA-12, PA-16 | L2 | Brut et cotisations des cas de référence au franc près | 8 |
| L5 Fiscalité | Abattement, réduction pour charges de famille, TRIMF | PA-06, PA-08, PA-09 | L4 | Impôt et TRIMF des cas de référence au franc près ; concordance avec le barème mensuel de la DGID | 8 |
| L6 Bulletin et sorties | Bulletin, cumuls annuels, livre de paie, états de paiement, validation et clôture des lots | PA-11, PA-13, PA-14, TR-03 | L5 | Quinze bulletins réels reproduits et signés par le comptable | 7 |
| L7 Déclarations mensuelles | États DGID, IPRES et CSS, calendrier, archivage des accusés | DE-01, DE-02, DE-05, DE-06 | L6 | Totaux égaux à ceux des déclarations réellement déposées pour deux mois | 8 |
| L8 Analytique et Odoo | Projets et bailleurs, clés, ventilation, fichier d'écriture | DP-06, ON-01 à ON-04 | L6 | Écriture importée dans Odoo sans retouche ; total égal au coût employeur | 10 |
| L9 Paie en double et bascule | Recette mensuelle, corrections, formation des gestionnaires, procédures | — | L7, L8 | Deux mois consécutifs sans écart ; accord écrit de la direction | 10 |
| L10 Annuel et fin de contrat | États annuels, concordance, régularisation de l'impôt, solde de tout compte | DE-03, DE-04, PA-17, PA-18 | L9 | État annuel égal à la somme des mensuels ; trois départs simulés validés | 8 |
| L11 Temps | Plannings, pointage, heures supplémentaires, feuilles de temps, clé issue des temps, rapports par bailleur | TP-01 à TP-04, PA-15, ON-05 à ON-07 | L8 | Feuille de temps validée éditable pour un audit ; clé du mois recalculée | 8 |
| L12 Documents générés | Modèles d'attestations, de certificats et de contrats | DO-04 | L2 | Attestation de travail produite en un clic | 4 |
| L13 Recrutement, intégration, départ | Paramétrage des parcours et des modèles | RE-01 à RE-05 | L3 | Un recrutement mené de bout en bout dans l'outil | 5 |
| L14 Performance et talents | Entretiens, module jed_talents : formation, compétences, carrières | PF-01 à PF-05, DP-10 | L3 | Une campagne d'entretiens pilote ; un plan de formation saisi | 12 |
| L15 Provisions | Valorisation des congés, provisions de fin de contrat par projet | ON-08, CD-08 | L10 | Provision mensuelle rapprochée avec la comptabilité | 5 |

### Ordre et parallélisme

- L0 à L2 se suivent : rien ne peut commencer avant un dossier du personnel fiable.
- L3 d'un côté, L4 à L6 de l'autre, peuvent avancer en parallèle : les congés ne dépendent pas de la paie.
- L7 et L8 peuvent se chevaucher, et alimentent ensemble la paie en double.
- L12 à L14 sont indépendants de la paie et servent de travail de fond pendant les mois de paie en double.

### Contenu type d'une fiche de lot

Chaque lot fait l'objet d'une fiche écrite avant tout développement : objectif, exigences couvertes, règles métier, données concernées, écrans et états attendus, cas de test chiffrés, ce qui est exclu. C'est cette fiche qui est donnée à Claude Code, pas une consigne orale.

## Plan d'implémentation

Le projet s'étale sur environ 41 semaines, soit neuf à dix mois, à raison de trois jours de travail par semaine. Les salariés disposent du libre-service dès la dixième semaine ; la paie ne bascule qu'après deux mois de comparaison sans écart.

Chaque phase se termine par un jalon : tant qu'il n'est pas franchi, la suivante ne démarre pas. Seule la phase 5 fait avancer en parallèle des lots indépendants de la paie.

### Détail des phases

| Phase | Semaines | Lots | Ce qui est livré | Qui valide |
| --- | --- | --- | --- | --- |
| 0 Essai | 1 à 2 | L0 | Rapport d'essai et choix techniques | Chef de projet |
| 1 Socle et dossier du personnel | 3 à 7 | L1, L2 | Outil installé, dossiers repris | Responsable RH |
| 2 Vie de l'employé | 8 à 10 | L3 | Congés, demandes et documents en service | Responsable RH |
| 3 Moteur de paie | 11 à 18 | L4, L5, L6 | Bulletins conformes sur l'environnement de test | Comptable |
| 4 Déclarations et analytique | 19 à 24 | L7, L8 | États déclaratifs et écriture Odoo | Comptable |
| 5 Paie en double | 25 à 36 | L9, puis L11 à L14 en parallèle | Trois paies comparées ; temps, documents, recrutement et performance | Comptable et direction |
| 6 Consolidation | 37 à 41 | L10, L15 | États annuels, fin de contrat, provisions, transmission | Direction |

### Règles de conduite du plan

- Un jalon manqué décale la suite, il ne se contourne pas. C'est particulièrement vrai pour la validation des bulletins par le comptable.
- La paie actuelle reste la paie officielle jusqu'à la bascule. L'outil ne produit aucun bulletin remis à un salarié avant cette date.
- Une bascule en cours d'année suppose de reprendre les cumuls de chaque salarié depuis janvier, pour que l'impôt et les états annuels soient justes. Basculer sur la paie de janvier évite cette reprise.
- Le plan se révise à chaque jalon, avec les charges réellement constatées.

## Méthode de travail avec Claude Code

Claude Code écrit vite, mais ne connaît ni la paie sénégalaise ni les choix de JED : la qualité du résultat dépend de ce qu'on lui donne à lire et de ce qu'on vérifie derrière lui. La méthode tient en quatre habitudes.

### Préparer le dépôt

| Fichier ou dossier | Contenu |
| --- | --- |
| CLAUDE.md | Règles permanentes du projet : ne pas modifier le cœur de Horilla, aucun taux dans le code, tests obligatoires, conventions de nommage, commandes pour lancer les tests |
| docs/cahier-paie.md | Le cahier des charges de paie, exporté depuis le document associé |
| docs/lots/ | Une fiche par lot, rédigée avant le développement |
| docs/decisions/ | Les choix techniques et leurs raisons, un court fichier par décision |
| jed_*/ | Les modules JED, chacun avec ses tests |
| tests/cas_reference/ | Les bulletins de référence, sous forme de données fictives et de résultats attendus |

### Enchaînement pour chaque lot

1. Rédiger la fiche du lot et la faire relire par la personne du métier concernée.
2. Demander un plan à Claude Code avant toute écriture : fichiers touchés, tables créées, points de branchement dans Horilla. Le relire et le corriger.
3. Écrire les tests d'abord, à partir des cas chiffrés de la fiche.
4. Développer par petites étapes, chacune terminée par des tests qui passent et un enregistrement dans Git.
5. Faire relire le code par une seconde session de Claude Code qui n'a pas participé à l'écriture, puis par vous.
6. Recetter sur l'environnement de test avec la personne du métier, sur des cas qu'elle choisit.
7. Mettre à jour la documentation et la fiche du lot avant de passer au suivant.

### Ce que Claude Code ne doit pas décider seul

- Une règle de paie absente du cahier : il doit s'arrêter et poser la question.
- Une modification d'un fichier du cœur de Horilla.
- Un changement de structure des données déjà en production.
- La suppression ou l'assouplissement d'un test qui échoue.

### Vérifications systématiques

- Tous les tests de JED et ceux de Horilla passent avant toute livraison.
- Les cas de référence de la paie sont rejoués à chaque modification de jed_socle ou de jed_paie_sn.
- Aucun nom, salaire ou numéro réel n'apparaît dans le dépôt ni dans les consignes.
- Chaque migration de base est essayée sur une copie de la production avant d'y être appliquée.

### Première session

La première tâche à confier à Claude Code est le lot L0 : installer Horilla en local, créer quatre salariés fictifs correspondant aux cas de référence, paramétrer les rubriques de cotisation, et dire précisément ce qui passe et ce qui bloque. Son rapport remplace les hypothèses de ce document par des constats.

## Organisation, risques et critères de bascule

Le projet repose sur peu de personnes : son principal risque n'est pas technique, c'est la dépendance à un seul développeur et la disponibilité du comptable pour valider.

### Rôles

| Rôle | Responsabilité | Charge à prévoir |
| --- | --- | --- |
| Commanditaire, à la direction | Arbitre les priorités, décide de la bascule | Une réunion à chaque jalon |
| Chef de projet et développeur | Rédige les fiches, pilote Claude Code, livre | Trois jours par semaine |
| Référent paie, comptable ou gestionnaire de paie | Fournit les règles et les bulletins réels, valide chaque résultat | Forte en phases 3 à 5 |
| Responsable RH | Valide le dossier du personnel, les congés et les circuits ; forme les équipes | Forte en phases 1 et 2 |
| Second référent technique | Connaît l'installation, sait déployer et restaurer | Quelques heures par mois |
| Consultant Odoo | Fournit le plan comptable et analytique, teste l'import | Ponctuelle, en phase 4 |
| Expert paie externe | Revoit les règles et les cas de test avant la bascule | Ponctuelle, en phases 3 et 5 |

### Risques

| Risque | Effet | Parade |
| --- | --- | --- |
| Une seule personne maîtrise l'outil | Arrêt du projet ou de la paie en son absence | Second référent formé, documentation tenue à jour, procédures écrites |
| Règle de paie mal comprise | Bulletins faux, redressement | Cas de test validés par le comptable, expert externe, paie en double |
| Changement légal en cours de projet | Calculs périmés | Tables datées, veille confiée au référent paie, revue à chaque loi de finances |
| Nouvelle version de Horilla incompatible | Modules JED cassés | Cœur non modifié, tests rejoués avant chaque montée de version |
| Le comptable n'a pas le temps de valider | Jalons bloqués | Charge annoncée dès le départ, créneaux fixés à l'avance |
| Fuite de données de salaire | Atteinte aux salariés et à JED | Droits par rôle, HTTPS, sauvegardes chiffrées, aucune donnée réelle en développement |
| Périmètre qui s'étend | Retard de la paie | Priorités P1 à P3 respectées, toute demande nouvelle passée par le commanditaire |
| Adoption faible par les salariés | Outil contourné | Pilote sur un site, formation courte, congés uniquement dans l'outil dès l'ouverture |
| Abandon de Horilla par ses mainteneurs | Plus de correctifs de sécurité | Code libre conservé, modules JED indépendants ; risque à réévaluer chaque année |

### Coûts à prévoir

| Poste | Nature |
| --- | --- |
| Hébergement Azure | Couvert par les crédits ONG, à surveiller |
| Abonnement Claude | Mensuel, selon la formule retenue |
| Expert paie externe | Quelques jours, sur devis |
| Temps interne | Développeur, comptable, RH : le poste le plus lourd |
| Nom de domaine | Annuel, modeste |

### Critères de bascule de la paie

- [ ] Deux mois consécutifs de paie en double sans écart inexpliqué, pour tous les salariés
- [ ] Déclarations mensuelles produites par l'outil égales à celles réellement déposées
- [ ] Écriture comptable importée dans Odoo et rapprochée
- [ ] Règles et cas de test revus par l'expert paie externe
- [ ] Points à valider du cahier de paie tous levés, en particulier l'effet du nouveau Code de la sécurité sociale
- [ ] Cumuls annuels repris et contrôlés si la bascule a lieu en cours d'année
- [ ] Procédure de paie écrite et testée par une personne autre que le développeur
- [ ] Sauvegarde restaurée avec succès dans le mois
- [ ] Second référent capable de déployer un correctif
- [ ] Accord écrit de la direction

## Questions ouvertes

Neuf questions conditionnent le démarrage ou le contenu des premiers lots. Les quatre premières sont à trancher avant la phase 0.

### Avant de démarrer

- [ ] Qui est le commanditaire à la direction, et qui est le référent paie ?
- [ ] Comment la paie est-elle produite aujourd'hui, et ses bulletins peuvent-ils servir de référence fiable ?
- [ ] Combien de jours par semaine le développeur peut-il réellement consacrer au projet ? Le plan en suppose trois.
- [ ] JED bénéficie-t-elle déjà des crédits Azure pour les ONG, et qui administre l'abonnement ?

### Pendant les premières phases

- [ ] Quelle est la version d'Odoo utilisée, et son plan analytique par projet et bailleur est-il stabilisé ?
- [ ] Quelle règle de répartition les bailleurs exigent-ils : pourcentages fixes ou feuilles de temps ?
- [ ] Quelles sont les règles de l'IPM de JED et son taux d'accident du travail ?
- [ ] Comment sont payés les temporaires aujourd'hui : à la journée, à la tâche, sur contrat court ?
- [ ] Vise-t-on une bascule de la paie sur un mois de janvier, pour éviter la reprise des cumuls ?

## Limites de ce document

- L'analyse de Horilla repose sur la lecture du code de la version 2.4.0, sans exécution. Le lot L0 doit confirmer chaque constat marqué « à tester » ou « à vérifier ».
- La colonne Frappe HR des tableaux d'écarts n'a pas été vérifiée dans le code.
- Les charges et les durées sont des estimations, à réviser dès le premier jalon.
- Les règles de paie et les échéances restent soumises aux réserves du cahier de paie associé.
