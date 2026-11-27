# GESTION BAR — Gestion du stock et du personnel

Application **desktop** (fenêtre native, sans navigateur) pour gérer le stock,
les ventes, les échanges de boissons et le personnel d'un bar.

- Python 3.10+ — Tkinter/ttk (inclus avec Python) — SQLite (`gestion_bar.db`)
- **Aucune dépendance externe obligatoire**
- Interface 100 % en français, devise configurable (Francs congolais : FC)

---

## 1. Installation

1. Installer **Python 3.10 ou plus récent** depuis <https://www.python.org/downloads/>.
   Sous Windows, cocher *« Add Python to PATH »* et garder l'option *« tcl/tk and IDLE »*
   (cochée par défaut) : c'est elle qui fournit Tkinter.
2. Copier le dossier `gestion_bar/` où vous voulez sur l'ordinateur.
3. (Facultatif) `pip install -r requirements.txt` — le fichier ne contient que des
   dépendances optionnelles, commentées par défaut.

## 2. Lancement

- **Double-clic** sur `main.py`, ou
- en ligne de commande, dans le dossier du projet : `python main.py`
  (`py main.py` sous Windows).

Astuce Windows : renommer `main.py` en `main.pyw` évite l'ouverture de la fenêtre
noire de console.

La base `gestion_bar.db` est créée automatiquement au premier lancement, avec les
comptes par défaut ci-dessous. **Sauvegarde** : il suffit de copier ce fichier.

## 3. Comptes par défaut

| Utilisateur  | Mot de passe | Rôle        |
|--------------|--------------|-------------|
| `superadmin` | `admin123`   | superadmin  |
| `manager1`   | `manager123` | manager     |
| `caisse1`    | `caisse123`  | caissier    |
| `serveur1`   | `serv123`    | serveur     |

> **Changez ces mots de passe dès la première connexion**
> (onglet *Utilisateurs* → *Changer le mot de passe*) : ils sont publics.

## 4. Rôles et privilèges

Les onglets non autorisés sont masqués ; les boutons non autorisés sont grisés.

| Fonction                       | superadmin | manager | caissier | serveur |
|--------------------------------|:---------:|:-------:|:--------:|:-------:|
| Consulter le stock             | ✔ | ✔ | ✔ | ✔ |
| Entrées / sorties de stock     | ✔ | ✔ |   |   |
| Gérer les boissons             | ✔ | ✔ |   |   |
| Ventes                         | ✔ | ✔ | ✔ |   |
| Échanges de boissons           | ✔ | ✔ | ✔ |   |
| Personnel                      | ✔ | ✔ (sauf managers) |   |   |
| Utilisateurs (comptes)         | ✔ |   |   |   |
| Rapports                       | ✔ | ✔ | ✔ (sans le personnel) |   |

Règles du personnel : un manager ne peut ni ajouter, ni modifier, ni désactiver,
ni supprimer un autre manager ; seul le superadmin le peut. Personne ne peut
désactiver ou supprimer sa propre fiche.

## 5. Utilisation rapide

- **Stock** : tableau avec état 🟢 OK / 🔴 ALERTE (ligne rouge). Un **bandeau rouge**
  s'affiche en haut de la fenêtre dès qu'une boisson passe sous son seuil
  (seuil = quantité initiale × 0,5). Sélectionner une ligne affiche son historique.
- **Ventes** : choisir la boisson et la quantité ; le prix total s'affiche en
  temps réel, le stock est vérifié puis déduit à la validation.
- **Échanges** : boisson rendue + boisson prise + quantité ; la différence est
  calculée en direct (« Le client doit payer X FC de plus » / « Rembourser X FC »).
  Les deux stocks sont diminués (voir `REMETTRE_BOISSON_RENDUE_EN_STOCK` dans `config.py`).
- **Personnel** : ajout (avec création facultative d'un compte de connexion lié),
  recherche, filtres rôle/statut, modification (double-clic), désactivation,
  réintégration, suppression définitive. La désactivation et la suppression demandent
  un **motif** et une **date de fin**. La suppression demande une double confirmation :
  les données personnelles et le compte sont effacés, l'historique des ventes,
  échanges et mouvements est conservé mais **anonymisé** (« Employé supprimé »).
- **Utilisateurs** : lister, ajouter, activer/désactiver, changer le mot de passe,
  supprimer (impossible pour son propre compte et pour le dernier superadmin).
- **Rapports** : recettes du jour, mouvements (filtres boisson + dates), échanges,
  top 5 des ventes, boissons en alerte, personnel actif/inactif.

## 6. Structure du projet

```
gestion_bar/
├── main.py            Point d'entrée : connexion → application → déconnexion
├── config.py          Paramètres (devise, couleurs, rôles, permissions, comptes par défaut)
├── database.py        Connexion SQLite, création des tables, comptes initiaux
├── auth.py            Session, authentification, contrôle des privilèges
├── utils.py           Hachage, dates, formats, validations, ErreurMetier
├── modules/           LOGIQUE MÉTIER (aucune dépendance à Tkinter)
│   ├── boissons.py        Ajout / modification / suppression, seuil d'alerte
│   ├── stock.py           État, entrées, sorties, historique des mouvements
│   ├── ventes.py          Vente avec contrôle et déduction du stock
│   ├── echanges.py        Échange, différence de prix, double mouvement de stock
│   ├── personnel.py       Employés : droits, désactivation, suppression anonymisante
│   ├── utilisateurs.py    Comptes de connexion et garde-fous
│   └── rapports.py        Recettes, top ventes, alertes, listes
└── ui/                INTERFACE (Tkinter/ttk)
    ├── style.py            Thème + composants partagés (Tableau, Dialogue, …)
    ├── fenetre_login.py    Écran de connexion
    ├── fenetre_principale.py   En-tête, bandeau d'alerte, onglets selon le rôle
    └── onglet_*.py         Un onglet par fonctionnalité
```

Principe : chaque action métier vérifie elle-même le droit de l'utilisateur
(`auth.exiger`) ; l'interface se contente de masquer/griser et d'afficher les
erreurs (`ErreurMetier`) dans des boîtes de dialogue.

### Ajouter une fonctionnalité

1. Écrire la logique dans `modules/mon_module.py` (avec `exiger("ma_permission")`).
2. Déclarer la permission dans `config.PERMISSIONS`.
3. Créer `ui/onglet_mon_module.py` (classe fille de `OngletBase`, méthode `rafraichir`).
4. Ajouter une ligne dans `ONGLETS` de `ui/fenetre_principale.py`.

## 7. Configuration (`config.py`)

| Paramètre                          | Rôle |
|------------------------------------|------|
| `DEVISE`                           | Devise affichée (« FC ») |
| `COEFFICIENT_SEUIL`                | Seuil d'alerte = quantité initiale × coefficient (0,5) |
| `LONGUEUR_MIN_MOT_DE_PASSE`        | Longueur minimale des mots de passe (6) |
| `REMETTRE_BOISSON_RENDUE_EN_STOCK` | `True` : la boisson rendue lors d'un échange revient en stock |
| `COULEURS`, `ETAT_OK`, `ETAT_ALERTE` | Thème et libellés d'état |

## 8. Générer un fichier .exe (Windows)

```bat
pip install pyinstaller
cd gestion_bar
pyinstaller --noconsole --onefile --name GestionBar main.py
```

L'exécutable est créé dans `dist\GestionBar.exe` : il se lance par double-clic, sans
Python installé sur l'ordinateur cible. Au premier lancement, la base `gestion_bar.db`
est créée **à côté du .exe** (c'est pourquoi on peut le placer dans un dossier dédié,
par exemple `C:\GestionBar\`). Pour ajouter une icône : `--icon icone.ico`.

Le .exe doit être fabriqué sous Windows pour fonctionner sous Windows.

## 9. Dépannage

- **`No module named 'tkinter'`** : sous Linux, `sudo apt install python3-tk` ;
  sous Windows, relancer l'installateur de Python et cocher *tcl/tk*.
- **Les pastilles 🟢 / 🔴 s'affichent mal** (carrés ou noir et blanc) selon la police
  du système : modifier `ETAT_OK` / `ETAT_ALERTE` dans `config.py`
  (par exemple `"OK"` / `"ALERTE"`). Les lignes en alerte restent colorées en rouge.
- **Mot de passe superadmin perdu** : supprimer `gestion_bar.db` recrée une base vide avec
  les comptes par défaut (toutes les données seront perdues : sauvegardez avant).

## 10. Évolutions possibles

- Photos des employés (champ `photo` déjà prévu en base) avec `pillow`.
- Export PDF des rapports avec `reportlab`.

## Fabriquer le .exe Windows depuis Ubuntu

Un .exe ne peut pas être fabriqué directement sous Ubuntu. Deux solutions :

1. **GitHub Actions (recommandé, gratuit)** : crée un dépôt GitHub **privé**, pousse le contenu
   de ce dossier (le fichier `.gitignore` empêche d'envoyer ta base `.db`), puis ouvre
   l'onglet *Actions* > *Construire GestionBar.exe* > *Run workflow*. Après quelques minutes,
   télécharge `GestionBar-windows` dans *Artifacts* : il contient `GestionBar.exe`.
2. **Sur un PC Windows** (avec Python) : double-clique sur `construire_exe.bat`.
   L'exécutable est créé dans `dist\GestionBar.exe`.

Sous Ubuntu, pour simplement lancer l'application : `sudo apt install python3-tk` puis
`python3 main.py`.
