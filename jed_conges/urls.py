from django.urls import path

from jed_conges import views

urlpatterns = [
    path("reliquats/", views.liste, name="jed-conges-reliquats"),
    path("reliquats/<int:pk>/piece/", views.piece, name="jed-conges-reliquat-piece"),
]
