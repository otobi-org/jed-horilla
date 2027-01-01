# Plan technique — module `jed_socle` (lot L2)

31 décembre 2026. Fiche : `docs/lots/L2/fiche-jed-socle.md`. Branche : `lot-L2/jed-socle`, partie de `jedhr-20`. Plan validé par le chef de projet le 31 décembre 2026.

## Décisions du chef de projet (31 décembre 2026)

1. Le plan est validé tel quel.
2. DP-06 (affectations aux projets et aux bailleurs) va au lot L8, dans `jed_analytique`.
3. Veuvage : la situation de `jed_socle` fait foi pour les parts ; le statut matrimonial de Horilla garde sa dernière valeur.

## Principes

1. Le cœur de Horilla n'est pas modifié. `jed_socle` se rattache à `employee.Employee` et `payroll.Contract` par leurs identifiants, contraints en base (voir le point 9 des limites), et ajoute un onglet à la fiche de l'agent par `EmployeeProfileView.add_tab`, comme `jed_fiches_poste`.
2. Aucun nombre dans le code : barème des parts, limites du CDD et délais d'alerte vivent dans des tables datées, chargées depuis `data/parametres/` puis modifiables dans l'administration.
3. Les parts sont calculées à la demande, pour une date donnée, par une fonction pure. Elles ne sont jamais stockées ni saisies : une saisie fausse ne peut pas les figer.
4. Toute table propre à un agent a un historique (`HorillaAuditLog`, le mécanisme qu'utilise déjà Horilla pour `EmployeeWorkInformation`, sans ses étiquettes d'audit : voir le point 9 des limites), ce qui couvre DP-10 pour ces informations.
5. La migration ne crée que des tables nouvelles et se défait (`migrate jed_socle zero`). Elle ne touche à aucune table de Horilla.

## Modèles

### Listes modifiables

| Modèle | Champs | Remarques |
| --- | --- | --- |
| `TypePiece` | `code`, `libelle`, `actif` | CNI, passeport, carte de séjour… valeurs à fournir par les RH |
| `Convention` | `code`, `libelle`, `actif` | Question 3 de la fiche |
| `Categorie` | `convention`, `code`, `libelle`, `cadre` (oui/non), `ordre`, `actif` | Le statut cadre se lit ici, jamais sur l'agent |
| `Echelon` | `categorie`, `code`, `libelle`, `ordre`, `actif` | Unique par catégorie |
| `TypeContrat` | `code`, `libelle`, `duree_limitee` (oui pour CDD), `avec_bulletin` (non pour prestation), `actif` | Question 4 |

Une valeur utilisée n'est pas supprimée : elle passe à « inactif ».

### Tables datées

Chaque ligne porte `en_vigueur_le` ; la ligne applicable à une date est la plus récente dont `en_vigueur_le` est inférieure ou égale à cette date. Aucune ligne applicable = erreur explicite, jamais une valeur par défaut.

| Modèle | Champs | Fichier source |
| --- | --- | --- |
| `BaremeParts` | `en_vigueur_le`, `base_seul` (1), `base_marie_ou_veuf_avec_enfant` (1,5), `conjoint_sans_revenu` (0,5), `par_enfant` (0,5), `maximum` (5), `non_resident` (1), `trimf_marie_conjoint_sans_revenu` (2), `trimf_autres` (1), `source`, `confirme` (oui/non) | `data/parametres/parts-fiscales.csv` |
| `LimitesContrat` | `en_vigueur_le`, `cdd_duree_max_mois` (24), `cdd_cumul_max_mois` (48), `cdd_renouvellements_max` (1), `alerte_echeance_jours` (30), `alerte_essai_jours` (à fixer), `source`, `confirme` | `data/parametres/limites-contrats.csv` |

Les valeurs entre parenthèses sont celles du cahier de paie, chargées avec `confirme = non` tant que le comptable ou les RH ne les ont pas validées. L'onglet de l'agent affiche « barème non confirmé » tant que c'est le cas.

### Données de l'agent

`DossierSocle`, un-à-un avec `Employee` (créé à la première saisie, pas pour tous les agents d'office) :

- identifiants : `type_piece`, `numero_piece`, `numero_ipres`, `numero_css` (uniques quand renseignés, comparés sans espaces ni casse) ;
- situation familiale : `situation` (célibataire, marié, divorcé, veuf : liste fermée, parce que la règle des parts en dépend), `conjoint_sans_revenu`, `enfants_a_charge`, `resident` (oui par défaut), `justificatifs_recus`, `justificatifs_le` ;
- classification : `categorie`, `echelon` (doit appartenir à la catégorie), la convention se lisant par la catégorie ;
- `history = HorillaAuditLog(...)`.

`ContratSocle`, un-à-un avec `payroll.Contract` :

- `type_contrat`, `fin_essai`, `contrat_precedent` (un autre contrat du même agent), `rang_renouvellement` (déduit de la chaîne des contrats précédents, pas saisi), `depose_inspection_le` ;
- `history = HorillaAuditLog(...)`.

Horilla garde ses propres champs (statut matrimonial, enfants, dates du contrat) : `jed_socle` ne les recopie pas et ne les modifie pas. Pour le veuvage, voir la question 7 de la fiche.

## Fonctions pures (`jed_socle/regles.py`)

- `parts_fiscales(situation, conjoint_sans_revenu, enfants_a_charge, resident, bareme) -> Decimal`
- `parts_trimf(situation, conjoint_sans_revenu, resident, bareme) -> Decimal`
- `anomalies_situation(...) -> list[str]` : conjoint sans revenu coché hors mariage, enfants négatifs, parts au-dessus de 1 sans justificatif.
- `alertes_contrats(contrats, limites, aujourd_hui) -> list[Alerte]` : échéance de CDD, fin d'essai, durée d'un CDD au-delà du maximum, renouvellements au-delà du maximum, cumul des CDD au-delà du maximum.

Elles ne lisent pas la base : les tests des neuf cas de la fiche et des contrôles de contrat tournent sans base de données.

## Écrans

1. Onglet « Dossier JED » sur la fiche de l'agent : identifiants, situation, parts du jour avec le barème utilisé, classification, contrats et alertes, historique. Visible et modifiable par les groupes « RH » et « Responsable RH » seulement ; la répartition plus fine des droits vient avec la tâche TR-04.
2. Page « Alertes contrats » dans le menu JED : liste des alertes du jour, filtrable par type. La forme des alertes envoyées (notification, courriel) attend la question 5.
3. Les listes et les tables datées s'éditent dans l'administration Django, accessible aux mêmes groupes.

Libellés en anglais dans le code et traduits dans `jed_socle/locale/fr/`, comme les autres modules.

## Commandes

- `jed_socle_parametrage` : charge les listes et les tables datées depuis `data/parametres/`, avec `--simuler` ; une ligne existante n'est jamais écrasée sans le signaler.
- `jed_socle_alertes` : affiche les alertes du jour (totaux et matricules seulement). Elle servira à la tâche planifiée une fois la question 5 tranchée.

## Tests (écrits avant le code)

| Fichier | Contenu |
| --- | --- |
| `tests/test_parts.py` | Les 9 cas de la fiche ; barème choisi selon la date ; aucun barème applicable |
| `tests/test_contrats.py` | Contrôles 1 à 3 de la fiche, aux bornes (30 et 31 jours, 24 et 25 mois, 1 et 2 renouvellements) |
| `tests/test_modeles.py` | Contrôles 4 à 6 et 8 : unicité IPRES et CSS, échelon hors catégorie, historique d'un changement de catégorie, barème daté |
| `tests/test_vues.py` | Onglet visible pour les RH, refusé à un agent et à un responsable ; page des alertes |
| `tests/test_parametrage.py` | Chargement des CSV, essai à blanc, relance sans changement |

Ils tournent sous PostgreSQL (`test_horilla_db`, `--keepdb`) avec `--settings=jed_config.settings`.

## Étapes, chacune terminée par des tests verts et un commit

1. Tests des fonctions pures, puis `regles.py`.
2. Modèles, migration initiale réversible, tests des modèles.
3. Fichiers `data/parametres/`, commande de paramétrage et ses tests.
4. Onglet de l'agent, page des alertes, administration, libellés français.
5. Relecture par `jed-relecteur`, corrections.
6. Avec l'accord du chef de projet : fusion, sauvegarde, `migrate`, paramétrage, redémarrage des services.
7. Ensuite seulement : colonnes IPRES, CSS, pièce, catégorie et échelon ajoutées à l'import de `jed_reprise`.

## Points d'attention relevés dans la base

Comptes faits le 31 décembre 2026, lecture seule :

- 105 contrats, tous « actifs », aucun avec une date de fin ; 79 agents actifs n'ont pas de contrat. Les alertes de CDD resteront vides tant que les contrats réels (type, dates, renouvellements) ne sont pas repris. Cette reprise est à prévoir avec les RH : elle n'est pas dans le classeur de complétude actuel.
- 60 agents sont du type « Vacataire » et 3 « Stagiaire » : le type d'emploi de Horilla et le type de contrat de `jed_socle` sont deux informations distinctes ; aucune n'est déduite de l'autre sans règle écrite.
- Aucun statut matrimonial n'a été saisi : les 184 agents ont la valeur par défaut de Horilla. La situation familiale de `jed_socle` partira donc de zéro, saisie par les RH avec justificatifs.

## Ce que ce plan ne décide pas

Les réponses aux questions 1 à 5, 8 et 9 de la fiche. Le plan est construit pour qu'elles ne changent que le contenu des tables, sauf la question 5, qui ajouterait une tâche planifiée.

## Écarts au plan et limites connues (mise en œuvre du 31 décembre 2026)

1. **Délai d'alerte de fin d'essai.** Aucun cahier ne le fixe : le champ est vide au chargement, et sans délai aucune alerte d'essai n'est émise. Les RH le fixent dans les limites des contrats.
2. **CDD actif sans date de fin.** Ajouté aux alertes : c'est un contrôle de qualité des données, pas une règle de droit. Sans date de fin, les limites du CDD ne peuvent pas être vérifiées.
3. **Renouvellement.** Un contrat ne peut être renouvelé que par un seul contrat (relation un-à-un vers le contrat précédent), qui doit commencer avant lui ; le rang se déduit de la chaîne. Le rang compte tous les contrats précédents, quel que soit leur type : une chaîne stage → CDD → CDD donne le rang 2 au second CDD. Quels contrats comptent comme renouvellement d'un CDD : question 10 de la fiche. Une chaîne qui boucle en base (impossible par les formulaires) donne un rang inconnu, affiché « ? », compté 0 dans les alertes. La suppression du contrat précédent vide le lien (l'historique le garde).
4. **Durées et cumul des CDD.** Une période de N mois commencée le J finit la veille du même quantième N mois plus tard, en fin de mois quand la veille du début est une fin de mois (29 février compris). Le cumul additionne les jours de chaque CDD non brouillon d'un agent et les compare aux jours de la durée maximale comptée depuis le début de son premier CDD. Limites : les CDD sans date de fin n'y entrent pas ; deux CDD qui se chevauchent comptent deux fois ; un CDD rompu avant terme compte jusqu'à sa date de fin prévue. Le calcul est exact quand les CDD se suivent sans interruption ; avec une interruption, il peut se tromper de quelques jours : CDD du 1er janvier 2024 au 31 décembre 2025 puis du 1er mars 2026 au 29 février 2028 (48 mois tout juste) donne une alerte ; CDD du 1er au 28 février 2025 puis du 1er janvier 2026 au 2 décembre 2029 (48 mois et 2 jours) n'en donne pas. Comment compter le cumul : question 12 de la fiche.
5. **TRIMF d'un non-résident.** La règle écrite ne parle pas de la résidence pour la TRIMF : elle est appliquée telle quelle (2 parts si marié avec conjoint sans revenu, 1 sinon), à faire confirmer avec la question 1.
6. **Types de contrat.** Seul le CDD est marqué « durée limitée » ; journalier et saisonnier ne le sont pas, faute de règle écrite (question 4). Seule la prestation est marquée « sans bulletin » (cahier de paie : « Pas de bulletin ») ; le stage est à confirmer.
7. **Édition des listes et des tables.** Elle passe par l'administration Django, qui exige un compte « membre du personnel » (`is_staff`) en plus des droits des groupes. Quels comptes RH l'obtiennent : à régler avec la tâche TR-04.
8. **Alertes.** La page et la commande `jed_socle_alertes` listent les contrats qui ont un complément `jed_socle`, brouillons exclus ; seuls les contrats actifs sont signalés, les contrats clos comptant seulement dans le cumul. Les contrats actifs sans type sont comptés à part, non contrôlés. La commande n'est pas encore planifiée (question 5).
9. **Cloison avec les écrans génériques de Horilla.** Plusieurs écrans génériques de Horilla laissent le client choisir un chemin de champ : l'export (ouvert à tout agent, puisque le réglage « Default Export Access » est actif en service), le regroupement et le tri des listes, le regroupement de l'API, et une sous-requête interne des démissions qui reprend les paramètres d'un en-tête HTTP. Quatre relectures ont trouvé tour à tour un chemin de ce genre vers le dossier JED, la dernière en montrant qu'une clé étrangère cachée (`related_name="+"`) reste suivie par l'ORM sous le nom « + » (vérifié : `Employee.objects.values_list("+__numero_ipres")` rendait le numéro IPRES). La protection est donc structurelle : **aucun champ relationnel Django ne relie `jed_socle` à Horilla**. Le dossier garde de simples identifiants (`employe_id`, `contrat_id`, `contrat_precedent_id`), relus par des propriétés ; les contraintes de clé étrangère (suppression en cascade, ou mise à vide pour le contrat précédent) sont posées en base par la migration (`RunSQL` réversible), hors de l'ORM. Les historiques gardent l'identifiant de l'auteur (`history_user_id`, option de simple_history), sans clé vers les comptes, et n'ont pas d'étiquettes d'audit (pas de `HorillaAuditInfo`). Un test parcourt tous les modèles installés, relations cachées comprises, et échoue si l'un d'eux, hors `jed_socle`, a une relation vers `jed_socle` ; un autre vérifie que les chemins « + » depuis l'agent, le contrat et le compte sont refusés par l'ORM. Second verrou : un intergiciel refuse hors RH l'export direct d'un modèle de `jed_socle`, que Horilla refuse déjà à tous. Aucun fichier du cœur n'est modifié, aucune table du cœur n'est retouchée au démarrage. Conséquences : les RH ne peuvent pas non plus exporter ni regrouper la liste des agents par un champ du dossier JED (un export propre au dossier, s'il en faut un, sera une vue de `jed_socle`) ; une suppression d'agent ou de contrat faite par Horilla (ORM) supprime d'abord, par un signal, le dossier ou le complément, ce qui garde la ligne de suppression dans l'historique ; seule une suppression faite directement en base (SQL) passe par les contraintes en cascade, sans ligne d'historique. La remise à vide du contrat précédent, quand ce contrat est supprimé, ne laisse pas de ligne d'historique. Les contraintes sont différées à la fin de la transaction (`DEFERRABLE INITIALLY DEFERRED`), comme celles que Django pose lui-même. La migration pose ces contraintes en SQL propre à PostgreSQL, seule base du projet : elle exige PostgreSQL et échoue sur une autre base (par exemple le SQLite par défaut de Horilla si `DB_NAME` manque). Les contraintes étant différées, une écriture en masse hors `save()` (par exemple un futur import par `bulk_create`) avec un identifiant inconnu n'échoue qu'à la validation de la transaction, comme pour les clés étrangères de Django : à rappeler dans la procédure d'import. L'unicité du contrat précédent, qui n'est plus contrôlée par Django dans le formulaire (le champ du modèle en est exclu), l'est par le formulaire lui-même, avec un message. À chaque montée de version de Horilla, rejouer les tests de cloison : un nouvel écran générique ou une nouvelle relation vers `jed_socle` les ferait échouer. Hors de cette tâche, signalé au chef de projet : le réglage d'export ouvert expose d'autres données de Horilla et des autres modules JED, et le chemin « + » existe sans doute aussi vers des historiques de Horilla (non vérifié).
10. **Tables datées.** Elles ont un historique. Une ligne confirmée ne se modifie plus et ne se supprime plus, même en masse (seule sa source reste corrigeable) : un changement de règle passe par une nouvelle ligne datée. Limites : `QuerySet.update()` contournerait le verrou (aucun code ne l'appelle) ; le retour arrière par l'écran d'historique générique de Horilla échoue sur une ligne confirmée (erreur, la ligne reste intacte) ; rien n'empêche d'ajouter une ligne datée avant une ligne confirmée, ce qui changerait des calculs passés : question 13 de la fiche. Une ligne non confirmée se corrige, et la correction change les calculs de toutes les dates qu'elle couvre.
11. **Date d'effet du chargement.** Les tables chargées prennent effet au 2 décembre 2026 : aucune part n'est calculable avant cette date, ce qui comptera pour une paie en double rétroactive.
12. **Historique.** L'onglet donne la date, l'auteur et les champs changés, sans les anciennes valeurs ; un enregistrement sans changement ne s'affiche pas ; la plus ancienne ligne connue est étiquetée « Création ». Les numéros IPRES et CSS ne sont normalisés qu'en passant par `save()` : un import futur par `update()` ou `bulk_create` devra le faire lui-même.
13. **Suppression d'un agent.** Ses dossier et compléments de contrat partent avec lui, comme ses contrats.
