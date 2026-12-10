"""
Paramétrage des congés de JED dans Horilla : types de congé, jours de repos
hebdomadaire, barème d'ancienneté.

    python manage.py jed_conges_parametrage --dry-run
    python manage.py jed_conges_parametrage

Sources : data/parametres/conges-types.csv et conges-majorations-anciennete.csv,
tirées de data/referentiels/regles-conges-horilla.md, et les réglages nommés
des décisions D1 à D7 (jed_config/settings.py, modifiables dans .env).

Rejouable. Un type est retrouvé par sa trace (ElementParametre).
- Un type resté tel que la commande l'a écrit est mis à jour.
- Un type modifié dans Horilla n'est pas écrasé ; un type supprimé dans
  Horilla n'est pas recréé. « --forcer CODE » (T-CA…) passe outre.
- Un type de même nom créé à la main n'est ni doublé ni modifié.
- Une ligne du barème déjà présente n'est jamais écrasée : l'interface fait foi.
- Les soldes déjà attribués ne sont pas recalculés.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from base.models import CompanyLeaves, MultipleApprovalCondition
from employee.models import Employee
from jed_conges import parametres
from jed_conges.circuit import titulaires
from jed_conges.controles import DROIT_DE_PASSER_OUTRE
from jed_conges.management.commands.jed_jours_feries import societe_unique
from jed_conges.models import ElementParametre, MajorationAnciennete, RegleTypeConge, empreinte
from jed_fiches_poste.models import tout
from leave.forms import LEAVE_MAX_LIMIT
from leave.models import AvailableLeave, LeaveType, LeaveTypeCondition

CHAMPS_REGLE = (
    "code",
    "nom_document",
    "circuit",
    "circuit_long",
    "anciennete_mois",
    "jouissance_mois",
    "minimum_annuel",
    "delai_demande",
    "date_entree",
    "majorations",
    "sexe",
    "stagiaires",
    "saisie_rh",
    "consomme_avant",
)
# Champs de la règle à la mise en service du 3 décembre 2026 : une trace écrite
# alors porte une empreinte prise sur eux seuls, et reste reconnue.
CHAMPS_REGLE_2026_12 = CHAMPS_REGLE[:12]
JOUR_DU_CREDIT = {parametres.DEBUT_MOIS: "1", parametres.FIN_MOIS: "last day"}
REPOS = {parametres.OUVRABLES: ("6",), parametres.OUVRES: ("5", "6")}  # lundi = 0, dimanche = 6
JOURS = {"5": "samedi", "6": "dimanche"}


def valeurs_du_type(lu, unite):
    """Les champs de leave.LeaveType pour une ligne de la table des types."""
    droit = lu.droit(unite)
    hors = "yes" if lu.hors_feries_repos else "no"
    valeurs = {
        "name": lu.nom,
        "payment": "paid" if lu.paye else "unpaid",
        "count": 1.0,
        "period_in": "day",
        "limit_leave": droit is not None,
        "total_days": droit,
        "reset": False,
        "reset_based": None,
        "reset_month": "",
        "reset_day": None,
        "carryforward_type": "no carryforward",
        "carryforward_max": None,
        "require_approval": "yes",
        "require_attachment": "no",
        "exclude_holiday": hors,
        "exclude_company_leave": hors,
        "is_encashable": False,
    }
    if droit is None:  # sans solde fixé : comme l'écran de Horilla pour un type non limité
        valeurs.update(total_days=LEAVE_MAX_LIMIT, reset=True, reset_based="yearly", reset_month="1", reset_day="1")
    elif lu.periode == "mois":
        valeurs.update(
            total_days=droit / 12, reset=True, reset_based="monthly", reset_day=JOUR_DU_CREDIT[lu.acquisition]
        )
        if lu.report_annees is not None:
            valeurs.update(carryforward_type="carryforward", carryforward_max=lu.report_annees * droit)
    elif lu.periode == "an":
        valeurs.update(reset=True, reset_based="yearly", reset_month="1", reset_day="1")
    if droit is not None:
        # Les écrans de Horilla affichent « count » et en déduisent « total_days » ; le solde se calcule
        # sur « total_days ». En jours, les deux portent le même chiffre.
        valeurs["count"] = valeurs["total_days"]
    return valeurs


def valeurs_de_la_regle(lu):
    return {champ: getattr(lu, champ) for champ in CHAMPS_REGLE}


def _empreinte(conge, regle, champs_type, champs_regle=CHAMPS_REGLE):
    return empreinte(
        *(getattr(conge, champ) for champ in champs_type),
        *(getattr(regle, champ, None) for champ in champs_regle),
    )


def _empreintes_admises(conge, regle, champs_type):
    return {
        _empreinte(conge, regle, champs_type),
        _empreinte(conge, regle, champs_type, CHAMPS_REGLE_2026_12),
    }


class Command(BaseCommand):
    help = "Crée ou met à jour les types de congé, les jours de repos hebdomadaire et le barème d'ancienneté de JED."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Essai à blanc : rien n'est écrit.")
        parser.add_argument("--societe", help="Nom de la société (inutile s'il n'y en a qu'une).")
        parser.add_argument("--types", default=str(parametres.TYPES), help="Table des types de congé (CSV).")
        parser.add_argument("--majorations", default=str(parametres.MAJORATIONS), help="Barème d'ancienneté (CSV).")
        parser.add_argument(
            "--forcer",
            action="append",
            default=[],
            metavar="CODE",
            help="Écrase ou recrée ce type (T-CA…) même modifié ou supprimé dans Horilla. Répétable.",
        )

    def handle(self, *args, **options):
        try:
            parametres.verifier_les_reglages()
            types = parametres.lire_types(options["types"])
            bareme = parametres.lire_majorations(options["majorations"])
        except parametres.ParametresIncoherents as erreur:
            raise CommandError(f"Paramètres incohérents : {erreur}")
        self.unite = parametres.unite()
        self.societe = societe_unique(options.get("societe"))
        self.forcer = {code.strip().upper() for code in options["forcer"]}
        inconnus = sorted(self.forcer - {f"T-{lu.code}" for lu in types})
        if inconnus:
            raise CommandError("--forcer : code absent de la table des types : " + ", ".join(inconnus))
        self.compteurs = dict.fromkeys(("crees", "mis_a_jour", "inchanges", "proteges", "ignores"), 0)
        self.messages = []

        with transaction.atomic():
            for lu in types:
                self._type(lu)
            repos = self._repos()
            lignes_bareme = self._bareme(bareme)
            controles = self._controles()
            if options["dry_run"]:
                transaction.set_rollback(True)

        self._rapport(types, repos, lignes_bareme, controles, options["dry_run"])

    # --- Types -------------------------------------------------------------

    def _type(self, lu):
        code = f"T-{lu.code}"
        valeurs, regles = valeurs_du_type(lu, self.unite), valeurs_de_la_regle(lu)
        trace = ElementParametre.objects.filter(code=code, genre=ElementParametre.TYPE).first()
        conge = tout(LeaveType).filter(pk=trace.objet_id).first() if trace else None
        regle = RegleTypeConge.objects.filter(type_conge=conge).first() if conge else None
        force = code in self.forcer

        if trace is None:
            existant = tout(LeaveType).filter(name=lu.nom).first()
            if existant is not None:
                if not force:
                    self.compteurs["ignores"] += 1
                    self.messages.append(
                        f"Type de congé créé à la main sous le même nom, non modifié : {lu.nom} "
                        f"(--forcer {code} pour l'écraser)"
                    )
                    return
                self.messages.append(f"Type de congé créé à la main, écrasé (--forcer) : {code}")
                conge = existant
                regle = RegleTypeConge.objects.filter(type_conge=conge).first()
        elif conge is None:
            if not force:
                self.compteurs["ignores"] += 1
                self.messages.append(
                    f"Type de congé supprimé dans Horilla, non recréé : {code} (--forcer {code} pour recréer)"
                )
                return
        elif trace.empreinte not in _empreintes_admises(conge, regle, valeurs):
            if not force:
                self.compteurs["proteges"] += 1
                self.messages.append(
                    f"Type de congé modifié dans Horilla, non écrasé : {code} (--forcer {code} pour écraser)"
                )
                return
            self.messages.append(f"Type de congé modifié dans Horilla, écrasé (--forcer) : {code}")

        a_jour = (
            conge is not None
            and regle is not None
            and all(getattr(conge, champ) == valeur for champ, valeur in valeurs.items())
            and all(getattr(regle, champ) == valeur for champ, valeur in regles.items())
        )
        if a_jour:
            self.compteurs["inchanges"] += 1
        else:
            if conge is None:
                conge = LeaveType(company_id=self.societe)
                self.compteurs["crees"] += 1
            else:
                self.compteurs["mis_a_jour"] += 1
                soldes = tout(AvailableLeave).filter(leave_type_id=conge).count()
                if soldes and conge.total_days != valeurs["total_days"]:
                    self.messages.append(
                        f"{code} : le droit change, les {soldes} soldes déjà attribués ne sont pas recalculés."
                    )
                if soldes and conge.reset_day != valeurs["reset_day"]:
                    self.messages.append(
                        f"{code} : le jour du crédit change ; les {soldes} soldes déjà attribués gardent leur "
                        "solde et leur prochaine date de crédit, à reprendre à la main."
                    )
            for champ, valeur in valeurs.items():
                setattr(conge, champ, valeur)
            conge.save()
            regle, _cree = RegleTypeConge.objects.update_or_create(type_conge=conge, defaults=regles)
            self._condition_de_sexe(conge, lu.sexe)
            conge.refresh_from_db()
            regle.refresh_from_db()
        ElementParametre.objects.update_or_create(
            code=code,
            defaults={
                "genre": ElementParametre.TYPE,
                "objet_id": conge.pk,
                "empreinte": _empreinte(conge, regle, valeurs),
            },
        )

    @staticmethod
    def _condition_de_sexe(conge, sexe):
        """Reprend la réserve « femmes » dans les conditions d'attribution de Horilla."""
        presentes = conge.conditions.filter(condition_type="gender")
        if sexe == "F" and not presentes.filter(value="female").exists():
            conge.conditions.add(LeaveTypeCondition.objects.create(condition_type="gender", value="female"))
        elif sexe != "F":
            for condition in presentes.filter(value="female"):
                conge.conditions.remove(condition)

    # --- Repos hebdomadaire ----------------------------------------------------

    def _repos(self):
        voulus = REPOS[self.unite]
        bilan = {"crees": 0, "retires": 0, "en_place": 0}
        for jour in voulus:
            code = f"R-{jour}"
            ligne = tout(CompanyLeaves).filter(based_on_week__isnull=True, based_on_week_day=jour).first()
            if ligne is None:
                ligne = CompanyLeaves(based_on_week=None, based_on_week_day=jour)
                ligne.save()
                ligne.company_id.add(self.societe)
                ElementParametre.objects.update_or_create(
                    code=code, defaults={"genre": ElementParametre.REPOS, "objet_id": ligne.pk, "empreinte": ""}
                )
                bilan["crees"] += 1
            else:
                bilan["en_place"] += 1
        for trace in ElementParametre.objects.filter(genre=ElementParametre.REPOS).exclude(
            code__in=[f"R-{jour}" for jour in voulus]
        ):
            ligne = tout(CompanyLeaves).filter(pk=trace.objet_id).first()
            if ligne is not None and ligne.based_on_week is None and f"R-{ligne.based_on_week_day}" == trace.code:
                ligne.delete()
                bilan["retires"] += 1
            trace.delete()
        for ligne in tout(CompanyLeaves):
            if ligne.based_on_week is not None or ligne.based_on_week_day not in voulus:
                self.messages.append(
                    "Un jour de repos hebdomadaire saisi à la main ne correspond pas à la décision D1 "
                    f"(« {self.unite} ») : {ligne}. À corriger dans Horilla."
                )
        return bilan

    # --- Barème d'ancienneté ---------------------------------------------------

    def _bareme(self, bareme):
        creees = 0
        for en_vigueur, annees, jours in bareme:
            ligne, cree = MajorationAnciennete.objects.get_or_create(
                en_vigueur_le=en_vigueur, annees=annees, defaults={"jours": jours}
            )
            creees += cree
            if not cree and ligne.jours != jours:
                self.messages.append(
                    f"Barème d'ancienneté : la ligne {annees} ans du {en_vigueur:%d/%m/%Y} vaut {ligne.jours:g} "
                    f"jour(s) dans Horilla et {jours:g} dans la table. L'interface fait foi : ligne conservée."
                )
        return creees, MajorationAnciennete.objects.count()

    # --- Contrôles du circuit ---------------------------------------------------

    def _controles(self):
        from django.conf import settings

        lignes = []
        for nom, reglage in (("RH", "JED_CONGES_POSTE_RH"), ("Directeur exécutif", "JED_CONGES_POSTE_DIRECTEUR")):
            poste = getattr(settings, reglage)
            nombre = titulaires(poste).count()
            lignes.append(f"Niveau « {nom} » : poste « {poste} », {nombre} titulaire(s) actif(s).")
            if nombre == 0:
                self.messages.append(
                    f"Aucun agent actif n'occupe le poste « {poste} » : le niveau « {nom} » sera sauté "
                    f"dans tous les circuits. Corriger {reglage} ou le dossier du titulaire."
                )
            elif nombre > 1:
                self.messages.append(
                    f"{nombre} agents occupent le poste « {poste} » : seul le dossier le plus ancien reçoit "
                    f"les demandes au niveau « {nom} ». À trancher."
                )
        rh = titulaires(settings.JED_CONGES_POSTE_RH).first()
        if rh is not None and not rh.employee_user_id.has_perm(DROIT_DE_PASSER_OUTRE):
            self.messages.append(
                "Le titulaire du niveau « RH » n'a pas le droit « modifier les demandes de congé » : "
                "s'il n'encadre personne, Horilla ne le laissera pas valider. Le placer dans le groupe RH."
            )
        sans_responsable = (
            tout(Employee).filter(is_active=True, employee_work_info__reporting_manager_id__isnull=True).count()
            + tout(Employee).filter(is_active=True, employee_work_info__isnull=True).count()
        )
        lignes.append(f"Agents actifs sans responsable (demandes directement aux RH) : {sans_responsable}")
        conditions = tout(MultipleApprovalCondition).count()
        if conditions:
            self.messages.append(
                f"{conditions} condition(s) d'approbation multiple existent dans Horilla (Réglages) : elles "
                "remplacent le circuit de JED pour les départements concernés. À supprimer."
            )
        return lignes

    # --- Rapport ---------------------------------------------------------------

    def _rapport(self, types, repos, bareme, controles, essai):
        ecrire = self.stdout.write
        if essai:
            ecrire("Essai à blanc : rien n'a été écrit dans la base.")
        ecrire(f"Table lue : {len(types)} types de congé.")
        ecrire(f"Types de congé créés : {self.compteurs['crees']}")
        ecrire(f"Types de congé mis à jour : {self.compteurs['mis_a_jour']}")
        ecrire(f"Types de congé inchangés : {self.compteurs['inchanges']}")
        ecrire(f"Types de congé protégés (modifiés dans Horilla) : {self.compteurs['proteges']}")
        ecrire(f"Types de congé ignorés (créés à la main ou supprimés) : {self.compteurs['ignores']}")
        voulus = " et ".join(JOURS[jour] for jour in REPOS[self.unite])
        ecrire(
            f"Repos hebdomadaire ({voulus}) : {repos['crees']} créé(s), {repos['en_place']} déjà en place, "
            f"{repos['retires']} retiré(s)."
        )
        ecrire(f"Barème d'ancienneté : {bareme[0]} ligne(s) créée(s), {bareme[1]} en tout.")
        ecrire("")
        for ligne in parametres.rapport_des_decisions():
            ecrire(ligne)
        ecrire("")
        for ligne in controles:
            ecrire(ligne)
        if self.messages:
            ecrire("\nÀ regarder :")
            for ligne in self.messages:
                ecrire(f"  {ligne}")
