from django.urls import path

from jed_fiches_poste import views

urlpatterns = [
    path("", views.liste, name="jed-fiches-poste-liste"),
    path("reglages/", views.depuis_reglages, name="jed-fiches-poste-reglages"),
    path("postes-sans-fiche/", views.postes_sans_fiche, name="jed-fiches-poste-sans-fiche"),
    path("creer/", views.creer, name="jed-fiches-poste-creer"),
    path("<int:pk>/", views.detail, name="jed-fiches-poste-detail"),
    path("<int:pk>/modifier/", views.modifier, name="jed-fiches-poste-modifier"),
    path("<int:pk>/nouvelle-version/", views.reviser, name="jed-fiches-poste-reviser"),
    path("<int:pk>/dupliquer/", views.dupliquer, name="jed-fiches-poste-dupliquer"),
    path("<int:pk>/valider/", views.valider, name="jed-fiches-poste-valider"),
    path("<int:pk>/archiver/", views.archiver, name="jed-fiches-poste-archiver"),
    path("<int:pk>/creer-offre/", views.creer_offre, name="jed-fiches-poste-offre"),
    path("<int:pk>/pdf/", views.pdf, name="jed-fiches-poste-pdf"),
    path("<int:pk>/fichier/", views.fichier, name="jed-fiches-poste-fichier"),
    path("employe/<int:pk>/", views.onglet_employe, name="jed-fiches-poste-onglet"),
]
