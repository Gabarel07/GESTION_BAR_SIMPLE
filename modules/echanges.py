"""Échanges de boissons : calcul de la différence de prix et mise à jour du stock."""
import config
from auth import Session, exiger
from database import clause_dates, connexion
from modules import boissons, stock
from utils import (ErreurMetier, lire_entier, maintenant, message_difference)


def calculer_difference(prix_rendue, prix_prise, quantite):
    """Différence à payer par le client (négative = à rembourser)."""
    return (prix_prise - prix_rendue) * quantite


def previsualiser(rendue_id, prise_id, quantite):
    """Calcule la différence pour affichage en temps réel (None si incomplet)."""
    try:
        quantite = lire_entier(quantite, "La quantité", minimum=1)
    except ErreurMetier:
        return None
    rendue, prise = boissons.obtenir(rendue_id), boissons.obtenir(prise_id)
    if not rendue or not prise:
        return None
    return calculer_difference(rendue["prix_vente"], prise["prix_vente"],
                               quantite)


def echanger(rendue_id, prise_id, quantite):
    """Enregistre un échange et met à jour les stocks.

    Retourne un dict avec la différence et le message à afficher.
    """
    exiger("echanges")
    quantite = lire_entier(quantite, "La quantité", minimum=1)
    if not rendue_id or not prise_id:
        raise ErreurMetier("Veuillez choisir la boisson rendue et la "
                           "boisson prise.")
    if rendue_id == prise_id:
        raise ErreurMetier("La boisson rendue et la boisson prise doivent "
                           "être différentes.")
    with connexion() as conn:
        # Boisson prise : toujours déduite du stock
        prise = stock.ajuster_quantite(conn, prise_id, -quantite)
        # Boisson rendue : déduite (cahier des charges) ou remise en stock
        delta = quantite if config.REMETTRE_BOISSON_RENDUE_EN_STOCK else -quantite
        rendue = stock.ajuster_quantite(conn, rendue_id, delta)
        difference = calculer_difference(rendue["prix_vente"],
                                         prise["prix_vente"], quantite)
        conn.execute(
            "INSERT INTO echanges (boisson_rendue_id, nom_rendue, "
            "boisson_prise_id, nom_prise, quantite, prix_rendue, prix_prise, "
            "difference, date_echange, utilisateur_id, operateur) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (rendue_id, rendue["nom"], prise_id, prise["nom"], quantite,
             rendue["prix_vente"], prise["prix_vente"], difference,
             maintenant(), Session.id(), Session.nom()))
        stock.enregistrer_mouvement(conn, rendue_id, rendue["nom"],
                                    stock.MVT_ECHANGE_RENDUE, quantite,
                                    f"Échange contre {prise['nom']}")
        stock.enregistrer_mouvement(conn, prise_id, prise["nom"],
                                    stock.MVT_ECHANGE_PRISE, quantite,
                                    f"Échange contre {rendue['nom']}")
    return {"difference": difference, "message": message_difference(difference)}


def lister_echanges(date_debut=None, date_fin=None, limite=500):
    """Historique des échanges sur une période."""
    exiger("echanges")
    filtre, params = clause_dates("date_echange", date_debut, date_fin)
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT * FROM echanges WHERE 1 = 1" + filtre +
            " ORDER BY date_echange DESC, id DESC LIMIT ?",
            params + [limite]).fetchall()
    return [dict(ligne) for ligne in lignes]
