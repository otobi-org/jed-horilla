from django.urls import path

from jed_socle import views

urlpatterns = [
    path("alertes/", views.alertes, name="jed-socle-alertes"),
    path("employe/<int:pk>/", views.onglet_socle, name="jed-socle-onglet"),
    path("employe/<int:pk>/modifier/", views.modifier, name="jed-socle-modifier"),
    path("contrat/<int:pk>/", views.contrat, name="jed-socle-contrat"),
]
