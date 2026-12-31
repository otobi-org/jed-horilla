from django.contrib import admin

from jed_socle.models import (
    BaremeParts,
    Categorie,
    Convention,
    Echelon,
    LimitesContrat,
    TypeContrat,
    TypePiece,
)


@admin.register(TypePiece, Convention)
class ListeAdmin(admin.ModelAdmin):
    list_display = ("code", "libelle", "actif")
    list_filter = ("actif",)


@admin.register(Categorie)
class CategorieAdmin(admin.ModelAdmin):
    list_display = ("convention", "code", "libelle", "cadre", "ordre", "actif")
    list_filter = ("convention", "cadre", "actif")


@admin.register(Echelon)
class EchelonAdmin(admin.ModelAdmin):
    list_display = ("categorie", "code", "libelle", "ordre", "actif")
    list_filter = ("categorie__convention", "actif")


@admin.register(TypeContrat)
class TypeContratAdmin(admin.ModelAdmin):
    list_display = ("code", "libelle", "duree_limitee", "avec_bulletin", "actif")


class TableDateeAdmin(admin.ModelAdmin):
    """Une ligne confirmée ne se supprime pas ; pas de suppression en masse."""

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.confirme:
            return False
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions


@admin.register(BaremeParts)
class BaremePartsAdmin(TableDateeAdmin):
    list_display = ("en_vigueur_le", "base_seul", "base_marie_ou_veuf_avec_enfant", "conjoint_sans_revenu",
                    "par_enfant", "maximum", "non_resident", "trimf_marie_conjoint_sans_revenu", "trimf_autres",
                    "confirme")


@admin.register(LimitesContrat)
class LimitesContratAdmin(TableDateeAdmin):
    list_display = ("en_vigueur_le", "cdd_duree_max_mois", "cdd_cumul_max_mois", "cdd_renouvellements_max",
                    "alerte_echeance_jours", "alerte_essai_jours", "confirme")
