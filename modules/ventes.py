"""Ventes : enregistrement avec contrôle et déduction automatique du stock."""
from auth import Session, exiger
from database import clause_dates, connexion
from modules import stock
from utils import ErreurMetier, aujourd_hui, lire_entier, maintenant


def vendre(boisson_id, quantite):
    """Enregistre une vente et déduit le stock. Retourne le résumé de la vente."""
    exiger("ventes")
    quantite = lire_entier(quantite, "La quantité", minimum=1)
    if not boisson_id:
        raise ErreurMetier("Veuillez sélectionner une boisson.")
    with connexion() as conn:
        # Vérifie le stock puis le déduit (erreur si insuffisant)
        boisson = stock.ajuster_quantite(conn, boisson_id, -quantite)
        total = boisson["prix_vente"] * quantite
        conn.execute(
            "INSERT INTO ventes (boisson_id, boisson_nom, quantite, "
            "prix_unitaire, prix_achat_unitaire, total, date_vente, "
            "utilisateur_id, operateur) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (boisson_id, boisson["nom"], quantite, boisson["prix_vente"],
             boisson["prix_achat_unitaire"], total, maintenant(),
             Session.id(), Session.nom()))
        stock.enregistrer_mouvement(conn, boisson_id, boisson["nom"],
                                    stock.MVT_VENTE, quantite, "Vente")
    return {"boisson": boisson["nom"], "quantite": quantite, "total": total}


def lister_ventes(date_debut=None, date_fin=None, limite=500):
    """Ventes sur une période (toutes si aucune date)."""
    exiger("ventes")
    filtre, params = clause_dates("date_vente", date_debut, date_fin)
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT * FROM ventes WHERE 1 = 1" + filtre +
            " ORDER BY date_vente DESC, id DESC LIMIT ?",
            params + [limite]).fetchall()
    return [dict(ligne) for ligne in lignes]


def ventes_du_jour():
    """Ventes enregistrées aujourd'hui."""
    jour = aujourd_hui()
    return lister_ventes(jour, jour)
