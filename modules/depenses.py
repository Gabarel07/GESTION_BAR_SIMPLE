"""Gestion des dépenses quotidiennes du lounge bar."""
from auth import Session, exiger
from database import clause_dates, connexion
from utils import ErreurMetier, lire_decimal, maintenant, texte_obligatoire


def ajouter(libelle, categorie, montant, date_depense=None, note=""):
    """Enregistre une dépense."""
    exiger("depenses")
    libelle = texte_obligatoire(libelle, "Le libellé")
    montant = lire_decimal(montant, "Le montant", minimum=0.01)
    date_depense = date_depense or maintenant()
    with connexion() as conn:
        curseur = conn.execute(
            "INSERT INTO depenses (libelle, categorie, montant, date_depense, "
            "note, utilisateur_id, operateur) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (libelle, (categorie or "").strip(), montant, date_depense,
             (note or "").strip(), Session.id(), Session.nom()))
        return curseur.lastrowid


def lister(date_debut=None, date_fin=None, limite=500):
    """Liste les dépenses, filtrables par période."""
    exiger("depenses")
    filtre, params = clause_dates("date_depense", date_debut, date_fin)
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT * FROM depenses WHERE 1 = 1" + filtre +
            " ORDER BY date_depense DESC, id DESC LIMIT ?",
            params + [limite]).fetchall()
    return [dict(ligne) for ligne in lignes]


def total(date_debut=None, date_fin=None):
    """Retourne le total des dépenses sur une période."""
    exiger("depenses")
    filtre, params = clause_dates("date_depense", date_debut, date_fin)
    with connexion() as conn:
        ligne = conn.execute(
            "SELECT COALESCE(SUM(montant), 0) AS total FROM depenses "
            "WHERE 1 = 1" + filtre, params).fetchone()
    return float(ligne["total"])


def supprimer(depense_id):
    """Supprime une dépense."""
    exiger("depenses")
    if depense_id is None:
        raise ErreurMetier("Sélectionnez une dépense à supprimer.")
    with connexion() as conn:
        conn.execute("DELETE FROM depenses WHERE id = ?", (depense_id,))
