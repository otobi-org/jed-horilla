"""
Modèles de jed_socle : listes modifiables, tables datées, dossier de l'agent et
complément de son contrat. Les tables de Horilla ne sont pas modifiées : le
dossier et le complément se rattachent à l'agent et au contrat par leur
identifiant (voir ci-dessous).

Cloison : aucun champ relationnel Django ne relie jed_socle à Horilla. Même
cachée (related_name="+"), une clé étrangère crée côté Horilla une relation
inverse que l'ORM sait suivre (sous le nom « + ») : un écran générique de
Horilla qui accepte un chemin de champ choisi par le client (export,
regroupement, tri, filtres, API) pourrait alors atteindre le dossier JED en
partant d'un agent, d'un contrat ou d'un compte. Le dossier garde donc de
simples identifiants (employe_id, contrat_id, contrat_precedent_id) ; les
contraintes de clé étrangère et la suppression en cascade sont posées en base
par la migration, hors de l'ORM. Les historiques gardent l'identifiant de
l'auteur (history_user_id), sans clé vers les comptes, et n'ont pas
d'étiquettes d'audit (pas de HorillaAuditInfo). Un test vérifie sur tous les
modèles installés, relations cachées comprises, qu'aucun ne mène à jed_socle.
"""

from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from horilla_audit.models import HorillaAuditLog
from jed_socle import regles

def _auteur():
    """Identifiant de l'auteur d'une ligne d'historique, sans clé vers les comptes."""
    return models.PositiveBigIntegerField(null=True, blank=True)


# --- listes modifiables -------------------------------------------------------


class Liste(models.Model):
    code = models.CharField(_("Code"), max_length=30)
    libelle = models.CharField(_("Label"), max_length=100)
    actif = models.BooleanField(_("Active"), default=True)

    class Meta:
        abstract = True

    def __str__(self):
        return self.libelle


class TypePiece(Liste):
    class Meta:
        verbose_name = _("Identity document type")
        verbose_name_plural = _("Identity document types")
        ordering = ["libelle"]
        constraints = [models.UniqueConstraint(fields=["code"], name="jed_socle_typepiece_code")]


class Convention(Liste):
    class Meta:
        verbose_name = _("Collective agreement")
        verbose_name_plural = _("Collective agreements")
        ordering = ["libelle"]
        constraints = [models.UniqueConstraint(fields=["code"], name="jed_socle_convention_code")]


class Categorie(Liste):
    convention = models.ForeignKey(Convention, models.PROTECT, related_name="categories",
                                   verbose_name=_("Collective agreement"))
    cadre = models.BooleanField(_("Executive (cadre)"), default=False)
    ordre = models.PositiveSmallIntegerField(_("Order"), default=0)

    class Meta:
        verbose_name = _("Category")
        verbose_name_plural = _("Categories")
        ordering = ["convention", "ordre", "code"]
        constraints = [models.UniqueConstraint(fields=["convention", "code"],
                                               name="jed_socle_categorie_code")]

    def __str__(self):
        return f"{self.code} — {self.libelle}"


class Echelon(Liste):
    categorie = models.ForeignKey(Categorie, models.PROTECT, related_name="echelons",
                                  verbose_name=_("Category"))
    ordre = models.PositiveSmallIntegerField(_("Order"), default=0)

    class Meta:
        verbose_name = _("Step (échelon)")
        verbose_name_plural = _("Steps (échelons)")
        ordering = ["categorie", "ordre", "code"]
        constraints = [models.UniqueConstraint(fields=["categorie", "code"],
                                               name="jed_socle_echelon_code")]

    def __str__(self):
        return f"{self.categorie.code} / {self.code}"


class TypeContrat(Liste):
    duree_limitee = models.BooleanField(_("Fixed term"), default=False)
    avec_bulletin = models.BooleanField(_("Paid through payroll"), default=True)

    class Meta:
        verbose_name = _("Contract type")
        verbose_name_plural = _("Contract types")
        ordering = ["libelle"]
        constraints = [models.UniqueConstraint(fields=["code"], name="jed_socle_typecontrat_code")]


# --- tables datées ------------------------------------------------------------


class TableDatee(models.Model):
    """
    Ligne datée. Tant qu'elle n'est pas confirmée, elle se corrige. Une fois
    confirmée, ses valeurs et sa date sont figées : un changement de règle se
    fait par une nouvelle ligne, avec sa propre date d'effet, pour que les
    calculs des dates passées ne changent pas. Toute modification est tracée.
    """

    en_vigueur_le = models.DateField(_("Effective from"), unique=True)
    source = models.CharField(_("Source"), max_length=200, blank=True)
    confirme = models.BooleanField(_("Confirmed"), default=False,
                                   help_text=_("Validated by the accountant or HR. A confirmed line can no longer be changed: add a new line with a new effective date."))

    class Meta:
        abstract = True
        ordering = ["-en_vigueur_le"]

    def __str__(self):
        return self.en_vigueur_le.isoformat()

    def clean(self):
        if not self.pk:
            return
        avant = type(self).objects.filter(pk=self.pk).first()
        if avant is None or not avant.confirme:
            return
        figes = [f.name for f in self._meta.concrete_fields if f.name not in ("id", "source")]
        changes = [nom for nom in figes if getattr(avant, nom) != getattr(self, nom)]
        if changes:
            raise ValidationError(_("This line is confirmed and can no longer be changed. Add a new line with a new effective date."))

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


def refuser_suppression_confirmee(sender, instance, **kwargs):
    """
    Branché sur pre_delete pour les tables datées : couvre aussi les
    suppressions en masse (QuerySet.delete, action de l'administration).
    """
    if getattr(instance, "confirme", False):
        raise ValidationError(_("This line is confirmed and can no longer be deleted."))


def _parts():
    return dict(max_digits=4, decimal_places=2)


class BaremeParts(TableDatee):
    base_seul = models.DecimalField(_("Single, divorced or widowed without dependent child"), **_parts())
    base_marie_ou_veuf_avec_enfant = models.DecimalField(_("Married, or widowed with dependent child"), **_parts())
    conjoint_sans_revenu = models.DecimalField(_("Spouse without income"), **_parts())
    par_enfant = models.DecimalField(_("Per dependent child"), **_parts())
    maximum = models.DecimalField(_("Maximum"), **_parts())
    non_resident = models.DecimalField(_("Non-resident"), **_parts())
    trimf_marie_conjoint_sans_revenu = models.DecimalField(_("TRIMF: married, spouse without income"), **_parts())
    trimf_autres = models.DecimalField(_("TRIMF: all other cases"), **_parts())

    history = HorillaAuditLog(related_name="history_set", history_user_id_field=_auteur())

    class Meta(TableDatee.Meta):
        verbose_name = _("Tax shares scale")
        verbose_name_plural = _("Tax shares scales")

    def vers_regle(self):
        return regles.Bareme(**{f.name: getattr(self, f.name) for f in regles.Bareme.__dataclass_fields__.values()})


class LimitesContrat(TableDatee):
    cdd_duree_max_mois = models.PositiveSmallIntegerField(_("Fixed-term contract: maximum length (months)"))
    cdd_cumul_max_mois = models.PositiveSmallIntegerField(_("Fixed-term contracts: maximum total (months)"))
    cdd_renouvellements_max = models.PositiveSmallIntegerField(_("Fixed-term contract: maximum renewals"))
    alerte_echeance_jours = models.PositiveSmallIntegerField(_("Alert before end of contract (days)"))
    alerte_essai_jours = models.PositiveSmallIntegerField(_("Alert before end of probation (days)"), null=True, blank=True,
                                                          help_text=_("Empty: no probation alert."))

    history = HorillaAuditLog(related_name="history_set", history_user_id_field=_auteur())

    class Meta(TableDatee.Meta):
        verbose_name = _("Contract limits")
        verbose_name_plural = _("Contract limits")

    def vers_regle(self):
        return regles.Limites(**{f.name: getattr(self, f.name) for f in regles.Limites.__dataclass_fields__.values()})


# --- dossier de l'agent -------------------------------------------------------


def _employe(pk):
    from employee.models import Employee

    return Employee.objects.entire().filter(pk=pk).first() if pk else None


def _contrat(pk):
    from payroll.models.models import Contract

    return Contract.objects.entire().filter(pk=pk).first() if pk else None


def Reference(attribut, lire):
    """
    Propriété qui lit et écrit un objet de Horilla par son identifiant, sans
    champ relationnel : `dossier.employe` relit l'agent, `dossier.employe = x`
    pose `employe_id`. Utilisable aussi en argument du constructeur (Django
    accepte les propriétés).
    """
    cache = f"_cache_{attribut}"

    def lire_objet(instance):
        pk = getattr(instance, attribut)
        objet = instance.__dict__.get(cache)
        if objet is None or objet.pk != pk:
            objet = lire(pk)
            instance.__dict__[cache] = objet
        return objet

    def ecrire_objet(instance, objet):
        setattr(instance, attribut, objet.pk if objet is not None else None)
        instance.__dict__[cache] = objet

    return property(lire_objet, ecrire_objet)


def forme(numero):
    """Numéro comparé sans espaces ni casse ; vide devient None."""
    if numero is None:
        return None
    numero = "".join(str(numero).split()).upper()
    return numero or None


class DossierSocle(models.Model):
    SITUATIONS = [
        (regles.CELIBATAIRE, _("Single")),
        (regles.MARIE, _("Married")),
        (regles.DIVORCE, _("Divorced")),
        (regles.VEUF, _("Widowed")),
    ]

    employe_id = models.PositiveBigIntegerField(_("Employee"), unique=True)
    employe = Reference("employe_id", _employe)
    type_piece = models.ForeignKey(TypePiece, models.PROTECT, null=True, blank=True,
                                   verbose_name=_("Identity document type"))
    numero_piece = models.CharField(_("Identity document number"), max_length=50, blank=True)
    matricule_registre = models.CharField(_("Register number"), max_length=30, null=True, blank=True,
                                          unique=True)
    nationalite = models.CharField(_("Nationality"), max_length=50, blank=True)
    numero_ipres = models.CharField(_("IPRES number"), max_length=30, null=True, blank=True, unique=True)
    numero_css = models.CharField(_("CSS number"), max_length=30, null=True, blank=True, unique=True)

    situation = models.CharField(_("Family situation"), max_length=20, choices=SITUATIONS,
                                 default=regles.CELIBATAIRE)
    conjoint_sans_revenu = models.BooleanField(_("Spouse without income"), default=False)
    enfants_a_charge = models.PositiveSmallIntegerField(_("Dependent children"), default=0)
    resident = models.BooleanField(_("Tax resident"), default=True)
    justificatifs_recus = models.BooleanField(_("Supporting documents received"), default=False)
    justificatifs_le = models.DateField(_("Supporting documents received on"), null=True, blank=True)

    categorie = models.ForeignKey(Categorie, models.PROTECT, null=True, blank=True,
                                  verbose_name=_("Category"))
    echelon = models.ForeignKey(Echelon, models.PROTECT, null=True, blank=True,
                                verbose_name=_("Step (échelon)"))

    history = HorillaAuditLog(related_name="history_set", history_user_id_field=_auteur())

    class Meta:
        verbose_name = _("JED record")
        verbose_name_plural = _("JED records")

    def __str__(self):
        return str(self.employe)

    @property
    def cadre(self):
        return bool(self.categorie and self.categorie.cadre)

    def situation_regle(self):
        return regles.Situation(self.situation, self.conjoint_sans_revenu, self.enfants_a_charge,
                                self.resident, self.justificatifs_recus)

    def clean(self):
        self.numero_ipres = forme(self.numero_ipres)
        self.numero_css = forme(self.numero_css)
        self.matricule_registre = (self.matricule_registre or "").strip() or None
        self.nationalite = (self.nationalite or "").strip()
        erreurs = {}
        if self.employe is None:
            erreurs[NON_FIELD_ERRORS] = _("Unknown employee.")
        if self.echelon_id and self.echelon.categorie_id != self.categorie_id:
            erreurs["echelon"] = _("This step does not belong to the selected category.")
        if self.justificatifs_le and not self.justificatifs_recus:
            erreurs["justificatifs_le"] = _("A date is given but the documents are not marked as received.")
        if erreurs:
            raise ValidationError(erreurs)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class ContratSocle(models.Model):
    contrat_id = models.PositiveBigIntegerField(_("Contract"), unique=True)
    contrat = Reference("contrat_id", _contrat)
    type_contrat = models.ForeignKey(TypeContrat, models.PROTECT, verbose_name=_("Contract type"))
    fin_essai = models.DateField(_("End of probation"), null=True, blank=True)
    contrat_precedent_id = models.PositiveBigIntegerField(_("Previous contract"), null=True, blank=True,
                                                          unique=True)
    contrat_precedent = Reference("contrat_precedent_id", _contrat)
    depose_inspection_le = models.DateField(_("Filed with the labour inspectorate on"), null=True, blank=True)

    history = HorillaAuditLog(related_name="history_set", history_user_id_field=_auteur())

    class Meta:
        verbose_name = _("JED contract details")
        verbose_name_plural = _("JED contract details")

    def __str__(self):
        return str(self.contrat)

    def chaine(self):
        """Contrats précédents, du plus récent au plus ancien."""
        vus, precedents = {self.contrat_id}, []
        courant = self.contrat_precedent
        while courant is not None:
            if courant.pk in vus:
                raise ValidationError({"contrat_precedent": _("The chain of previous contracts loops.")})
            vus.add(courant.pk)
            precedents.append(courant)
            suite = ContratSocle.objects.filter(contrat_id=courant.pk).first()
            courant = suite.contrat_precedent if suite else None
        return precedents

    @property
    def rang_renouvellement(self):
        """
        Nombre de contrats précédents dans la chaîne, quel que soit leur type
        (limite connue, voir le plan). None si la chaîne en base boucle.
        """
        try:
            return len(self.chaine())
        except ValidationError:
            return None

    def clean(self):
        if self.contrat is None:
            raise ValidationError({NON_FIELD_ERRORS: _("Unknown contract.")})
        erreurs = {}
        if self.contrat_precedent_id and self.contrat_precedent is None:
            erreurs["contrat_precedent"] = _("Unknown contract.")
        elif self.contrat_precedent_id:
            if self.contrat_precedent_id == self.contrat_id:
                erreurs["contrat_precedent"] = _("A contract cannot follow itself.")
            elif self.contrat_precedent.employee_id_id != self.contrat.employee_id_id:
                erreurs["contrat_precedent"] = _("The previous contract belongs to another employee.")
            elif self.contrat_precedent.contract_start_date >= self.contrat.contract_start_date:
                erreurs["contrat_precedent"] = _("The previous contract must start before this one.")
            else:
                try:
                    self.chaine()
                except ValidationError as erreur:
                    erreurs.update(erreur.message_dict)
        if self.fin_essai and self.fin_essai < self.contrat.contract_start_date:
            erreurs["fin_essai"] = _("The probation ends before the contract starts.")
        elif self.fin_essai and self.contrat.contract_end_date and self.fin_essai > self.contrat.contract_end_date:
            erreurs["fin_essai"] = _("The probation ends after the contract.")
        if erreurs:
            raise ValidationError(erreurs)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


for _modele in (BaremeParts, LimitesContrat):
    models.signals.pre_delete.connect(refuser_suppression_confirmee, sender=_modele,
                                      dispatch_uid=f"jed_socle_confirmee_{_modele.__name__}")


def supprimer_avec_l_agent(sender, instance, **kwargs):
    """
    Avant la suppression d'un agent ou d'un contrat dans Horilla : supprime
    par l'ORM le dossier ou le complément, pour garder la ligne de suppression
    dans l'historique. Les contraintes posées en base (cascade) restent le
    filet quand une suppression passe à côté de l'ORM.
    """
    from employee.models import Employee

    if isinstance(instance, Employee):
        for dossier in DossierSocle.objects.filter(employe_id=instance.pk):
            dossier.delete()
    else:
        ContratSocle.objects.filter(contrat_precedent_id=instance.pk).update(contrat_precedent_id=None)
        for complement in ContratSocle.objects.filter(contrat_id=instance.pk):
            complement.delete()


def brancher_suppressions():
    from employee.models import Employee
    from payroll.models.models import Contract

    for modele in (Employee, Contract):
        models.signals.pre_delete.connect(supprimer_avec_l_agent, sender=modele,
                                          dispatch_uid=f"jed_socle_suppression_{modele.__name__}")
