"""Données fictives communes aux tests de jed_conges. Aucune donnée réelle."""

from datetime import date
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.contrib.auth.models import Permission
from django.core.management import call_command

from base.models import Company, Department, EmployeeType, JobPosition
from employee.models import Employee, EmployeeWorkInformation
from horilla import horilla_middlewares
from leave.models import AvailableLeave, LeaveRequest, LeaveType

FERIES = Path(settings.BASE_DIR) / "data" / "referentiels" / "jours-feries-senegal-2026-2028.md"


def commande(nom, *options):
    sortie = StringIO()
    call_command(nom, *options, stdout=sortie)
    return sortie.getvalue()


class Monde:
    """Une société, la direction, les RH, un chef de service et ses agents."""

    def __init__(self):
        self.societe = Company.objects.create(company="Société Test", hq=True)
        self.direction = self._departement("Direction exécutive")
        self.rh_dep = self._departement("Ressources humaines")
        self.atelier = self._departement("Atelier")
        self.postes = {
            "directeur": JobPosition.objects.create(job_position="Directeur exécutif", department_id=self.direction),
            "rh": JobPosition.objects.create(
                job_position="Responsable ressources humaines", department_id=self.rh_dep
            ),
            "chef": JobPosition.objects.create(job_position="Chef d'atelier", department_id=self.atelier),
            "agent": JobPosition.objects.create(job_position="Ouvrier", department_id=self.atelier),
        }
        self.types_emploi = {}
        for nom in ("Permanent", "Vacataire", "Stagiaire"):
            self.types_emploi[nom] = EmployeeType.objects.create(employee_type=nom)
            self.types_emploi[nom].company_id.add(self.societe)
        self.directeur = self.employe("Directeur", "directeur", entree=date(2010, 1, 1))
        self.rh = self.employe("Rh", "rh", responsable=self.directeur, entree=date(2015, 1, 1))
        self.chef = self.employe("Chef", "chef", responsable=self.directeur, entree=date(2015, 1, 1))
        self.agent = self.employe("Agent", "agent", responsable=self.chef, entree=date(2020, 1, 1))
        self.rh.employee_user_id.user_permissions.add(
            *Permission.objects.filter(content_type__app_label="leave", codename__endswith="leaverequest")
        )

    def _departement(self, nom):
        departement = Department.objects.create(department=nom)
        departement.company_id.add(self.societe)
        return departement

    def employe(self, prenom, poste="agent", responsable=None, entree=None, emploi="Permanent", sexe="male"):
        employe = Employee.objects.create(
            employee_first_name=prenom,
            employee_last_name="Fictif",
            email=f"{prenom.lower()}@exemple.test",
            phone="770000000",
            gender=sexe,
        )
        info, _cree = EmployeeWorkInformation.objects.get_or_create(employee_id=employe)
        info.job_position_id = self.postes[poste]
        info.department_id = self.postes[poste].department_id
        info.reporting_manager_id = responsable
        info.company_id = self.societe
        info.employee_type_id = self.types_emploi.get(emploi)
        info.date_joining = entree
        info.save()
        utilisateur = employe.employee_user_id
        if hasattr(utilisateur, "is_new_employee"):
            utilisateur.is_new_employee = False
            utilisateur.save()
        return employe


def type_conge(code):
    from jed_conges.models import RegleTypeConge

    return RegleTypeConge.objects.select_related("type_conge").get(code=code).type_conge


def attribuer(employe, code, jours=None, le=None):
    """Attribue un type à la main, comme l'écran « Attribuer » de Horilla."""
    conge = type_conge(code)
    solde, _cree = AvailableLeave.objects.get_or_create(
        employee_id=employe,
        leave_type_id=conge,
        defaults={
            "available_days": conge.total_days if jours is None else jours,
            "assigned_date": le or date.today(),
        },
    )
    return solde


class en_tant_que:
    """Pose l'utilisateur courant, que les contrôles de Horilla lisent dans la requête."""

    def __init__(self, employe=None, superutilisateur=False):
        utilisateur = employe.employee_user_id if employe else None
        if superutilisateur:
            utilisateur = SimpleNamespace(
                is_superuser=True, is_anonymous=True, has_perm=lambda *_a, **_k: True, employee_get=None
            )
        self.requete = SimpleNamespace(user=utilisateur, session={}, META={}, GET={}, POST={}, headers={})

    def __enter__(self):
        self.avant = getattr(horilla_middlewares._thread_locals, "request", None)
        horilla_middlewares._thread_locals.request = self.requete
        return self

    def __exit__(self, *_exc):
        horilla_middlewares._thread_locals.request = self.avant


def demander(employe, code, debut, fin, controler=True, par=None, **champs):
    """Dépose une demande de congé comme le formulaire de Horilla : contrôle, puis enregistrement."""
    demande = LeaveRequest(
        employee_id=employe, leave_type_id=type_conge(code), start_date=debut, end_date=fin, **champs
    )
    with par or en_tant_que(employe):
        if controler:
            demande.full_clean()
        demande.save()
    return demande


def circuit(demande):
    """Les approbateurs d'une demande, dans l'ordre."""
    from leave.models import LeaveRequestConditionApproval

    return [
        ligne.manager_id
        for ligne in LeaveRequestConditionApproval.objects.filter(leave_request_id=demande).order_by("sequence")
    ]
