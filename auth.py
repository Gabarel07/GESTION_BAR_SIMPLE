"""Authentification, session courante et contrôle des privilèges."""
import config
from database import connexion
from utils import ErreurMetier, verifier_mot_de_passe


class Session:
    """Utilisateur actuellement connecté (état partagé par toute l'application)."""
    utilisateur = None

    @classmethod
    def ouvrir(cls, utilisateur):
        cls.utilisateur = utilisateur

    @classmethod
    def fermer(cls):
        cls.utilisateur = None

    @classmethod
    def est_connecte(cls):
        return cls.utilisateur is not None

    @classmethod
    def id(cls):
        return cls.utilisateur["id"] if cls.utilisateur else None

    @classmethod
    def nom(cls):
        return cls.utilisateur["nom_utilisateur"] if cls.utilisateur else ""

    @classmethod
    def role(cls):
        return cls.utilisateur["role"] if cls.utilisateur else None


def role_a_droit(role, permission):
    """Indique si un rôle possède la permission demandée."""
    return permission in config.PERMISSIONS.get(role, set())


def a_droit(permission):
    """Indique si l'utilisateur connecté possède la permission."""
    return role_a_droit(Session.role(), permission)


def exiger(permission):
    """Lève une erreur si l'utilisateur connecté n'a pas la permission."""
    if not a_droit(permission):
        raise ErreurMetier("Action non autorisée pour votre rôle.")


def authentifier(nom_utilisateur, mot_de_passe):
    """Vérifie les identifiants et ouvre la session, sinon lève ErreurMetier."""
    nom_utilisateur = (nom_utilisateur or "").strip()
    if not nom_utilisateur or not mot_de_passe:
        raise ErreurMetier("Veuillez saisir votre nom d'utilisateur "
                           "et votre mot de passe.")
    with connexion() as conn:
        ligne = conn.execute(
            "SELECT * FROM utilisateurs WHERE nom_utilisateur = ?",
            (nom_utilisateur,)).fetchone()
    if ligne is None or not verifier_mot_de_passe(mot_de_passe,
                                                  ligne["mot_de_passe"]):
        raise ErreurMetier("Nom d'utilisateur ou mot de passe incorrect.")
    if not ligne["actif"]:
        raise ErreurMetier("Ce compte est désactivé. "
                           "Contactez un responsable.")
    utilisateur = dict(ligne)
    utilisateur.pop("mot_de_passe", None)
    Session.ouvrir(utilisateur)
