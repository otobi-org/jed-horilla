import hashlib

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from horilla.models import HorillaModel


class ElementParametre(models.Model):
    """
    Trace d'une ligne écrite dans Horilla par une commande de paramétrage de
    jed_conges : un jour férié, un type de congé, un jour de repos.

    Les modèles de Horilla ne sont pas modifiés : la trace garde, à part,
    l'identifiant de la ligne et l'empreinte de ce que la commande y a écrit.
    Elle dit si la ligne a été modifiée ou supprimée dans Horilla depuis.
    """

    FERIE, TYPE, REPOS = "ferie", "type", "repos"
    GENRES = [(FERIE, _("Holiday")), (TYPE, _("Leave type")), (REPOS, _("Weekly off day"))]

    code = models.CharField(max_length=80, unique=True)
    genre = models.CharField(max_length=20, choices=GENRES)
    objet_id = models.PositiveBigIntegerField()
    empreinte = models.CharField(max_length=64)
    ecrit_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("Configured item")
        verbose_name_plural = _("Configured items")
        ordering = ["genre", "code"]

    def __str__(self):
        return self.code


def empreinte(*valeurs):
    texte = "\x1f".join(str(valeur) for valeur in valeurs)
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


class RegleTypeConge(models.Model):
    """
    Ce que JED ajoute à un type de congé de Horilla : circuit de validation,
    ancienneté exigée, population. Chargé depuis data/parametres/conges-types.csv,
    modifiable depuis l'administration.
    """

    NIVEAUX = ("N1", "RH", "DE")

    type_conge = models.OneToOneField(
        "leave.LeaveType", on_delete=models.CASCADE, related_name="regle_jed", verbose_name=_("Leave type")
    )
    code = models.CharField(max_length=10, unique=True, verbose_name=_("Code"))
    nom_document = models.CharField(max_length=100, verbose_name=_("Name in the reference document"))
    circuit = models.CharField(
        max_length=20,
        blank=True,
        verbose_name=_("Approval levels"),
        help_text=_("In order, comma separated: N1 (line manager), RH, DE (executive director)."),
    )
    circuit_long = models.CharField(
        max_length=20,
        blank=True,
        verbose_name=_("Approval levels above the day threshold"),
    )
    anciennete_mois = models.PositiveSmallIntegerField(default=0, verbose_name=_("Required seniority (months)"))
    jouissance_mois = models.PositiveSmallIntegerField(
        null=True, blank=True, verbose_name=_("Months of service before the leave can be taken")
    )
    minimum_annuel = models.FloatField(null=True, blank=True, verbose_name=_("Days to take every year"))
    delai_demande = models.BooleanField(default=False, verbose_name=_("Notice period applies"))
    date_entree = models.BooleanField(default=False, verbose_name=_("Joining date required"))
    majorations = models.BooleanField(default=False, verbose_name=_("Receives seniority bonus days"))
    sexe = models.CharField(max_length=1, blank=True, verbose_name=_("Reserved to (F: women)"))
    stagiaires = models.BooleanField(default=False, verbose_name=_("Open to interns"))
    saisie_rh = models.BooleanField(
        default=False,
        verbose_name=_("Balance entered by HR only"),
        help_text=_("The balance is only set from the JED carry-over screen, with a supporting document."),
    )
    consomme_avant = models.CharField(
        max_length=10,
        blank=True,
        verbose_name=_("To be used before (leave type code)"),
        help_text=_("That leave type cannot be requested while days of this one remain."),
    )

    class Meta:
        verbose_name = _("JED leave type rule")
        verbose_name_plural = _("JED leave type rules")
        ordering = ["code"]

    def __str__(self):
        return self.code

    def niveaux(self, long=False):
        texte = self.circuit_long if long and self.circuit_long else self.circuit
        return [niveau.strip() for niveau in texte.split(",") if niveau.strip()]


class MajorationAnciennete(models.Model):
    """Barème daté des jours ajoutés au congé annuel selon l'ancienneté."""

    en_vigueur_le = models.DateField(verbose_name=_("In force from"))
    annees = models.PositiveSmallIntegerField(verbose_name=_("Years of service"))
    jours = models.FloatField(verbose_name=_("Bonus days"))

    class Meta:
        verbose_name = _("Seniority bonus scale line")
        verbose_name_plural = _("Seniority bonus scale")
        ordering = ["en_vigueur_le", "annees"]
        constraints = [
            models.UniqueConstraint(fields=["en_vigueur_le", "annees"], name="jed_conges_bareme_unique"),
        ]

    def __str__(self):
        return f"{self.en_vigueur_le:%Y-%m-%d} : {self.annees} → {self.jours:g}"

    @classmethod
    def bareme(cls, au):
        """Les lignes du barème en vigueur à cette date (le plus récent), ou une liste vide."""
        derniere = cls.objects.filter(en_vigueur_le__lte=au).order_by("-en_vigueur_le").first()
        if derniere is None:
            return []
        return list(cls.objects.filter(en_vigueur_le=derniere.en_vigueur_le).order_by("annees"))


class MajorationAppliquee(models.Model):
    """Trace d'une majoration ajoutée à un solde : une seule par agent, par année et par nature."""

    ANCIENNETE = "anciennete"

    employe = models.ForeignKey("employee.Employee", on_delete=models.CASCADE, verbose_name=_("Employee"))
    annee = models.PositiveSmallIntegerField(verbose_name=_("Year"))
    nature = models.CharField(max_length=20, default=ANCIENNETE, verbose_name=_("Kind"))
    jours = models.FloatField(verbose_name=_("Bonus days"))
    appreciee_au = models.DateField(verbose_name=_("Seniority assessed on"))
    appliquee_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Applied bonus")
        verbose_name_plural = _("Applied bonuses")
        ordering = ["-annee", "employe_id"]
        constraints = [
            models.UniqueConstraint(fields=["employe", "annee", "nature"], name="jed_conges_majoration_unique"),
        ]


class SaisieReliquat(models.Model):
    """
    Historique des saisies de reliquat par les RH (section 8 du document de
    référence) : qui, quand, valeur avant et après, pièce validée par l'agent.
    Une ligne ne se modifie ni ne se supprime : une correction est une nouvelle saisie.
    """

    employe = models.ForeignKey(
        "employee.Employee", on_delete=models.PROTECT, related_name="saisies_reliquat", verbose_name=_("Employee")
    )
    type_conge = models.ForeignKey("leave.LeaveType", on_delete=models.PROTECT, verbose_name=_("Leave type"))
    avant = models.FloatField(verbose_name=_("Balance before"))
    apres = models.FloatField(verbose_name=_("Balance after"))
    piece = models.FileField(upload_to="jed_conges/reliquats/", verbose_name=_("Document validated by the employee"))
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", verbose_name=_("Entered by")
    )
    saisi_le = models.DateTimeField(auto_now_add=True, verbose_name=_("Entered on"))

    class Meta:
        verbose_name = _("Carry-over entry")
        verbose_name_plural = _("Carry-over entries")
        ordering = ["-saisi_le", "-pk"]

    def __str__(self):
        return f"{self.employe_id} : {self.avant:g} → {self.apres:g}"

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError(_("A carry-over entry cannot be changed: enter a new one."))
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(_("A carry-over entry cannot be deleted."))


class SoldeDeCongeJED(HorillaModel):
    """
    Contrôle de JED sur un solde de congé de Horilla (« _inherit », sans champ
    ni table) : le solde d'un type « saisi par les RH » ne se modifie pas par
    les écrans de Horilla, seulement par la saisie des reliquats de JED.
    """

    _inherit = "leave.AvailableLeave"

    def clean(self):
        from jed_conges.reliquats import controler_solde

        controler_solde(self)


class DemandeDeCongeJED(HorillaModel):
    """
    Contrôles de JED ajoutés à ceux de Horilla sur une demande de congé, par le
    mécanisme d'extension de Horilla (« _inherit ») : aucun champ, aucune
    table, le cœur n'est pas modifié. Horilla contrôle d'abord, JED ensuite.
    """

    _inherit = "leave.LeaveRequest"

    def clean(self):
        from jed_conges.controles import controler_demande

        controler_demande(self)
