import hashlib

from django.db import models


class ElementImporte(models.Model):
    """
    Trace d'un élément écrit dans Horilla par l'import du document « Éthique
    et discipline » : une politique, un type d'action disciplinaire ou une
    question de la FAQ.

    Les modèles de Horilla ne sont pas modifiés : la trace garde, à part,
    l'identifiant de la ligne et l'empreinte de ce que l'import y a écrit.
    Elle dit si la ligne a été modifiée ou supprimée dans Horilla depuis.
    """

    POLITIQUE, TYPE, QUESTION = "politique", "type", "question"
    GENRES = [(POLITIQUE, "Politique"), (TYPE, "Type d'action disciplinaire"), (QUESTION, "Question de la FAQ")]

    code = models.CharField(max_length=20, unique=True)
    genre = models.CharField(max_length=20, choices=GENRES)
    objet_id = models.PositiveBigIntegerField()
    empreinte = models.CharField(max_length=64)
    importe_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Élément importé"
        verbose_name_plural = "Éléments importés"
        ordering = ["genre", "code"]

    def __str__(self):
        return self.code


def empreinte(*valeurs):
    texte = "\x1f".join(str(valeur) for valeur in valeurs)
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()
