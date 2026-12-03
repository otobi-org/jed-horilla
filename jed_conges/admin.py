from django.contrib import admin

from jed_conges.models import ElementParametre, MajorationAnciennete, MajorationAppliquee, RegleTypeConge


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
