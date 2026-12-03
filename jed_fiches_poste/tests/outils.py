"""Données fictives communes aux tests de jed_fiches_poste. Aucune donnée réelle."""

from django.contrib.auth.models import Group, Permission

from base.models import Company, CompanyGroupAssignment, Department, JobPosition
from employee.models import Employee, EmployeeWorkInformation
from jed_fiches_poste.models import FichePoste


def creer_organisation():
    """Une société, deux départements, trois postes dont un intitulé présent deux fois."""
    societe = Company.objects.create(company="Société Test", hq=True)
    atelier = Department.objects.create(department="Atelier")
    atelier.company_id.add(societe)
    bureau = Department.objects.create(department="Bureau")
    bureau.company_id.add(societe)
    postes = {
        "gardien_atelier": JobPosition.objects.create(job_position="Gardien", department_id=atelier),
        "gardien_bureau": JobPosition.objects.create(job_position="Gardien", department_id=bureau),
        "comptable": JobPosition.objects.create(job_position="Comptable", department_id=bureau),
    }
    return societe, postes


def creer_employe(prenom, poste=None, responsable=None):
    employe = Employee.objects.create(
        employee_first_name=prenom,
        employee_last_name="Fictif",
        email=f"{prenom.lower()}@exemple.test",
        phone="770000000",
    )
    info, _cree = EmployeeWorkInformation.objects.get_or_create(employee_id=employe)
    info.job_position_id = poste
    info.department_id = poste.department_id if poste else None
    info.reporting_manager_id = responsable
    info.save()
    utilisateur = employe.employee_user_id
    # Un compte neuf est renvoyé vers le changement de mot de passe par Horilla.
    if hasattr(utilisateur, "is_new_employee"):
        utilisateur.is_new_employee = False
        utilisateur.save()
    return employe


def creer_fiche(intitule="Gardien", postes=(), **champs):
    champs.setdefault("mission", "<p>Mission fictive.</p>")
    fiche = FichePoste.objects.create(intitule=intitule, **champs)
    if postes:
        fiche.definir_postes(postes)
    return fiche


def _oublier_les_droits_en_cache(utilisateur):
    # Django garde les droits d'un utilisateur en mémoire sur l'objet.
    for cache in ("_perm_cache", "_user_perm_cache", "_group_perm_cache"):
        if hasattr(utilisateur, cache):
            delattr(utilisateur, cache)


def donner_droits(utilisateur, *codes, application="jed_fiches_poste"):
    for code in codes:
        utilisateur.user_permissions.add(
            Permission.objects.get(content_type__app_label=application, codename=code)
        )
    _oublier_les_droits_en_cache(utilisateur)


def mettre_dans_groupe(utilisateur, nom):
    """
    Place un utilisateur dans un groupe comme le fait Horilla : l'appartenance
    est donnée pour une société (CompanyGroupAssignment), car Horilla résout
    les droits des groupes par société (COMPANY_SCOPED_PERMISSIONS).
    """
    groupe = Group.objects.get(name=nom)
    utilisateur.groups.add(groupe)
    CompanyGroupAssignment.objects.get_or_create(
        user=utilisateur, company=Company.objects.first(), group=groupe
    )
    _oublier_les_droits_en_cache(utilisateur)
