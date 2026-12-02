"""Fichier de reprise fictif : aucune personne réelle."""

ENTETE = (
    "Badge ID,First Name,Last Name,Email,Phone,Gender,Department,Job Position,"
    "Job Role,Shift,Work Type,Reporting Manager,Employee Type,Location,"
    "Date Joining,Basic Salary,Salary Hour,CTC,Contract End Date,Company,Address"
)

LIGNES = [
    "T-P-001,Alpha,TEST,alpha.test@exemple.test,+221000000000,female,Direction,Directrice,,,,,Permanent,Ville A,2010-01-01,,,,,Société Test,Quartier A",
    "T-P-002,Bravo,TEST,bravo.test@exemple.test,+221000000000,male,Atelier,Chef d'atelier,,,,Alpha TEST,Permanent,Ville B,2015-06-01,,,,2028-12-31,Société Test,Quartier B",
    "T-P-003,Charlie Delta,ESSAI,t-p-003@reprise.exemple.test,+221000000000,male,Atelier,Formateur,Soudure,,,Bravo TEST,Permanent,Ville B,,,,,,Société Test,",
    "T-V-001,Echo,ESSAI,t-v-001@reprise.exemple.test,+221000000000,female,Atelier,Formateur,Peinture,,,Bravo TEST,Vacataire,Ville B,,,,,,Société Test,",
    "T-V-002,Foxtrot,ESSAI,t-v-002@reprise.exemple.test,+221000000000,male,Atelier,,,,,,Stagiaire,Ville B,,,,,,Société Test,",
]

POSTES_VACANTS = [
    "Direction,Adjoint de direction,Directrice",
    "Atelier,Magasinier,Chef d'atelier",
]


def fichier(lignes=None, postes=None):
    lignes = LIGNES if lignes is None else lignes
    postes = POSTES_VACANTS if postes is None else postes
    return (
        "# Reprise fictive\n\n## 5. Postes sans titulaire à créer\n\n```csv\n"
        "Département,Poste,Rend compte à\n" + "\n".join(postes) + "\n```\n\n"
        "## 6. Employés à importer\n\nTexte.\n\n```csv\n"
        + ENTETE + "\n" + "\n".join(lignes) + "\n```\n\n## 7. Suite\n\n```csv\nA,B\n1,2\n```\n"
    )
