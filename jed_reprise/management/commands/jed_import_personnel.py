"""
Import complet du personnel depuis le classeur des RH (procédure :
docs/procedures/import-du-personnel.md ; plan : docs/lots/L2/plan-import-personnel.md).

    python manage.py jed_import_personnel ../donnees-jed/personnel.xlsx --simuler \
        --settings=jed_config.settings

Le fichier fait foi : pour un agent du fichier, chaque champ importé prend la
valeur du fichier, case vide comprise. Un matricule inconnu crée l'agent ; un
agent actif absent du fichier est désactivé, son compte aussi ; rien n'est
supprimé, sauf des coordonnées bancaires effacées par le fichier et des droits à
congé qui ne sont plus dus (sans demande). Une anomalie annule tout. La sortie ne
cite que des matricules, des champs et des totaux.
"""

from collections import Counter
from datetime import date
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, transaction

from base.models import Company, EmployeeType, JobPosition
from employee.models import Employee, EmployeeBankDetails, EmployeeWorkInformation
from jed_conges.attribution import recalculer
from jed_fiches_poste.models import tout
from jed_reprise import personnel
from jed_reprise.complements import cle_liste, forme_numero
from jed_reprise.management.commands.jed_reprise_complements import references as references_complements
from jed_reprise.management.commands.jed_reprise_complements import sans_contrat_automatique
from jed_socle import regles
from jed_socle.models import ContratSocle, DossierSocle, TypeContrat, TypePiece

STATUT_EN_COURS, STATUT_ECHU, STATUT_BROUILLON = "active", "expired", "draft"
# Au-delà, l'import exige --desactivations avec le nombre exact (décision du 1er janvier 2027) :
# un classeur tronqué ou filtré ne désactive pas le personnel sans qu'on l'ait annoncé.
SEUIL_DESACTIVATIONS = 10


class Annulation(Exception):
    """Lève pour annuler la transaction (essai à blanc ou anomalie)."""


class Refus(Exception):
    """Un enregistrement refusé pour un agent : devient une anomalie."""

    def __init__(self, champ, motif):
        super().__init__(motif)
        self.champ, self.motif = champ, motif


def references_personnel():
    complements = references_complements()
    postes = {}
    for poste in tout(JobPosition).select_related("department_id"):
        if poste.department_id:
            postes.setdefault(poste.department_id.department, set()).add(poste.job_position)
    types_contrat = {}
    for type_contrat in TypeContrat.objects.filter(actif=True):
        valeur = (type_contrat.code, type_contrat.duree_limitee)
        types_contrat[cle_liste(type_contrat.code)] = valeur
        types_contrat.setdefault(cle_liste(type_contrat.libelle), valeur)
    return personnel.ReferencesPersonnel(
        postes=postes,
        types_emploi=set(EmployeeType.objects.values_list("employee_type", flat=True)),
        types_contrat=types_contrat,
        types_piece=complements.types_piece,
        categories=complements.categories,
        categories_libelle=complements.categories_libelle,
    )


def changer(objet, valeurs):
    """Pose les valeurs ; rend la liste des attributs qui changent."""
    changes = []
    for attribut, valeur in valeurs.items():
        if getattr(objet, attribut) != valeur:
            setattr(objet, attribut, valeur)
            changes.append(attribut)
    return changes


class Command(BaseCommand):
    help = "Importe le personnel depuis le classeur complet des RH (le fichier fait foi)."

    def add_arguments(self, parser):
        parser.add_argument("source", help="Classeur .xlsx rempli par les RH, hors du dépôt.")
        parser.add_argument("--simuler", action="store_true", help="Essai à blanc : tout est fait puis annulé.")
        parser.add_argument("--desactivations", type=int, default=None,
                            help=f"Nombre d'agents à désactiver annoncé ; exigé au-delà de {SEUIL_DESACTIVATIONS}.")

    def handle(self, *args, **options):
        self.aujourd_hui = date.today()
        try:
            feuilles = personnel.lire_classeur_personnel(Path(options["source"]))
        except (OSError, ValueError) as erreur:
            raise CommandError(f"Classeur illisible : {erreur}") from None

        refs = references_personnel()
        plan, anomalies, signalements = personnel.controler_fichier(feuilles, refs, self.aujourd_hui)
        self.anomalies, self.signalements = anomalies, signalements
        self.controler_base(plan)
        self.absents, self.proteges = self.controler_absents(plan, options["desactivations"])

        self.bilan = Counter()
        self.lignes_agents = len(feuilles["Agents"])
        try:
            with transaction.atomic(), sans_contrat_automatique():
                if not self.anomalies:
                    self.ecrire(plan)
                    if not self.anomalies:
                        self.relire(plan)
                if options["simuler"] or self.anomalies:
                    raise Annulation
        except Annulation:
            pass

        self.rapport(options)
        if self.anomalies and not options["simuler"]:
            raise CommandError(
                f"Import annulé : {len(self.anomalies)} anomalie(s), rien n'a été écrit. Premières : "
                + "; ".join(f"{b} {c} : {m}" for b, c, m in self.anomalies[:10])
            )

    # --- contrôles qui demandent la base ----------------------------------------

    def controler_base(self, plan):
        """Valeurs uniques déjà prises par un agent qui n'est pas dans le fichier."""
        hors_fichier = tout(Employee).exclude(badge_id__in=list(plan))
        courriels = {c.lower() for c in hors_fichier.exclude(email__isnull=True).values_list("email", flat=True)}
        comptes = {forme_numero(n) for n in tout(EmployeeBankDetails).filter(employee_id__in=hors_fichier)
                   .exclude(account_number__isnull=True).values_list("account_number", flat=True)}
        ids_hors = set(hors_fichier.values_list("pk", flat=True))
        dossiers = DossierSocle.objects.filter(employe_id__in=ids_hors)
        pris = {
            "matricule_registre": set(dossiers.exclude(matricule_registre__isnull=True)
                                      .values_list("matricule_registre", flat=True)),
            "ipres": {forme_numero(n) for n in dossiers.exclude(numero_ipres__isnull=True)
                      .values_list("numero_ipres", flat=True)},
            "css": {forme_numero(n) for n in dossiers.exclude(numero_css__isnull=True)
                    .values_list("numero_css", flat=True)},
        }
        for badge, entree in plan.items():
            if entree.agent["courriel"] and entree.agent["courriel"].lower() in courriels:
                self.anomalies.append((badge, "courriel", "déjà pris par un agent absent du fichier"))
            banque = entree.agent["banque"]
            if banque and forme_numero(banque["account_number"]) in comptes:
                self.anomalies.append((badge, "banque", "numéro de compte déjà pris par un agent absent du fichier"))
            for champ, valeurs in pris.items():
                if entree.dossier and entree.dossier.get(champ) and entree.dossier[champ] in valeurs:
                    self.anomalies.append((badge, champ, "déjà pris par un agent absent du fichier"))

    def controler_absents(self, plan, annonce):
        """Agents actifs absents du fichier : à désactiver, sauf les comptes administrateurs."""
        absents, proteges = [], []
        for agent in tout(Employee).filter(is_active=True).exclude(badge_id__in=list(plan)).select_related(
                "employee_user_id"):
            utilisateur = agent.employee_user_id
            if utilisateur is not None and (utilisateur.is_superuser or utilisateur.is_staff):
                proteges.append(agent)
                self.signalements.append((personnel.designation(agent.badge_id, "Horilla", agent.pk), "matricule",
                                          "compte administrateur absent du fichier : non désactivé"))
            else:
                absents.append(agent)
        nombre = len(absents)
        if annonce is not None and annonce != nombre:
            self.anomalies.append(("fichier", "desactivations",
                                   f"{annonce} annoncé(s) par --desactivations, {nombre} agents à désactiver"))
        elif annonce is None and nombre > SEUIL_DESACTIVATIONS:
            self.anomalies.append(("fichier", "desactivations",
                                   f"{nombre} agents à désactiver, plus de {SEUIL_DESACTIVATIONS} : vérifier que le "
                                   f"classeur est complet, puis relancer avec --desactivations {nombre}"))
        return absents, proteges

    # --- écriture ---------------------------------------------------------------

    def ecrire(self, plan):
        self.societe = Company.objects.filter(hq=True).first() or Company.objects.first()
        self.a_recalculer = []
        agents = {}
        # 1. Fiches (les responsables doivent exister avant les situations professionnelles).
        for badge, entree in plan.items():
            agents[badge] = self.proteger(badge, self.fiche, badge, entree)
        if self.anomalies:
            return
        # 2. Situation professionnelle, banque, dossier JED, contrats.
        for badge, entree in plan.items():
            agent = agents[badge]
            changes = []
            for etape in (self.situation, self.banque, self.dossier, self.contrats):
                resultat = self.proteger(badge, etape, agent, entree, agents)
                changes.extend(resultat or [])
            if badge in self.crees:
                continue
            self.bilan["Agents réécrits" if (changes or badge in self.fiches_changees) else "Agents inchangés"] += 1
        # 3. Agents absents du fichier.
        for agent in self.absents:
            self.proteger(personnel.designation(agent.badge_id, "Horilla", agent.pk), self.desactiver, agent)
        if self.anomalies:
            return
        # 4. Congés des agents créés ou dont la population a changé.
        bilan = recalculer(self.a_recalculer, self.aujourd_hui)
        for effet, nombre in bilan.items():
            self.bilan[f"Droits à congé {effet}"] += nombre

    def proteger(self, badge, etape, *args):
        """Exécute une étape dans un point de reprise ; un refus devient une anomalie."""
        try:
            with transaction.atomic():
                return etape(*args)
        except Refus as refus:
            self.anomalies.append((badge, refus.champ, refus.motif))
        except ValidationError as erreur:
            if hasattr(erreur, "error_dict"):
                detail = "champs : " + ", ".join(sorted(erreur.message_dict))
            else:
                detail = "; ".join(str(m) for m in erreur.messages)  # textes de Horilla, sans valeur saisie
            self.anomalies.append((badge, "enregistrement", f"refusé à l'enregistrement ({detail})"))
        except DatabaseError as erreur:
            self.anomalies.append((badge, "enregistrement", f"refusé par la base ({type(erreur).__name__})"))
        return None

    @property
    def crees(self):
        return self.__dict__.setdefault("_crees", set())

    @property
    def fiches_changees(self):
        return self.__dict__.setdefault("_fiches_changees", set())

    def fiche(self, badge, entree):
        a = entree.agent
        agent = tout(Employee).filter(badge_id=badge).select_related("employee_user_id").first()
        nouveau = agent is None
        if nouveau:
            agent = Employee(badge_id=badge)
        ancien_courriel = agent.email
        changes = changer(agent, {
            "employee_first_name": a["prenom"], "employee_last_name": a["nom"], "gender": a["genre"],
            "email": a["courriel"], "phone": a["telephone"], "dob": a["date_naissance"],
            "address": a["adresse"], "marital_status": a["situation"], "children": a["enfants"],
            "is_active": True,
        })
        if nouveau:
            from horilla_auth.models import HorillaUser

            if a["courriel"] and HorillaUser.objects.filter(username=a["courriel"]).exists():
                # Horilla donne alors un identifiant tiré au hasard (employee/models.py).
                self.signalements.append((badge, "courriel", "un compte de connexion porte déjà ce courriel : "
                                                             "identifiant de connexion tiré au hasard"))
            agent.save()  # Employee.save crée le compte de connexion (identifiant : le courriel)
            self.crees.add(badge)
            self.bilan["Agents créés"] += 1
            self.a_recalculer.append(agent)
            return agent
        if changes:
            agent.save()
            self.fiches_changees.add(badge)
            utilisateur = agent.employee_user_id
            if utilisateur is not None:
                modifs = changer(utilisateur, {"is_active": True, "email": a["courriel"]})
                if modifs:
                    utilisateur.save()
            if "email" in changes and ancien_courriel:
                self.signalements.append((badge, "courriel", "courriel modifié : identifiant de connexion inchangé "
                                                              "(question 4 en attente)"))
            if "gender" in changes:
                self.a_recalculer.append(agent)
            if "is_active" in changes:
                self.signalements.append((badge, "matricule", "agent inactif réactivé"))
                self.a_recalculer.append(agent)
        return agent

    def situation(self, agent, entree, agents):
        a = entree.agent
        info = tout(EmployeeWorkInformation).filter(employee_id=agent).first() or EmployeeWorkInformation(
            employee_id=agent)
        poste = tout(JobPosition).get(job_position=a["poste"], department_id__department=a["departement"])
        valeurs = {
            "department_id_id": poste.department_id_id,
            "job_position_id_id": poste.pk,
            "reporting_manager_id_id": agents[a["responsable"]].pk if a["responsable"] else None,
            "employee_type_id_id": EmployeeType.objects.get(employee_type=a["type_emploi"]).pk,
            "location": a["site"],
            "date_joining": a["date_entree"],
        }
        if info.company_id_id is None and self.societe:
            valeurs["company_id_id"] = self.societe.pk
        changes = changer(info, valeurs)
        if info.job_role_id_id and info.job_role_id.job_position_id_id != poste.pk:
            info.job_role_id = None  # un rôle rattaché à un autre poste n'a plus de sens
            changes.append("job_role_id")
        if changes or info.pk is None:
            info.save()
        if {"employee_type_id_id", "date_joining"} & set(changes) and agent.badge_id not in self.crees:
            self.a_recalculer.append(agent)
        return changes

    def banque(self, agent, entree, agents):
        fiche = tout(EmployeeBankDetails).filter(employee_id=agent).first()
        nouvelle = entree.agent["banque"]
        if nouvelle is None:
            if fiche is not None:
                fiche.delete()  # case vide : le fichier fait foi
                return ["banque effacée"]
            return []
        valeurs = {k: (v or None) for k, v in nouvelle.items()}
        if fiche is None:
            EmployeeBankDetails.objects.create(employee_id=agent, **valeurs)
            return ["banque"]
        changes = changer(fiche, valeurs)
        if changes:
            fiche.save()
        return changes

    def dossier(self, agent, entree, agents):
        d = entree.dossier
        dossier = DossierSocle.objects.filter(employe_id=agent.pk).first() or DossierSocle(employe_id=agent.pk)
        situation = entree.agent["situation_jed"]
        if dossier.situation == regles.VEUF and situation != regles.VEUF:
            # Le veuvage se saisit à l'écran ; l'import ne l'écrase pas (décision du 1er janvier 2027).
            self.signalements.append((agent.badge_id, "situation_jed", "veuvage saisi dans le dossier : conservé"))
            situation = regles.VEUF
        piece = d["piece"]
        classification = d["classification"]
        changes = changer(dossier, {
            "situation": situation,
            "matricule_registre": d["matricule_registre"],
            "numero_ipres": d["ipres"],
            "numero_css": d["css"],
            "type_piece_id": TypePiece.objects.get(code=piece["type_piece"]).pk if piece else None,
            "numero_piece": piece["numero_piece"] if piece else "",
            "nationalite": d["nationalite"],
            "categorie_id": classification["categorie"] if classification else None,
            "echelon_id": classification["echelon"] if classification else None,
            "conjoint_sans_revenu": d["conjoint_sans_revenu"],
            "resident": d["resident"],
            "justificatifs_recus": d["justificatifs_le"] is not None,
            "justificatifs_le": d["justificatifs_le"],
        })
        if changes or dossier.pk is None:
            dossier.save()
            self.bilan["Dossiers JED écrits"] += 1
        return changes

    def contrats(self, agent, entree, agents):
        from payroll.models.models import Contract

        self.bilan["Contrats en attente de décision des RH"] += entree.en_attente
        # Contract.save réenregistre la situation professionnelle lue sur l'agent : l'agent est relu
        # pour que Horilla ne réécrive pas une copie antérieure à l'étape « situation ».
        agent = tout(Employee).get(pk=agent.pk)
        existants = list(tout(Contract).filter(employee_id=agent).order_by("contract_start_date", "pk"))
        avec_complement = set(ContratSocle.objects.filter(contrat_id__in=[c.pk for c in existants])
                              .values_list("contrat_id", flat=True))
        lignes = entree.contrats
        apparies = [None] * len(lignes)
        # 1. Par date de début.
        par_debut = {c.contract_start_date: c for c in existants}
        for rang, ligne in enumerate(lignes):
            apparies[rang] = par_debut.pop(ligne["debut"], None)
        pris = {c.pk for c in apparies if c is not None}
        libres = [c for c in existants if c.pk not in pris]
        coquilles = [c for c in libres if not c.wage and c.contract_end_date is None and c.pk not in avec_complement]
        reels = [c for c in libres if c not in coquilles]
        # 2. Date de début corrigée : autant de lignes que de contrats restants (hors contrats terminés),
        # rapprochés dans l'ordre, seulement si l'ordre des contrats de Horilla suit celui du fichier.
        sans_contrat = [rang for rang, c in enumerate(apparies) if c is None]
        candidats = [c for c in reels if c.contract_status != "terminated"]
        if candidats and len(candidats) == len(sans_contrat):
            essai = list(apparies)
            for rang, contrat in zip(sans_contrat, candidats):
                essai[rang] = contrat
            debuts = [c.contract_start_date for c in essai if c is not None]
            if all(a < b for a, b in zip(debuts, debuts[1:])):
                apparies = essai
                for rang in sans_contrat:
                    self.signalements.append((agent.badge_id, "contrats",
                                              f"ligne {lignes[rang]['rang']} : date de début corrigée"))
                reels = [c for c in reels if c not in candidats]
        # 3. Le contrat vide créé par Horilla devient le dernier contrat du fichier.
        if lignes and apparies[-1] is None and len(coquilles) == 1:
            apparies[-1] = coquilles.pop()
            self.bilan["Contrats vides réutilisés"] += 1
        info = tout(EmployeeWorkInformation).filter(employee_id=agent).first()
        cibles = []
        for rang, ligne in enumerate(lignes):
            contrat = apparies[rang] or Contract(employee_id=agent, wage=0)
            if ligne["fin"] and ligne["fin"] < self.aujourd_hui:
                statut = STATUT_ECHU
            elif ligne["debut"] > self.aujourd_hui:
                statut = STATUT_BROUILLON  # commence dans le futur : le contrat en cours le reste
            else:
                statut = STATUT_EN_COURS  # les contrôles du fichier excluent un contrat suivant déjà commencé
            cibles.append((contrat, ligne, statut))
        # Horilla n'admet qu'un contrat en cours et qu'un brouillon par agent : un contrat de Horilla
        # qui resterait à côté est refusé avant toute écriture (décision du 1er janvier 2027).
        statuts = {statut for _c, _l, statut in cibles}
        for contrat in reels + coquilles:
            for statut, nom in ((STATUT_EN_COURS, "contrat en cours"), (STATUT_BROUILLON, "brouillon")):
                if contrat.contract_status == statut and (statut == STATUT_EN_COURS and lignes or statut in statuts):
                    raise Refus("contrats", f"{nom} dans Horilla du {contrat.contract_start_date.isoformat()} "
                                            "absent du fichier : l'ajouter au fichier (ou le clôturer à l'écran) "
                                            "puis relancer")
        # Les contrats échus d'abord : Horilla refuse deux contrats actifs pour un agent.
        ordre = {STATUT_ECHU: 0, STATUT_BROUILLON: 1, STATUT_EN_COURS: 2}
        utilises, changes, precedent = set(), [], None
        for contrat, ligne, statut in sorted(cibles, key=lambda c: ordre[c[2]]):
            nouveau = contrat.pk is None
            valeurs = {
                "contract_name": f"{ligne['type']} {ligne['debut'].isoformat()}",
                "contract_start_date": ligne["debut"],
                "contract_end_date": ligne["fin"],
                "contract_status": statut,
            }
            if statut != STATUT_ECHU and info is not None:
                # Contract.save ne recopie la situation que dans des champs vides : le contrat en cours la suit.
                valeurs.update({"department_id": info.department_id_id, "job_position_id": info.job_position_id_id,
                                "job_role_id": info.job_role_id_id})
            modifs = changer(contrat, valeurs)
            if nouveau or modifs:
                contrat.clean()
                contrat.save()
                self.bilan["Contrats créés" if nouveau else "Contrats réécrits"] += 1
                changes.extend(modifs or ["contrat"])
            utilises.add(contrat.pk)
        # Compléments jed_socle, chaînés dans l'ordre des dates de début.
        for contrat, ligne, _statut in cibles:
            complement = ContratSocle.objects.filter(contrat_id=contrat.pk).first() or ContratSocle(
                contrat_id=contrat.pk)
            modifs = changer(complement, {
                "type_contrat_id": TypeContrat.objects.get(code=ligne["type"]).pk,
                "fin_essai": ligne["fin_essai"],
                "depose_inspection_le": ligne["depose_le"],
                "contrat_precedent_id": precedent.pk if precedent else None,
            })
            if modifs or complement.pk is None:
                complement.save()
                changes.extend(modifs)
            precedent = contrat
        for contrat in existants:
            if contrat.pk not in utilises:
                motif = "contrat de Horilla absent du fichier : conservé"
                fin = contrat.contract_end_date
                if any(ligne["debut"] <= (fin or ligne["debut"]) and contrat.contract_start_date <=
                       (ligne["fin"] or contrat.contract_start_date) for ligne in lignes):
                    motif += ", il chevauche un contrat du fichier"
                self.signalements.append((agent.badge_id, "contrats", motif))
        return changes

    def desactiver(self, agent):
        # Mise à jour directe : Employee.save créerait un compte à un agent qui n'en a pas et
        # refuserait une fiche ancienne que le fichier ne permet pas de corriger.
        tout(Employee).filter(pk=agent.pk).update(is_active=False)
        utilisateur = agent.employee_user_id
        if utilisateur is not None and utilisateur.is_active:
            utilisateur.is_active = False
            utilisateur.save(update_fields=["is_active"])
        if agent.get_archive_condition():
            # L'archivage à l'écran le refuserait : responsable d'agents, de recrutement ou d'accueil.
            self.signalements.append((personnel.designation(agent.badge_id, "Horilla", agent.pk), "matricule",
                                      "désactivé, mais encore responsable dans Horilla (agents, recrutement ou "
                                      "accueil) : à réaffecter"))
        self.bilan["Agents désactivés"] += 1

    # --- contrôle ---------------------------------------------------------------

    def relire(self, plan):
        """Relit la base : chaque agent du fichier doit porter les valeurs du fichier."""
        for badge, entree in plan.items():
            agent = tout(Employee).select_related("employee_work_info__job_position_id").get(badge_id=badge)
            a = entree.agent
            info = agent.employee_work_info
            lus = {
                "prenom": agent.employee_first_name, "courriel": agent.email, "date_naissance": agent.dob,
                "poste": info.job_position_id.job_position, "date_entree": info.date_joining,
                "responsable": info.reporting_manager_id.badge_id if info.reporting_manager_id_id else None,
            }
            for champ, valeur in lus.items():
                if valeur != a[champ]:
                    raise CommandError(f"Relecture : {badge} {champ} n'a pas la valeur attendue. Import annulé.")
            dossier = DossierSocle.objects.filter(employe_id=agent.pk).first()
            if dossier is None or dossier.numero_ipres != entree.dossier["ipres"]:
                raise CommandError(f"Relecture : {badge} dossier n'a pas la valeur attendue. Import annulé.")
            from payroll.models.models import Contract

            debuts = set(tout(Contract).filter(employee_id=agent).values_list("contract_start_date", flat=True))
            if not {c["debut"] for c in entree.contrats} <= debuts:
                raise CommandError(f"Relecture : {badge} contrats n'ont pas la valeur attendue. Import annulé.")

    # --- sortie -----------------------------------------------------------------

    def rapport(self, options):
        ecrire = self.stdout.write
        if options["simuler"]:
            ecrire("Essai à blanc : rien n'a été écrit.")
        elif self.anomalies:
            ecrire("Import annulé à cause des anomalies : rien n'a été écrit.")
        else:
            ecrire("Import réel : écrit dans la base.")
        ecrire(f"Lignes de la feuille « Agents » : {self.lignes_agents}")
        for cle in ("Agents créés", "Agents réécrits", "Agents inchangés", "Agents désactivés",
                    "Dossiers JED écrits", "Contrats créés", "Contrats réécrits", "Contrats vides réutilisés",
                    "Contrats en attente de décision des RH", "Droits à congé attribués", "Droits à congé retirés",
                    "Droits à congé gardés (demande existante)"):
            ecrire(f"{cle} : {self.bilan[cle]}")
        ecrire(f"Signalements (sans blocage) : {len(self.signalements)}")
        for badge, champ, motif in self.signalements:
            ecrire(f"  {badge} {champ} : {motif}")
        ecrire(f"Anomalies : {len(self.anomalies)}")
        for badge, champ, motif in self.anomalies:
            ecrire(f"  {badge} {champ} : {motif}")
