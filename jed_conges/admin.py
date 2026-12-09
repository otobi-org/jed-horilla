from django.contrib import admin

from jed_conges.models import (
    ElementParametre,
    MajorationAnciennete,
    MajorationAppliquee,
    RegleTypeConge,
    SaisieReliquat,
)


@admin.register(RegleTypeConge)
class RegleTypeCongeAdmin(admin.ModelAdmin):
    list_display = ("code", "type_conge", "circuit", "circuit_long", "anciennete_mois", "minimum_annuel")


@admin.register(MajorationAnciennete)
class MajorationAncienneteAdmin(admin.ModelAdmin):
    list_display = ("en_vigueur_le", "annees", "jours")
    list_filter = ("en_vigueur_le",)


@admin.register(MajorationAppliquee)
class MajorationAppliqueeAdmin(admin.ModelAdmin):
    list_display = ("employe", "annee", "nature", "jours", "appreciee_au")
    list_filter = ("annee", "nature")
    readonly_fields = ("employe", "annee", "nature", "jours", "appreciee_au")


@admin.register(ElementParametre)
class ElementParametreAdmin(admin.ModelAdmin):
    list_display = ("code", "genre", "objet_id", "ecrit_le")
    list_filter = ("genre",)


@admin.register(SaisieReliquat)
class SaisieReliquatAdmin(admin.ModelAdmin):
    """Lecture seule : une saisie de reliquat ne se crée que par l'écran des RH."""

    list_display = ("saisi_le", "employe", "avant", "apres", "auteur")
    readonly_fields = ("employe", "type_conge", "avant", "apres", "piece", "auteur", "saisi_le")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
