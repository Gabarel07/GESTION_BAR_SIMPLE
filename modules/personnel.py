"""Gestion du personnel : embauche, modification, désactivation, suppression.

Règles de droits :
- le superadmin gère tous les employés ;
- un manager ne gère que les caissiers et serveurs (il ne peut ni créer,
  ni modifier, ni désactiver, ni réintégrer, ni supprimer un manager) ;
- personne ne peut se désactiver ou se supprimer soi-même.
"""
import config
from auth import Session, exiger
from database import connexion
from modules import utilisateurs
from utils import (ErreurMetier, aujourd_hui, date_fr_vers_iso, lire_decimal,
                   texte_obligatoire)


# --------------------------------------------------------------------------
# Outils internes
# --------------------------------------------------------------------------
def roles_assignables():
    """Rôles que l'utilisateur connecté peut attribuer à un employé."""
    if Session.role() == config.ROLE_SUPERADMIN:
        return config.ROLES_PERSONNEL
    return (config.ROLE_CAISSIER, config.ROLE_SERVEUR)


def peut_gerer(role_cible):
    """Indique si l'utilisateur connecté peut gérer un employé de ce rôle."""
    return (role_cible != config.ROLE_MANAGER
            or Session.role() == config.ROLE_SUPERADMIN)


def _verifier_droit(role_cible, action):
    """Lève une erreur si l'action sur ce rôle n'est pas permise."""
    if not peut_gerer(role_cible):
        raise ErreurMetier(f"Seul le superadmin peut {action} un manager.")


def _charger(conn, personnel_id):
    """Charge une fiche employé ou lève une erreur."""
    ligne = conn.execute("SELECT * FROM personnel WHERE id = ?",
                         (personnel_id,)).fetchone()
    if ligne is None:
        raise ErreurMetier("Cet employé n'existe plus.")
    return ligne


def _valider(donnees):
    """Contrôle et convertit les saisies d'une fiche employé."""
    role = donnees.get("role")
    if role not in config.ROLES_PERSONNEL:
        raise ErreurMetier("Veuillez choisir un rôle valide.")
    salaire = (donnees.get("salaire") or "").strip()
    return {
        "nom": texte_obligatoire(donnees.get("nom"), "Le nom"),
        "prenom": texte_obligatoire(donnees.get("prenom"), "Le prénom"),
        "telephone": (donnees.get("telephone") or "").strip(),
        "adresse": (donnees.get("adresse") or "").strip(),
        "role": role,
        "date_embauche": date_fr_vers_iso(donnees.get("date_embauche"),
                                          "La date d'embauche",
                                          obligatoire=True),
        "salaire": lire_decimal(salaire, "Le salaire") if salaire else None,
        "photo": (donnees.get("photo") or "").strip(),
    }


def _verifier_motif(motif):
    """Vérifie que le motif de fin fait partie de la liste autorisée."""
    if motif not in config.MOTIFS_FIN:
        raise ErreurMetier("Veuillez choisir un motif : "
                           + ", ".join(config.MOTIFS_FIN) + ".")
    return motif


def _verifier_pas_soi_meme(conn, fiche, action):
    """Empêche un utilisateur d'agir sur sa propre fiche."""
    if fiche["utilisateur_id"] and fiche["utilisateur_id"] == Session.id():
        raise ErreurMetier(f"Vous ne pouvez pas {action} votre propre fiche.")


# --------------------------------------------------------------------------
# Consultation
# --------------------------------------------------------------------------
def lister(recherche="", role="", statut=""):
    """Liste des employés avec recherche, filtre de rôle et de statut.

    Sans filtre de statut, les fiches « supprime » sont masquées.
    """
    exiger("personnel")
    sql = ("SELECT p.*, u.nom_utilisateur AS compte FROM personnel p "
           "LEFT JOIN utilisateurs u ON u.id = p.utilisateur_id WHERE 1 = 1")
    params = []
    recherche = (recherche or "").strip()
    if recherche:
        sql += (" AND (p.nom LIKE ? OR p.prenom LIKE ? OR p.telephone LIKE ?)")
        params += [f"%{recherche}%"] * 3
    if role:
        sql += " AND p.role = ?"
        params.append(role)
    if statut:
        sql += " AND p.statut = ?"
        params.append(statut)
    else:
        sql += " AND p.statut != ?"
        params.append(config.STATUT_SUPPRIME)
    sql += " ORDER BY p.nom, p.prenom"
    with connexion() as conn:
        return [dict(ligne) for ligne in conn.execute(sql, params).fetchall()]


def obtenir(personnel_id):
    """Retourne la fiche d'un employé (dict) avec son identifiant de connexion."""
    exiger("personnel")
    with connexion() as conn:
        ligne = conn.execute(
            "SELECT p.*, u.nom_utilisateur AS compte FROM personnel p "
            "LEFT JOIN utilisateurs u ON u.id = p.utilisateur_id "
            "WHERE p.id = ?", (personnel_id,)).fetchone()
    return dict(ligne) if ligne else None


# --------------------------------------------------------------------------
# Ajout et modification
# --------------------------------------------------------------------------
def ajouter(donnees, creer_compte=False, nom_utilisateur="", mot_de_passe=""):
    """Enregistre un employé ; crée en option son compte de connexion lié."""
    exiger("personnel")
    d = _valider(donnees)
    _verifier_droit(d["role"], "ajouter")
    with connexion() as conn:
        utilisateur_id = None
        if creer_compte:
            utilisateur_id = utilisateurs.creer_compte(
                conn, nom_utilisateur, mot_de_passe, d["role"])
        curseur = conn.execute(
            "INSERT INTO personnel (nom, prenom, telephone, adresse, role, "
            "date_embauche, salaire, statut, utilisateur_id, photo) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (d["nom"], d["prenom"], d["telephone"], d["adresse"], d["role"],
             d["date_embauche"], d["salaire"], config.STATUT_ACTIF,
             utilisateur_id, d["photo"]))
        return curseur.lastrowid


def modifier(personnel_id, donnees, creer_compte=False, nom_utilisateur="",
             mot_de_passe=""):
    """Modifie une fiche ; peut créer un compte si l'employé n'en a pas."""
    exiger("personnel")
    d = _valider(donnees)
    with connexion() as conn:
        fiche = _charger(conn, personnel_id)
        if fiche["statut"] == config.STATUT_SUPPRIME:
            raise ErreurMetier("Cette fiche a été supprimée.")
        _verifier_droit(fiche["role"], "modifier")
        _verifier_droit(d["role"], "modifier")
        utilisateur_id = fiche["utilisateur_id"]
        if creer_compte and not utilisateur_id:
            utilisateur_id = utilisateurs.creer_compte(
                conn, nom_utilisateur, mot_de_passe, d["role"])
            if fiche["statut"] == config.STATUT_INACTIF:
                conn.execute("UPDATE utilisateurs SET actif = 0 WHERE id = ?",
                             (utilisateur_id,))
        elif utilisateur_id and d["role"] != fiche["role"]:
            # Le rôle du compte suit celui de l'employé
            conn.execute("UPDATE utilisateurs SET role = ? WHERE id = ?",
                         (d["role"], utilisateur_id))
        conn.execute(
            "UPDATE personnel SET nom = ?, prenom = ?, telephone = ?, "
            "adresse = ?, role = ?, date_embauche = ?, salaire = ?, "
            "photo = ?, utilisateur_id = ? WHERE id = ?",
            (d["nom"], d["prenom"], d["telephone"], d["adresse"], d["role"],
             d["date_embauche"], d["salaire"], d["photo"], utilisateur_id,
             personnel_id))


# --------------------------------------------------------------------------
# Désactivation, réintégration, suppression
# --------------------------------------------------------------------------
def desactiver(personnel_id, motif, date_fin=""):
    """Désactive un employé : plus de connexion possible, historique conservé."""
    exiger("personnel")
    motif = _verifier_motif(motif)
    date_fin = (date_fr_vers_iso(date_fin, "La date de fin")
                or aujourd_hui())
    with connexion() as conn:
        fiche = _charger(conn, personnel_id)
        if fiche["statut"] != config.STATUT_ACTIF:
            raise ErreurMetier("Seul un employé actif peut être désactivé.")
        _verifier_droit(fiche["role"], "désactiver")
        _verifier_pas_soi_meme(conn, fiche, "désactiver")
        conn.execute(
            "UPDATE personnel SET statut = ?, date_fin = ?, motif_fin = ? "
            "WHERE id = ?",
            (config.STATUT_INACTIF, date_fin, motif, personnel_id))
        if fiche["utilisateur_id"]:
            conn.execute("UPDATE utilisateurs SET actif = 0 WHERE id = ?",
                         (fiche["utilisateur_id"],))


def reintegrer(personnel_id):
    """Réactive un employé désactivé (et son compte de connexion)."""
    exiger("personnel")
    with connexion() as conn:
        fiche = _charger(conn, personnel_id)
        if fiche["statut"] != config.STATUT_INACTIF:
            raise ErreurMetier("Seul un employé inactif peut être réintégré.")
        _verifier_droit(fiche["role"], "réintégrer")
        conn.execute(
            "UPDATE personnel SET statut = ?, date_fin = NULL, "
            "motif_fin = NULL WHERE id = ?",
            (config.STATUT_ACTIF, personnel_id))
        if fiche["utilisateur_id"]:
            conn.execute("UPDATE utilisateurs SET actif = 1 WHERE id = ?",
                         (fiche["utilisateur_id"],))


def supprimer(personnel_id, motif, date_fin=""):
    """Supprime définitivement un employé.

    Les données personnelles sont effacées, le compte de connexion est
    supprimé et l'historique (ventes, échanges, mouvements) est conservé
    mais anonymisé. Seule une fiche anonyme « supprime » reste en base
    avec la date et le motif de fin.
    """
    exiger("personnel")
    motif = _verifier_motif(motif)
    date_fin = (date_fr_vers_iso(date_fin, "La date de fin")
                or aujourd_hui())
    with connexion() as conn:
        fiche = _charger(conn, personnel_id)
        if fiche["statut"] == config.STATUT_SUPPRIME:
            raise ErreurMetier("Cet employé est déjà supprimé.")
        # Un manager ne supprime ni un manager ni un superadmin ;
        # seul le superadmin peut supprimer un manager.
        _verifier_droit(fiche["role"], "supprimer")
        _verifier_pas_soi_meme(conn, fiche, "supprimer")
        uid = fiche["utilisateur_id"]
        if uid:
            for table in ("ventes", "echanges", "mouvements"):
                conn.execute(
                    f"UPDATE {table} SET operateur = 'Employé supprimé', "
                    "utilisateur_id = NULL WHERE utilisateur_id = ?", (uid,))
            conn.execute("DELETE FROM utilisateurs WHERE id = ?", (uid,))
        conn.execute(
            "UPDATE personnel SET statut = ?, nom = ?, prenom = '', "
            "telephone = NULL, adresse = NULL, salaire = NULL, photo = NULL, "
            "utilisateur_id = NULL, date_fin = ?, motif_fin = ? WHERE id = ?",
            (config.STATUT_SUPPRIME, f"Employé supprimé n°{personnel_id}",
             date_fin, motif, personnel_id))
