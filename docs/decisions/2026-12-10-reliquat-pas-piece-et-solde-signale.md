# Reliquat : pas de saisie, pièce jointe, solde signalé sans être bloqué

10 décembre 2026. Lot L3. Décisions du chef de projet du 10 décembre 2026, sur trois points relevés par la relecture de `lot-L3/demarrage-2027`.

## Ce qui est décidé

1. **Pas de saisie : la demi-journée.** Le reliquat se saisit par pas de 0,5 jour ; toute autre valeur est refusée. Une demande de congé ne pose que des journées ou des demi-journées : un reste de 0,3 jour ne pourrait jamais être posé et bloquerait le congé annuel. Réglage `JED_CONGES_PAS_RELIQUAT`.
2. **Pièce jointe : PDF ou image, 10 Mo au plus.** Extensions `pdf`, `jpg`, `jpeg`, `png`. Réglages `JED_CONGES_PIECE_EXTENSIONS` et `JED_CONGES_PIECE_TAILLE_MAX_MO`. Le contenu du fichier doit commencer comme son type l'annonce.
3. **Solde de reliquat : signaler, ne pas bloquer.** Le formulaire de modification d'un solde de Horilla refuse déjà de changer un reliquat. Les autres chemins de Horilla (mise à jour en lot, ajout de jours, suppression d'un solde, approbation d'une demande d'allocation) ne sont pas bloqués : les bloquer demanderait un correctif à l'exécution du comportement du cœur. `jed_conges_controle` signale un reliquat plus haut que la dernière saisie des RH, supprimé après une saisie, ou plus bas que la dernière saisie une fois déduits les congés pris.

## Ce qui n'est pas décidé

- Date de lancement des majorations d'ancienneté : lancées au 1er janvier 2027, elles donnent plus de 0 jour à un agent ancien, contre le cas de recette 11.
- Une demande de reliquat peut-elle porter sur des dates antérieures au 1er janvier 2027.
- Second regard quand un membre du groupe RH saisit son propre reliquat.

## Limite du signalement

Le contrôle déduit tous les congés pris par l'agent sur le type, avant comme après la dernière saisie. Une baisse plus petite que les congés pris avant cette saisie n'est pas vue. Les quatre chemins de Horilla cités ont été établis par lecture du cœur, pas en les exécutant.
