"""Rapports : recettes, historiques, top ventes et alertes."""
from auth import exiger
from database import connexion
from modules import stock
from modules import ventes as modules_ventes
from modules import depenses
from utils import aujourd_hui


def recettes_du_jour(jour=None):
    """Résumé journalier détaillé : ventes et reste actuel par boisson."""
    exiger("rapports")
    jour = jour or aujourd_hui()
    filtre_ventes = (jour + " 00:00:00", jour + " 23:59:59")

    with connexion() as conn:
        boissons = conn.execute(
            "SELECT id, nom, prix_vente, quantite FROM boissons ORDER BY nom"
        ).fetchall()
        ventes = conn.execute(
            "SELECT boisson_nom, SUM(quantite) AS quantite, "
            "SUM(total) AS montant FROM ventes "
            "WHERE date_vente >= ? AND date_vente <= ? "
            "GROUP BY boisson_nom", filtre_ventes).fetchall()
        entrees = conn.execute(
            "SELECT boisson_id, SUM(quantite) AS quantite FROM mouvements "
            "WHERE date_mouvement >= ? AND date_mouvement <= ? "
            "AND type IN ('entrée', 'stock initial') GROUP BY boisson_id",
            filtre_ventes).fetchall()

    ventes_par_nom = {ligne["boisson_nom"]: dict(ligne) for ligne in ventes}
    entrees_par_id = {ligne["boisson_id"]: ligne["quantite"] for ligne in entrees}
    lignes = []
    total_ventes = 0
    for boisson in boissons:
        vente = ventes_par_nom.get(boisson["nom"])
        quantite_vendue = vente["quantite"] if vente else 0
        montant = vente["montant"] if vente else 0
        total_ventes += montant
        lignes.append({
            "nom": boisson["nom"],
            "prix_vente": boisson["prix_vente"],
            "entrees": entrees_par_id.get(boisson["id"], 0),
            "quantite_vendue": quantite_vendue,
            "montant": montant,
            "reste": boisson["quantite"],
        })

    total_depenses = depenses.total(jour, jour)
    return {
        "lignes": lignes,
        "nb_ventes": sum(ligne["quantite_vendue"] for ligne in lignes),
        "total_ventes": total_ventes,
        "total_depenses": total_depenses,
        "recettes_nettes": total_ventes - total_depenses,
    }


def historique_mouvements(boisson_id=None, date_debut=None, date_fin=None):
    """Historique des mouvements de stock (filtres boisson + période)."""
    exiger("rapports")
    return stock.historique(boisson_id, date_debut, date_fin, limite=1000)


def top_boissons(nombre=5):
    """Les boissons les plus vendues (en quantité)."""
    exiger("rapports")
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT boisson_nom, SUM(quantite_vendue) AS quantite, "
            "SUM(recette) AS total FROM suivis_journaliers "
            "WHERE reste_enregistre = 1 GROUP BY boisson_id "
            "HAVING SUM(quantite_vendue) > 0 "
            "ORDER BY quantite DESC, total DESC LIMIT ?", (nombre,)).fetchall()
    return [dict(ligne) for ligne in lignes]


def boissons_en_alerte():
    """Boissons dont le stock est sous le seuil."""
    exiger("rapports")
    return stock.boissons_en_alerte()


def reste_par_boisson(date_fin=None):
    """Retourne les mouvements et le reste estimé de chaque boisson."""
    exiger("rapports")
    with connexion() as conn:
        boissons = conn.execute(
            "SELECT id, nom, quantite, quantite_initiale, prix_vente FROM boissons ORDER BY nom"
        ).fetchall()

        params = ()
        filtre = ""
        if date_fin:
            filtre = " AND date_mouvement <= ?"
            params = (date_fin + " 23:59:59",)

        entrees = conn.execute(
            "SELECT boisson_id, SUM(quantite) AS quantite FROM mouvements "
            "WHERE type IN ('stock initial', 'entrée')" + filtre +
            " GROUP BY boisson_id", params).fetchall()

        sorties = conn.execute(
            "SELECT boisson_id, SUM(quantite) AS quantite FROM mouvements "
            "WHERE type = 'sortie'" + filtre +
            " GROUP BY boisson_id", params).fetchall()

        vente_filtre = ""
        vente_params = ()
        if date_fin:
            vente_filtre = " WHERE date_vente <= ?"
            vente_params = (date_fin + " 23:59:59",)
        ventes = conn.execute(
            "SELECT boisson_id, SUM(quantite) AS quantite, SUM(total) AS montant "
            "FROM ventes" + vente_filtre + " GROUP BY boisson_id",
            vente_params).fetchall()

    entrees_par_id = {ligne["boisson_id"]: ligne["quantite"] for ligne in entrees}
    sorties_par_id = {ligne["boisson_id"]: ligne["quantite"] for ligne in sorties}
    ventes_par_id = {ligne["boisson_id"]: dict(ligne) for ligne in ventes}

    lignes = []
    for boisson in boissons:
        vente = ventes_par_id.get(boisson["id"])
        quantite_vendue = vente["quantite"] if vente else 0
        montant = vente["montant"] if vente else 0
        reste = (boisson["quantite"] if not date_fin else
                 boisson["quantite_initiale"]
                 + entrees_par_id.get(boisson["id"], 0)
                 - quantite_vendue
                 - sorties_par_id.get(boisson["id"], 0))
        lignes.append({
            "nom": boisson["nom"],
            "initial": boisson["quantite_initiale"],
            "entrees": entrees_par_id.get(boisson["id"], 0),
            "vendue": quantite_vendue,
            "sorties": sorties_par_id.get(boisson["id"], 0),
            "reste": reste,
            "montant": montant,
            "prix_vente": boisson["prix_vente"],
        })
    return lignes
