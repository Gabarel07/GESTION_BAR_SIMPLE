# GESTION BAR — version 1.4.0 : notes de modification

## Nouveau nom : GESTION BAR
- « Bar L'Ange » devient « GESTION BAR » partout : fenêtres, en-têtes, PDF, README, .exe (GestionBar.exe).
- Le dossier du projet s'appelle maintenant `gestion_bar/` et la base `gestion_bar.db`.
- Ton ancienne base `ange_bar.db` est reprise automatiquement : copie-la à côté de l'application,
  elle est copiée vers `gestion_bar.db` au premier lancement (l'original reste intact).

## Impression PDF (nouvel onglet « Impression »)
- Rapport du jour : détail par boisson (A, B, total, reste, vendu, prix, recette, coût, bénéfice),
  résultat de la journée (brut, dépenses, net), arrivages et dépenses du jour. Format paysage.
- Rapport de la semaine (lundi au dimanche) : résultat par jour, par boisson et total de la semaine.
- Mêmes chiffres que l'onglet Rapports. Les PDF sont enregistrés dans le dossier « rapports »
  à côté de l'application et s'ouvrent automatiquement (pour imprimer).
- Aucune installation : le générateur de PDF est inclus (modules/pdf.py).

## Fabriquer le .exe Windows
- `construire_exe.bat` (sous Windows) ou `.github/workflows/windows-exe.yml` (GitHub Actions,
  depuis Ubuntu). Voir README.md. Non testé ici (pas de Windows disponible).

## Nouvelle boisson (casiers)
- Tu saisis : nombre de casiers, bouteilles par casier, prix d'achat du casier, prix de vente (1 bouteille).
- Calculé automatiquement, en direct :
  - prix d'achat unitaire = prix du casier ÷ bouteilles par casier
  - quantité initiale = casiers × bouteilles par casier (0 casier = pas de stock de départ)
  - coût total d'achat = casiers × prix du casier
  - bénéfice par bouteille et marge (en % du prix de vente)
- Le prix de vente doit être supérieur au prix d'achat unitaire, sinon l'enregistrement est refusé.
- Seuil d'alerte = 50 % de la quantité initiale ; sans stock de départ, 1 casier.
- Anciennes boissons : migrées avec 1 bouteille par casier. Ouvre « Modifier » une fois pour
  saisir le vrai nombre de bouteilles par casier et le vrai prix du casier.

## Entrée stock (A + B)
- L'arrivage se saisit en casiers (+ bouteilles seules en option) : 2 casiers de 24 + 5 = 53 bouteilles.
- A = reste de la veille, reporté automatiquement (non modifiable).
- B = cumul des ajouts du jour : chaque saisie S'AJOUTE (10 puis 5 = 15).
- Total = A + B. Détail de chaque ajout (heure, quantité, prix, opérateur) sous le tableau.
- « Annuler l'ajout sélectionné » corrige une erreur ; le cumul et les ventes sont recalculés.
- Un ajout après la saisie du reste du soir est refusé : il se saisit à la date du lendemain.
- Prix d'achat du casier de l'arrivage (facultatif) : le coût de la boisson devient la moyenne pondérée.
  (Annuler un ajout ne remet pas l'ancien coût moyen.)

## Bénéfices
- Une seule source : les journées clôturées (reste saisi). Recettes du jour, période,
  historique et Top 5 donnent maintenant les mêmes chiffres.
- Prix de vente et d'achat figés à la saisie du reste : changer un prix ne modifie plus le passé.
- Coût arrondi au franc ligne par ligne : chaque total est exactement la somme des lignes.
- Ligne à bénéfice négatif affichée en rouge (vente à perte).
- Corriger un ancien reste recalcule les jours suivants ; si cela devient incohérent, c'est refusé.

## Autres
- « Supprimer » une boisson = archiver : elle disparaît des listes, ses ventes restent dans les rapports.
- Dates dans le futur refusées. Dates ou nombres invalides : message d'erreur au lieu d'un silence.
- Anciennes bases : migration automatique au démarrage (copie ta base ange_bar.db ou gestion_bar.db dans ce dossier).

## Non modifié (à décider)
- Mot de passe superadmin `admin123` et hachage SHA-256.
- Suppression de tous les comptes sauf superadmin à chaque démarrage.
- Code mort de l'ancienne version (ventes, échanges, personnel, utilisateurs).
