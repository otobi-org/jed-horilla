# Entrée « Fiches de poste » dans les réglages, rubrique « Organisation »

3 décembre 2026. Demande du chef de projet. Statut : appliquée ; procédé accepté par le chef de projet le 3 décembre 2026 au regard de la règle 1.

## Décision

`jed_fiches_poste` ajoute une entrée « Fiches de poste » à la rubrique « Organisation » de la page Réglages, juste après « Postes ». Elle est visible de ceux qui voient déjà le menu « Fiches de poste » (RH et responsables) et mène à la liste des fiches.

## Comment

- La rubrique est la classe `BaseSettings` de `base/sidebar.py`, dans le cœur. Au démarrage, `jed_fiches_poste/reglages.py` insère une entrée dans sa liste `items`. Aucun fichier du cœur n'est modifié.
- Le point d'extension prévu par Horilla (`@settings_menu.register`) ne crée que des rubriques entières : s'en servir aurait affiché un second bloc « Organisation ».
- La colonne des réglages charge ses liens par htmx dans son panneau. La liste des fiches n'y tient pas : l'entrée pointe donc sur une vue relais (`/fiches-poste/reglages/`) qui renvoie le navigateur vers la liste.

## Limite à connaître

C'est une modification, à l'exécution, d'une structure du cœur qui n'est pas faite pour cela. Si une version future de Horilla renomme `BaseSettings` ou réorganise la rubrique, l'entrée disparaît et un avertissement est écrit dans le journal de l'application ; le site démarre quand même. À revérifier à chaque montée de version.

## Non vérifié par les tests

Le comportement htmx du clic dans un navigateur : à contrôler à la recette.
