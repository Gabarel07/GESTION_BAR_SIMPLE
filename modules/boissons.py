"""Gestion des boissons : ajout, modification, suppression, consultation."""
import sqlite3

import config
from auth import exiger
from database import connexion
from modules import stock
from utils import (ErreurMetier, lire_decimal, lire_entier, texte_obligatoire)


def calculer_seuil(quantite_initiale, bouteilles_par_casier=1):
    """Seuil d'alerte = 50 % de la quantité initiale ; sans stock de départ,
    le seuil est d'un casier."""
    if quantite_initiale > 0:
        return quantite_initiale * config.COEFFICIENT_SEUIL
    return bouteilles_par_casier


def lister(recherche=""):
    """Liste des boissons (filtre facultatif sur le nom ou la catégorie)."""
    exiger("stock_voir")
    motif = f"%{(recherche or '').strip()}%"
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT * FROM boissons WHERE actif = 1 AND "
            "(nom LIKE ? OR categorie LIKE ?) "
            "ORDER BY nom", (motif, motif)).fetchall()
    return [dict(ligne) for ligne in lignes]


def obtenir(boisson_id):
    """Retourne une boisson (dict) ou None."""
    with connexion() as conn:
        ligne = conn.execute("SELECT * FROM boissons WHERE id = ?",
                             (boisson_id,)).fetchone()
    return dict(ligne) if ligne else None


def lister_categories():
    """Catégories par défaut + catégories déjà utilisées."""
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT DISTINCT categorie FROM boissons "
            "WHERE actif = 1 AND categorie IS NOT NULL AND categorie != ''").fetchall()
    categories = list(config.CATEGORIES_PAR_DEFAUT)
    for ligne in lignes:
        if ligne["categorie"] not in categories:
            categories.append(ligne["categorie"])
    return categories


def _prix_positif(valeur, nom_champ):
    prix = lire_decimal(valeur, nom_champ)
    if prix <= 0:
        raise ErreurMetier(f"{nom_champ} doit être supérieur à 0.")
    return prix


def calculer_achat(nb_casiers, bouteilles_par_casier, prix_casier,
                   prix_vente=None):
    """Calculs d'une boisson à partir de ce qui est acheté en casiers.

        prix d'achat unitaire = prix du casier / bouteilles par casier
        quantité initiale     = casiers x bouteilles par casier
        coût total d'achat    = casiers x prix du casier
        bénéfice par bouteille = prix de vente - prix d'achat unitaire
    """
    texte_nb = str(nb_casiers if nb_casiers is not None else "").strip()
    nb = lire_entier(texte_nb or "0", "Le nombre de casiers", minimum=0)
    par_casier = lire_entier(bouteilles_par_casier,
                             "Le nombre de bouteilles par casier", minimum=1)
    du_casier = _prix_positif(prix_casier, "Le prix d'achat du casier")
    unitaire = du_casier / par_casier
    quantite = nb * par_casier

    texte_vente = str(prix_vente if prix_vente is not None else "").strip()
    vente = _prix_positif(texte_vente, "Le prix de vente") if texte_vente else None
    benefice = None if vente is None else vente - unitaire
    return {
        "nb_casiers": nb,
        "bouteilles_par_casier": par_casier,
        "prix_casier": du_casier,
        "prix_achat_unitaire": unitaire,
        "quantite_initiale": quantite,
        "cout_total": nb * du_casier,
        "prix_vente": vente,
        "benefice_unitaire": benefice,
        "marge": None if vente is None else benefice / vente * 100,
        "seuil": calculer_seuil(quantite, par_casier),
    }


def _valider(nom, categorie, fournisseur, nb_casiers, bouteilles_par_casier,
             prix_casier, prix_vente):
    """Contrôle les saisies et calcule tout ce qui en découle."""
    c = calculer_achat(nb_casiers, bouteilles_par_casier, prix_casier,
                       prix_vente)
    if c["prix_vente"] is None:
        raise ErreurMetier("Le prix de vente est obligatoire.")
    if c["prix_vente"] <= c["prix_achat_unitaire"]:
        raise ErreurMetier(
            "Le prix de vente doit être supérieur au prix d'achat unitaire "
            f"({c['prix_achat_unitaire']:.2f}) pour réaliser un bénéfice.")
    c["nom"] = texte_obligatoire(nom, "Le nom de la boisson")
    c["categorie"] = (categorie or "").strip()
    c["fournisseur"] = (fournisseur or "").strip()
    return c


def ajouter(nom, categorie, fournisseur, nb_casiers, bouteilles_par_casier,
            prix_casier, prix_vente):
    """Ajoute une boisson ; le stock de départ = casiers x bouteilles par casier."""
    exiger("boissons")
    d = _valider(nom, categorie, fournisseur, nb_casiers,
                 bouteilles_par_casier, prix_casier, prix_vente)
    try:
        with connexion() as conn:
            curseur = conn.execute(
                "INSERT INTO boissons (nom, categorie, fournisseur, "
                "prix_achat, prix_achat_unitaire, prix_vente, "
                "quantite_initiale, quantite, seuil_alerte, nb_casiers, "
                "bouteilles_par_casier) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (d["nom"], d["categorie"], d["fournisseur"], d["prix_casier"],
                 d["prix_achat_unitaire"], d["prix_vente"],
                 d["quantite_initiale"], d["quantite_initiale"], d["seuil"],
                 d["nb_casiers"], d["bouteilles_par_casier"]))
            if d["quantite_initiale"] > 0:
                stock.enregistrer_mouvement(
                    conn, curseur.lastrowid, d["nom"], stock.MVT_INITIAL,
                    d["quantite_initiale"], "Stock initial")
            return curseur.lastrowid
    except sqlite3.IntegrityError:
        raise ErreurMetier(f"Une boisson nommée « {d['nom']} » existe "
                           "déjà.") from None


def modifier(boisson_id, nom, categorie, fournisseur, nb_casiers,
             bouteilles_par_casier, prix_casier, prix_vente):
    """Modifie une boisson. Le stock actuel n'est pas touché (sauf si la
    boisson n'a encore jamais été suivie) ; les prix ne changent que pour
    les journées à venir."""
    exiger("boissons")
    d = _valider(nom, categorie, fournisseur, nb_casiers,
                 bouteilles_par_casier, prix_casier, prix_vente)
    try:
        with connexion() as conn:
            conn.execute(
                "UPDATE boissons SET nom = ?, categorie = ?, fournisseur = ?, "
                "prix_achat = ?, prix_achat_unitaire = ?, prix_vente = ?, "
                "quantite_initiale = ?, seuil_alerte = ?, nb_casiers = ?, "
                "bouteilles_par_casier = ? WHERE id = ?",
                (d["nom"], d["categorie"], d["fournisseur"], d["prix_casier"],
                 d["prix_achat_unitaire"], d["prix_vente"],
                 d["quantite_initiale"], d["seuil"], d["nb_casiers"],
                 d["bouteilles_par_casier"], boisson_id))
            # Boisson jamais suivie : le stock actuel suit la quantité initiale
            if not conn.execute("SELECT 1 FROM suivis_journaliers "
                                "WHERE boisson_id = ?", (boisson_id,)).fetchone():
                conn.execute("UPDATE boissons SET quantite = ? WHERE id = ?",
                             (d["quantite_initiale"], boisson_id))
    except sqlite3.IntegrityError:
        raise ErreurMetier(f"Une boisson nommée « {d['nom']} » existe "
                           "déjà.") from None


def supprimer(boisson_id):
    """Archive une boisson : elle disparaît des listes, mais tout son
    historique (ventes, bénéfices) est conservé et reste dans les rapports."""
    exiger("boissons")
    with connexion() as conn:
        conn.execute(
            "UPDATE boissons SET actif = 0, "
            "nom = nom || ' [archivée #' || id || ']' WHERE id = ?",
            (boisson_id,))
