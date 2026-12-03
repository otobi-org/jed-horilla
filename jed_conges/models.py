import hashlib

from django.db import models


class ElementParametre(models.Model):
    """
    Trace d'une ligne écrite dans Horilla par une commande de paramétrage de
    jed_conges : un jour férié, un type de congé, un jour de repos.

    Les modèles de Horilla ne sont pas modifiés : la trace garde, à part,
    l'identifiant de la ligne et l'empreinte de ce que la commande y a écrit.
    Elle dit si la ligne a été modifiée ou supprimée dans Horilla depuis.
    """

    FERIE, TYPE, REPOS = "ferie", "type", "repos"
    GENRES = [(FERIE, "Jour férié"), (TYPE, "Type de congé"), (REPOS, "Jour de repos hebdomadaire")]

    code = models.CharField(max_length=80, unique=True)
    genre = models.CharField(max_length=20, choices=GENRES)
    objet_id = models.PositiveBigIntegerField()
    empreinte = models.CharField(max_length=64)
    ecrit_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Élément paramétré"
        verbose_name_plural = "Éléments paramétrés"
        ordering = ["genre", "code"]

    def __str__(self):
        return self.code


def empreinte(*valeurs):
    texte = "\x1f".join(str(valeur) for valeur in valeurs)
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()
