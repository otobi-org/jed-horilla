"""
Importe les employés du fichier de reprise avec les fonctions d'import de
Horilla, dans l'ordre de la vue « work_info_import », puis crée les postes
sans titulaire et affiche les totaux de contrôle (aucun nom).

Horilla crée un contrat de paie par employé importé : la commande les supprime,
les salaires n'étant pas repris ici. Un écart entre le fichier et la base, ou
un mot de passe resté en clair, annule tout l'import.

    python manage.py jed_reprise_employes ../donnees-jed/reprise.md \
        --settings=jed_reprise.settings --simuler
"""

from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from django.apps import apps
from django.contrib.auth.hashers import identify_hasher
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from jed_reprise.lecture import (
    FichierRepriseInvalide,
    controler_employes,
    controler_roles,
    lire_section,
    nom_complet,
)


def contrats_existants():
    """Identifiants des contrats de paie présents avant l'import."""
    if not apps.is_installed("payroll"):
        return set()
    from payroll.models.models import Contract

    return set(Contract.objects.entire().values_list("pk", flat=True))


def supprimer_contrats_crees(badges, contrats_avant):
    """
    Supprime les contrats des employés du fichier qui n'existaient pas avant
    l'import. Rend le nombre de contrats supprimés.
    """
    if not apps.is_installed("payroll"):
        return 0
    from payroll.models.models import Contract

    _, detail = (
        Contract.objects.entire()
        .filter(employee_id__badge_id__in=badges)
        .exclude(pk__in=contrats_avant)
        .delete()
    )
    return detail.get(Contract._meta.label, 0)


class Command(BaseCommand):
    help = "Importe les employés et les postes vacants du fichier de reprise JED."

    def add_arguments(self, parser):
        parser.add_argument("fichier", help="Fichier de reprise, hors du dépôt.")
        parser.add_argument("--societe", default="ONG JED")
        parser.add_argument(
            "--simuler",
            action="store_true",
            help="Fait tout l'import puis l'annule : rien n'est gardé en base.",
        )

    def handle(self, *args, **options):
        societe_nom = options["societe"]
        try:
            texte = Path(options["fichier"]).read_text(encoding="utf-8")
            employes = lire_section(texte, "6")
            postes_vacants = lire_section(texte, "5")
        except (OSError, FichierRepriseInvalide) as erreur:
            raise CommandError(str(erreur))

        anomalies = controler_employes(employes, societe_nom)
        for poste in controler_roles(employes):
            anomalies.append(("Rôle sur un poste présent dans plusieurs départements", poste))
        if anomalies:
            self._afficher_anomalies(anomalies)
            raise CommandError("Fichier refusé : rien n'a été importé.")

        with transaction.atomic():
            rapport = self._importer(employes, postes_vacants, societe_nom)
            ecarts = self._ecarts(rapport)
            if ecarts or options["simuler"]:
                transaction.set_rollback(True)

        self._afficher_rapport(rapport)
        if ecarts:
            for ecart in ecarts:
                self.stderr.write(f"  Écart — {ecart}")
            raise CommandError("Import annulé : rien n'a été gardé en base.")
        if options["simuler"]:
            self.stdout.write(self.style.WARNING("Simulation : rien n'a été gardé en base."))

    # ------------------------------------------------------------------

    def _importer(self, employes, postes_vacants, societe_nom):
        from base.models import Company, Department, JobPosition, JobRole
        from employee.methods import methods as horilla
        from employee.models import Employee, EmployeeWorkInformation

        societe = Company.objects.filter(company=societe_nom).first()
        if societe is None:
            raise CommandError(
                f"La société « {societe_nom} » n'existe pas dans Horilla : "
                "la créer d'abord."
            )

        tableau = pd.DataFrame(employes).replace({"": np.nan})
        valide, message = horilla.valid_import_file_headers(tableau)
        if not valide:
            raise CommandError(str(message))
        tableau = tableau.astype(object).replace({np.nan: None})

        acceptes, refuses, _ = horilla.process_employee_records(tableau, societe)
        if refuses:
            motifs = Counter()
            for ligne in refuses:
                for cle, valeur in ligne.items():
                    if cle.endswith(" Error"):
                        motifs[f"{cle} : {valeur}"] += 1
                        self.stderr.write(f"  {ligne.get('Badge ID')} — {cle} : {valeur}")
            self.stderr.write(f"Lignes refusées par Horilla : {len(refuses)}")
            for motif, nombre in motifs.most_common():
                self.stderr.write(f"  {nombre} × {motif}")
            raise CommandError("Import annulé : rien n'a été gardé en base.")

        contrats_avant = contrats_existants()

        horilla.bulk_create_user_import(acceptes)
        crees = horilla.bulk_create_employee_import(acceptes)
        horilla.bulk_create_department_import(acceptes)
        horilla.bulk_create_job_position_import(acceptes)
        horilla.bulk_create_job_role_import(acceptes)
        horilla.bulk_create_work_types(acceptes)
        horilla.bulk_create_shifts(acceptes)
        horilla.bulk_create_employee_types(acceptes)
        horilla.bulk_create_work_info_import(acceptes)
        horilla.set_initial_password(crees)

        badges = [l["Badge ID"] for l in employes]

        # Horilla crée un contrat par employé importé, daté du jour quand la
        # date d'entrée est vide. Les salaires ne sont pas repris ici : ces
        # contrats sont supprimés, ceux qui existaient avant sont gardés.
        contrats_supprimes = supprimer_contrats_crees(badges, contrats_avant)

        en_clair = 0
        for employe in Employee.objects.filter(badge_id__in=badges).select_related(
            "employee_user_id"
        ):
            try:
                identify_hasher(employe.employee_user_id.password)
            except (ValueError, AttributeError):
                en_clair += 1
        fiches = EmployeeWorkInformation.objects.filter(employee_id__badge_id__in=badges)

        # Horilla met la date du jour quand la date d'entrée est vide : on la
        # remet à vide plutôt que de garder une date inventée.
        sans_date = [l["Badge ID"] for l in employes if not l["Date Joining"]]
        dates_videes = fiches.filter(employee_id__badge_id__in=sans_date).update(
            date_joining=None
        )

        postes_crees = 0
        for ligne in postes_vacants:
            departement = Department.objects.filter(department=ligne["Département"]).first()
            if departement is None:
                raise CommandError(
                    f"Poste vacant « {ligne['Poste']} » : département "
                    f"« {ligne['Département']} » introuvable."
                )
            _, cree = JobPosition.objects.get_or_create(
                job_position=ligne["Poste"], department_id=departement
            )
            postes_crees += cree

        # Horilla retrouve le responsable par « prénom nom » dans toute la base :
        # on vérifie que c'est bien l'agent du fichier, pas un homonyme.
        badge_par_nom = {nom_complet(l): l["Badge ID"] for l in employes}
        responsable_en_base = dict(
            fiches.values_list("employee_id__badge_id", "reporting_manager_id__badge_id")
        )
        responsables_differents = sum(
            1
            for l in employes
            if l["Reporting Manager"]
            and responsable_en_base.get(l["Badge ID"])
            != badge_par_nom.get(l["Reporting Manager"])
        )

        return {
            "lignes": len(employes),
            "refusees": len(refuses),
            "employes_crees": len(crees),
            "employes_du_fichier": Employee.objects.filter(badge_id__in=badges).count(),
            "employes_en_base": Employee.objects.count(),
            "par_type": Counter(
                fiches.values_list("employee_type_id__employee_type", flat=True)
            ),
            "par_departement": Counter(
                fiches.values_list("department_id__department", flat=True)
            ),
            "avec_responsable": fiches.filter(reporting_manager_id__isnull=False).count(),
            "responsables_attendus": sum(1 for l in employes if l["Reporting Manager"]),
            "responsables_differents": responsables_differents,
            "sans_poste": fiches.filter(job_position_id__isnull=True).count(),
            "sans_poste_attendus": sum(1 for l in employes if not l["Job Position"]),
            "avec_role": fiches.filter(job_role_id__isnull=False).count(),
            "roles_attendus": sum(1 for l in employes if l["Job Role"]),
            "dates_videes": dates_videes,
            "contrats_supprimes": contrats_supprimes,
            "mots_de_passe_en_clair": en_clair,
            "postes_vacants_crees": postes_crees,
            "departements": Department.objects.count(),
            "postes": JobPosition.objects.count(),
            "roles": JobRole.objects.count(),
        }

    def _ecarts(self, r):
        """Écarts entre le fichier et la base, qui annulent l'import."""
        ecarts = []
        for libelle, obtenu, attendu in (
            ("employés du fichier présents en base", r["employes_du_fichier"], r["lignes"]),
            ("employés avec un responsable", r["avec_responsable"], r["responsables_attendus"]),
            ("responsables différents de ceux du fichier", r["responsables_differents"], 0),
            ("employés avec un rôle", r["avec_role"], r["roles_attendus"]),
            ("employés sans poste", r["sans_poste"], r["sans_poste_attendus"]),
            ("mots de passe en clair", r["mots_de_passe_en_clair"], 0),
        ):
            if obtenu != attendu:
                ecarts.append(f"{libelle} : {obtenu}, attendu {attendu}")
        return ecarts

    def _afficher_anomalies(self, anomalies):
        self.stderr.write(f"Anomalies dans le fichier : {len(anomalies)}")
        for anomalie, repere in sorted(anomalies):
            self.stderr.write(f"  {repere} — {anomalie}")

    def _afficher_rapport(self, r):
        ecrire = self.stdout.write
        ecrire(f"Lignes du fichier : {r['lignes']}")
        ecrire(f"Lignes refusées par l'import : {r['refusees']}")
        ecrire(f"Employés créés : {r['employes_crees']}")
        ecrire(f"Employés du fichier présents en base : {r['employes_du_fichier']}")
        ecrire(f"Employés en base, tous confondus : {r['employes_en_base']}")
        ecrire("Par type :")
        for nom, nombre in sorted(r["par_type"].items(), key=lambda c: str(c[0])):
            ecrire(f"  {nom or '(sans type)'} : {nombre}")
        ecrire("Par département :")
        for nom, nombre in sorted(r["par_departement"].items(), key=lambda c: str(c[0])):
            ecrire(f"  {nom or '(sans département)'} : {nombre}")
        ecrire(
            f"Employés avec un responsable : {r['avec_responsable']} "
            f"(attendu d'après le fichier : {r['responsables_attendus']})"
        )
        ecrire(
            f"Employés avec un rôle : {r['avec_role']} "
            f"(attendu d'après le fichier : {r['roles_attendus']})"
        )
        ecrire(
            f"Responsables différents de ceux du fichier : {r['responsables_differents']}"
        )
        ecrire(
            f"Employés sans poste : {r['sans_poste']} "
            f"(attendu d'après le fichier : {r['sans_poste_attendus']})"
        )
        ecrire(f"Dates d'entrée remises à vide : {r['dates_videes']}")
        ecrire(f"Contrats créés par Horilla puis supprimés : {r['contrats_supprimes']}")
        ecrire(f"Mots de passe en clair : {r['mots_de_passe_en_clair']}")
        ecrire(f"Postes sans titulaire créés : {r['postes_vacants_crees']}")
        ecrire(
            f"En base : {r['departements']} départements, {r['postes']} postes, "
            f"{r['roles']} rôles"
        )
