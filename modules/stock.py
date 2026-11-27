"""Gestion du stock : état, entrées, sorties et historique des mouvements."""
import config
from auth import Session, exiger
from database import clause_dates, connexion
from utils import (ErreurMetier, lire_entier, maintenant)

# Types de mouvements enregistrés dans l'historique
MVT_INITIAL = "stock initial"
MVT_ENTREE = "entrée"
MVT_SORTIE = "sortie"
MVT_VENTE = "vente"
MVT_ECHANGE_RENDUE = "échange (rendue)"
MVT_ECHANGE_PRISE = "échange (prise)"


def etat_stock(quantite, seuil):
    """Retourne le libellé d'état : ALERTE si la quantité atteint le seuil."""
    return config.ETAT_ALERTE if quantite <= seuil else config.ETAT_OK


def lister_stock():
    """Liste des boissons avec leur état (OK / ALERTE)."""
    exiger("stock_voir")
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT id, nom, categorie, quantite, seuil_alerte "
            "FROM boissons WHERE actif = 1 ORDER BY nom").fetchall()
    resultat = []
    for ligne in lignes:
        donnees = dict(ligne)
        donnees["etat"] = etat_stock(ligne["quantite"], ligne["seuil_alerte"])
        donnees["en_alerte"] = donnees["etat"] == config.ETAT_ALERTE
        resultat.append(donnees)
    return resultat


def boissons_en_alerte():
    """Liste des boissons dont le stock est sous (ou égal à) leur seuil."""
    exiger("stock_voir")
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT id, nom, categorie, quantite, seuil_alerte FROM boissons "
            "WHERE actif = 1 AND quantite <= seuil_alerte ORDER BY nom").fetchall()
    return [dict(ligne) for ligne in lignes]


def enregistrer_mouvement(conn, boisson_id, boisson_nom, type_mouvement,
                          quantite, motif=""):
    """Ajoute une ligne à l'historique (dans la transaction en cours)."""
    conn.execute(
        "INSERT INTO mouvements (boisson_id, boisson_nom, type, quantite, "
        "motif, date_mouvement, utilisateur_id, operateur) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (boisson_id, boisson_nom, type_mouvement, quantite, motif,
         maintenant(), Session.id(), Session.nom()))


def ajuster_quantite(conn, boisson_id, delta):
    """Modifie la quantité d'une boisson ; refuse un stock négatif.

    Retourne la ligne de la boisson (avant modification).
    """
    boisson = conn.execute("SELECT * FROM boissons WHERE id = ?",
                           (boisson_id,)).fetchone()
    if boisson is None:
        raise ErreurMetier("Cette boisson n'existe plus.")
    nouvelle = boisson["quantite"] + delta
    if nouvelle < 0:
        raise ErreurMetier(
            f"Stock insuffisant pour « {boisson['nom']} » : "
            f"{boisson['quantite']} disponible(s).")
    conn.execute("UPDATE boissons SET quantite = ? WHERE id = ?",
                 (nouvelle, boisson_id))
    return boisson


def entree_stock(boisson_id, quantite, motif=""):
    """Entrée de stock (achat / réapprovisionnement)."""
    exiger("stock_modifier")
    quantite = lire_entier(quantite, "La quantité", minimum=1)
    with connexion() as conn:
        boisson = ajuster_quantite(conn, boisson_id, quantite)
        enregistrer_mouvement(conn, boisson_id, boisson["nom"], MVT_ENTREE,
                              quantite, (motif or "Réapprovisionnement").strip())


def sortie_stock(boisson_id, quantite, motif=""):
    """Sortie de stock (casse, perte, consommation interne…)."""
    exiger("stock_modifier")
    quantite = lire_entier(quantite, "La quantité", minimum=1)
    with connexion() as conn:
        boisson = ajuster_quantite(conn, boisson_id, -quantite)
        enregistrer_mouvement(conn, boisson_id, boisson["nom"], MVT_SORTIE,
                              quantite, (motif or "Sortie de stock").strip())


def historique(boisson_id=None, date_debut=None, date_fin=None, limite=500):
    """Historique des mouvements, filtrable par boisson et par période."""
    exiger("stock_voir")
    sql = "SELECT * FROM mouvements WHERE 1 = 1"
    params = []
    if boisson_id:
        sql += " AND boisson_id = ?"
        params.append(boisson_id)
    filtre, valeurs = clause_dates("date_mouvement", date_debut, date_fin)
    sql += filtre + " ORDER BY date_mouvement DESC, id DESC LIMIT ?"
    params += valeurs + [limite]
    with connexion() as conn:
        return [dict(ligne) for ligne in conn.execute(sql, params).fetchall()]
