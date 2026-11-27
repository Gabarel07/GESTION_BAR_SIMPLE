"""Gestion des comptes utilisateurs (connexion) — réservé au superadmin."""
import re
import sqlite3
import unicodedata

import config
from auth import Session, exiger
from database import connexion
from utils import (ErreurMetier, hacher_mot_de_passe, maintenant,
                   texte_obligatoire, valider_mot_de_passe)


def generer_nom_utilisateur(prenom, nom):
    """Propose un identifiant libre de la forme « prenom.nom » (sans accents)."""
    def simplifier(texte):
        texte = unicodedata.normalize("NFD", texte or "")
        texte = "".join(c for c in texte if not unicodedata.combining(c))
        return re.sub(r"[^a-z0-9]", "", texte.lower())

    base = ".".join(p for p in (simplifier(prenom), simplifier(nom)) if p)
    base = base or "employe"
    with connexion() as conn:
        candidat, numero = base, 1
        while conn.execute("SELECT 1 FROM utilisateurs WHERE nom_utilisateur = ?",
                           (candidat,)).fetchone():
            numero += 1
            candidat = f"{base}{numero}"
    return candidat


def creer_compte(conn, nom_utilisateur, mot_de_passe, role):
    """Crée un compte dans la transaction en cours (sans contrôle de droit :
    l'appelant doit l'avoir fait). Retourne l'id du compte."""
    nom_utilisateur = texte_obligatoire(nom_utilisateur, "Le nom d'utilisateur")
    if role not in config.ROLES_UTILISATEUR:
        raise ErreurMetier("Rôle invalide.")
    valider_mot_de_passe(mot_de_passe)
    try:
        curseur = conn.execute(
            "INSERT INTO utilisateurs (nom_utilisateur, mot_de_passe, role, "
            "actif, date_creation) VALUES (?, ?, ?, 1, ?)",
            (nom_utilisateur, hacher_mot_de_passe(mot_de_passe), role,
             maintenant()))
    except sqlite3.IntegrityError:
        raise ErreurMetier(f"Le nom d'utilisateur « {nom_utilisateur} » est "
                           "déjà pris.") from None
    return curseur.lastrowid


def lister():
    """Liste des comptes (sans les mots de passe)."""
    exiger("utilisateurs")
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT id, nom_utilisateur, role, actif, date_creation "
            "FROM utilisateurs ORDER BY nom_utilisateur").fetchall()
    return [dict(ligne) for ligne in lignes]


def ajouter(nom_utilisateur, mot_de_passe, role):
    """Ajoute un compte de connexion."""
    exiger("utilisateurs")
    with connexion() as conn:
        return creer_compte(conn, nom_utilisateur, mot_de_passe, role)


def _superadmins_actifs(conn, sauf_id=None):
    """Nombre de superadmins actifs (en excluant éventuellement un compte)."""
    sql = ("SELECT COUNT(*) FROM utilisateurs WHERE role = ? AND actif = 1")
    params = [config.ROLE_SUPERADMIN]
    if sauf_id is not None:
        sql += " AND id != ?"
        params.append(sauf_id)
    return conn.execute(sql, params).fetchone()[0]


def basculer_actif(utilisateur_id):
    """Active ou désactive un compte. Retourne le nouvel état (True = actif)."""
    exiger("utilisateurs")
    with connexion() as conn:
        compte = conn.execute("SELECT * FROM utilisateurs WHERE id = ?",
                              (utilisateur_id,)).fetchone()
        if compte is None:
            raise ErreurMetier("Ce compte n'existe plus.")
        if compte["actif"]:
            if compte["id"] == Session.id():
                raise ErreurMetier("Vous ne pouvez pas désactiver votre "
                                   "propre compte.")
            if (compte["role"] == config.ROLE_SUPERADMIN
                    and _superadmins_actifs(conn, compte["id"]) == 0):
                raise ErreurMetier("Impossible de désactiver le dernier "
                                   "superadmin actif.")
        nouvel_etat = 0 if compte["actif"] else 1
        conn.execute("UPDATE utilisateurs SET actif = ? WHERE id = ?",
                     (nouvel_etat, utilisateur_id))
    return bool(nouvel_etat)


def changer_mot_de_passe(utilisateur_id, mot_de_passe):
    """Définit un nouveau mot de passe pour un compte."""
    exiger("utilisateurs")
    valider_mot_de_passe(mot_de_passe)
    with connexion() as conn:
        conn.execute("UPDATE utilisateurs SET mot_de_passe = ? WHERE id = ?",
                     (hacher_mot_de_passe(mot_de_passe), utilisateur_id))


def supprimer(utilisateur_id):
    """Supprime un compte (jamais le sien, ni le dernier superadmin)."""
    exiger("utilisateurs")
    with connexion() as conn:
        compte = conn.execute("SELECT * FROM utilisateurs WHERE id = ?",
                              (utilisateur_id,)).fetchone()
        if compte is None:
            raise ErreurMetier("Ce compte n'existe plus.")
        if compte["id"] == Session.id():
            raise ErreurMetier("Vous ne pouvez pas supprimer votre propre "
                               "compte.")
        if (compte["role"] == config.ROLE_SUPERADMIN
                and _superadmins_actifs(conn, compte["id"]) == 0):
            raise ErreurMetier("Impossible de supprimer le dernier "
                               "superadmin.")
        # L'éventuelle fiche employé liée n'a plus de compte de connexion
        conn.execute("UPDATE personnel SET utilisateur_id = NULL "
                     "WHERE utilisateur_id = ?", (utilisateur_id,))
        conn.execute("DELETE FROM utilisateurs WHERE id = ?", (utilisateur_id,))
