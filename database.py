"""Accès à la base SQLite : connexion, création des tables, données initiales."""
import shutil
import sqlite3
from contextlib import contextmanager

import config
from utils import hacher_mot_de_passe, maintenant

SCHEMA = """
CREATE TABLE IF NOT EXISTS utilisateurs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    nom_utilisateur TEXT NOT NULL UNIQUE COLLATE NOCASE,
    mot_de_passe    TEXT NOT NULL,
    role            TEXT NOT NULL,
    actif           INTEGER NOT NULL DEFAULT 1,
    date_creation   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS personnel (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    nom            TEXT NOT NULL,
    prenom         TEXT NOT NULL,
    telephone      TEXT,
    adresse        TEXT,
    role           TEXT NOT NULL,
    date_embauche  TEXT NOT NULL,
    salaire        REAL,
    statut         TEXT NOT NULL DEFAULT 'actif',
    date_fin       TEXT,
    motif_fin      TEXT,
    utilisateur_id INTEGER,
    photo          TEXT
);

CREATE TABLE IF NOT EXISTS boissons (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    nom              TEXT NOT NULL UNIQUE COLLATE NOCASE,
    categorie        TEXT,
    fournisseur      TEXT,
    prix_achat       REAL NOT NULL DEFAULT 0,
    prix_achat_unitaire REAL NOT NULL DEFAULT 0,
    prix_vente       REAL NOT NULL DEFAULT 0,
    quantite_initiale INTEGER NOT NULL DEFAULT 0,
    quantite         INTEGER NOT NULL DEFAULT 0,
    seuil_alerte     REAL NOT NULL DEFAULT 0,
    actif            INTEGER NOT NULL DEFAULT 1,
    nb_casiers       INTEGER NOT NULL DEFAULT 0,
    bouteilles_par_casier INTEGER NOT NULL DEFAULT 1
);

-- L'historique garde le nom des boissons et des opérateurs (copie) afin de
-- rester lisible même après suppression ou anonymisation.
CREATE TABLE IF NOT EXISTS mouvements (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    boisson_id     INTEGER,
    boisson_nom    TEXT NOT NULL,
    type           TEXT NOT NULL,
    quantite       INTEGER NOT NULL,
    motif          TEXT,
    date_mouvement TEXT NOT NULL,
    utilisateur_id INTEGER,
    operateur      TEXT
);

CREATE TABLE IF NOT EXISTS ventes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    boisson_id     INTEGER,
    boisson_nom    TEXT NOT NULL,
    quantite       INTEGER NOT NULL,
    prix_unitaire  REAL NOT NULL,
    prix_achat_unitaire REAL NOT NULL DEFAULT 0,
    total          REAL NOT NULL,
    date_vente     TEXT NOT NULL,
    utilisateur_id INTEGER,
    operateur      TEXT
);

CREATE TABLE IF NOT EXISTS echanges (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    boisson_rendue_id  INTEGER,
    nom_rendue         TEXT NOT NULL,
    boisson_prise_id   INTEGER,
    nom_prise          TEXT NOT NULL,
    quantite           INTEGER NOT NULL,
    prix_rendue        REAL NOT NULL,
    prix_prise         REAL NOT NULL,
    difference         REAL NOT NULL,
    date_echange       TEXT NOT NULL,
    utilisateur_id     INTEGER,
    operateur          TEXT
);

CREATE TABLE IF NOT EXISTS depenses (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    libelle         TEXT NOT NULL,
    categorie       TEXT,
    montant         REAL NOT NULL,
    date_depense    TEXT NOT NULL,
    note            TEXT,
    utilisateur_id  INTEGER,
    operateur       TEXT
);

CREATE TABLE IF NOT EXISTS suivis_journaliers (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    boisson_id         INTEGER NOT NULL,
    boisson_nom        TEXT NOT NULL,
    date_jour          TEXT NOT NULL,
    stock_initial      INTEGER NOT NULL DEFAULT 0,
    entrees            INTEGER NOT NULL DEFAULT 0,
    stock_restant      INTEGER NOT NULL DEFAULT 0,
    reste_enregistre   INTEGER NOT NULL DEFAULT 0,
    quantite_vendue    INTEGER NOT NULL DEFAULT 0,
    recette            REAL NOT NULL DEFAULT 0,
    prix_unitaire      REAL NOT NULL DEFAULT 0,
    prix_achat_unitaire REAL NOT NULL DEFAULT 0,
    utilisateur_id     INTEGER,
    operateur          TEXT,
    date_modification  TEXT NOT NULL,
    UNIQUE (boisson_id, date_jour)
);

-- Détail de chaque ajout de stock (le cumul du jour est dans suivis_journaliers.entrees)
CREATE TABLE IF NOT EXISTS ajouts_stock (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    boisson_id          INTEGER NOT NULL,
    boisson_nom         TEXT NOT NULL,
    date_jour           TEXT NOT NULL,
    quantite            INTEGER NOT NULL,
    casiers             INTEGER NOT NULL DEFAULT 0,
    prix_achat_unitaire REAL,
    date_ajout          TEXT NOT NULL,
    utilisateur_id      INTEGER,
    operateur           TEXT
);

CREATE INDEX IF NOT EXISTS idx_ajouts_boisson_jour ON ajouts_stock(boisson_id, date_jour);
CREATE INDEX IF NOT EXISTS idx_mouvements_date ON mouvements(date_mouvement);
CREATE INDEX IF NOT EXISTS idx_ventes_date ON ventes(date_vente);
CREATE INDEX IF NOT EXISTS idx_echanges_date ON echanges(date_echange);
CREATE INDEX IF NOT EXISTS idx_depenses_date ON depenses(date_depense);
CREATE INDEX IF NOT EXISTS idx_suivis_journalier_date ON suivis_journaliers(date_jour);
"""


def get_connection():
    """Ouvre une connexion SQLite (lignes accessibles par nom de colonne)."""
    connexion = sqlite3.connect(config.CHEMIN_BD)
    connexion.row_factory = sqlite3.Row
    return connexion


@contextmanager
def connexion():
    """Contexte transactionnel : validation si tout va bien, sinon annulation."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def clause_dates(colonne, date_debut=None, date_fin=None):
    """Construit un filtre SQL sur une période (dates ISO AAAA-MM-JJ)."""
    sql, params = "", []
    if date_debut:
        sql += f" AND {colonne} >= ?"
        params.append(f"{date_debut} 00:00:00")
    if date_fin:
        sql += f" AND {colonne} <= ?"
        params.append(f"{date_fin} 23:59:59")
    return sql, params


def _reprendre_ancienne_base():
    """Projet renommé : si seule l'ancienne base « ange_bar.db » existe à côté
    de l'application, elle est copiée vers la nouvelle (l'originale reste)."""
    ancienne, nouvelle = config.ANCIEN_CHEMIN_BD, config.CHEMIN_BD
    if (not nouvelle.exists() and ancienne.exists()
            and ancienne.parent == nouvelle.parent):
        shutil.copy2(ancienne, nouvelle)


def init_db():
    """Crée les tables puis garantit l’existence d’un seul compte superadmin."""
    _reprendre_ancienne_base()
    with connexion() as conn:
        conn.executescript(SCHEMA)

        colonnes_boissons = {ligne["name"] for ligne in conn.execute(
            "PRAGMA table_info(boissons)").fetchall()}
        if "prix_achat" not in colonnes_boissons:
            conn.execute(
                "ALTER TABLE boissons ADD COLUMN "
                "prix_achat REAL NOT NULL DEFAULT 0"
            )
        if "prix_achat_unitaire" not in colonnes_boissons:
            conn.execute(
                "ALTER TABLE boissons ADD COLUMN "
                "prix_achat_unitaire REAL NOT NULL DEFAULT 0"
            )
            conn.execute(
                "UPDATE boissons SET prix_achat_unitaire = "
                "CASE WHEN quantite_initiale > 0 THEN "
                "prix_achat / quantite_initiale ELSE prix_achat END "
                "WHERE prix_achat_unitaire = 0"
            )

        if "actif" not in colonnes_boissons:
            conn.execute(
                "ALTER TABLE boissons ADD COLUMN actif INTEGER NOT NULL DEFAULT 1")

        if "bouteilles_par_casier" not in colonnes_boissons:
            conn.execute("ALTER TABLE boissons ADD COLUMN "
                         "nb_casiers INTEGER NOT NULL DEFAULT 0")
            conn.execute("ALTER TABLE boissons ADD COLUMN "
                         "bouteilles_par_casier INTEGER NOT NULL DEFAULT 1")
            # Anciennes boissons : 1 « casier » = 1 bouteille, donc le prix du
            # casier est le prix d'une bouteille.
            conn.execute("UPDATE boissons SET nb_casiers = quantite_initiale, "
                         "prix_achat = prix_achat_unitaire")
        colonnes_ajouts = {ligne["name"] for ligne in conn.execute(
            "PRAGMA table_info(ajouts_stock)").fetchall()}
        if "casiers" not in colonnes_ajouts:
            conn.execute("ALTER TABLE ajouts_stock ADD COLUMN "
                         "casiers INTEGER NOT NULL DEFAULT 0")

        # Anciennes bases : chaque « entrée du jour » déjà saisie devient un
        # ajout, pour que le détail corresponde au cumul.
        conn.execute(
            "INSERT INTO ajouts_stock (boisson_id, boisson_nom, date_jour, "
            "quantite, prix_achat_unitaire, date_ajout, utilisateur_id, "
            "operateur) SELECT s.boisson_id, s.boisson_nom, s.date_jour, "
            "s.entrees, NULL, s.date_jour || ' 00:00:00', s.utilisateur_id, "
            "s.operateur FROM suivis_journaliers s WHERE s.entrees > 0 AND "
            "NOT EXISTS (SELECT 1 FROM ajouts_stock a WHERE "
            "a.boisson_id = s.boisson_id AND a.date_jour = s.date_jour)")

        colonnes_ventes = {ligne["name"] for ligne in conn.execute(
            "PRAGMA table_info(ventes)").fetchall()}
        if "prix_achat_unitaire" not in colonnes_ventes:
            conn.execute(
                "ALTER TABLE ventes ADD COLUMN "
                "prix_achat_unitaire REAL NOT NULL DEFAULT 0"
            )
            conn.execute(
                "UPDATE ventes SET prix_achat_unitaire = COALESCE(("
                "SELECT prix_achat_unitaire FROM boissons "
                "WHERE boissons.id = ventes.boisson_id), 0)"
            )

        colonnes_suivis = {ligne["name"] for ligne in conn.execute(
            "PRAGMA table_info(suivis_journaliers)").fetchall()}
        if "prix_achat_unitaire" not in colonnes_suivis:
            conn.execute(
                "ALTER TABLE suivis_journaliers ADD COLUMN "
                "prix_achat_unitaire REAL NOT NULL DEFAULT 0"
            )
            conn.execute(
                "UPDATE suivis_journaliers SET prix_achat_unitaire = COALESCE(("
                "SELECT prix_achat_unitaire FROM boissons "
                "WHERE boissons.id = suivis_journaliers.boisson_id), 0)"
            )

        superadmin = conn.execute(
            "SELECT id FROM utilisateurs "
            "WHERE nom_utilisateur = 'superadmin' COLLATE NOCASE"
        ).fetchone()

        if superadmin:
            superadmin_id = superadmin["id"]
            conn.execute(
                "UPDATE utilisateurs SET role = ?, actif = 1 "
                "WHERE id = ?",
                (config.ROLE_SUPERADMIN, superadmin_id))
        else:
            cursor = conn.execute(
                "INSERT INTO utilisateurs (nom_utilisateur, mot_de_passe, role, "
                "actif, date_creation) VALUES (?, ?, ?, 1, ?)",
                ("superadmin", hacher_mot_de_passe("admin123"),
                 config.ROLE_SUPERADMIN, maintenant()))
            superadmin_id = cursor.lastrowid

        conn.execute("UPDATE personnel SET utilisateur_id = NULL "
                     "WHERE utilisateur_id IS NOT NULL AND utilisateur_id != ?",
                     (superadmin_id,))
        conn.execute("DELETE FROM utilisateurs WHERE id != ?", (superadmin_id,))
