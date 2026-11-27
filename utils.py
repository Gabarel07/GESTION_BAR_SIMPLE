"""Fonctions utilitaires partagées (hachage, formats, validations)."""
import hashlib
import hmac
import secrets
from datetime import datetime

import config


class ErreurMetier(Exception):
    """Erreur prévue (saisie invalide, droit refusé…) à afficher à l'utilisateur."""


# --------------------------------------------------------------------------
# Mots de passe
# --------------------------------------------------------------------------
def hacher_mot_de_passe(mot_de_passe, sel=None):
    """Retourne « sel$sha256 » : SHA-256 d'un sel aléatoire + du mot de passe."""
    sel = sel or secrets.token_hex(8)
    empreinte = hashlib.sha256((sel + mot_de_passe).encode("utf-8")).hexdigest()
    return f"{sel}${empreinte}"


def verifier_mot_de_passe(mot_de_passe, stocke):
    """Compare un mot de passe saisi avec l'empreinte enregistrée."""
    if not stocke or "$" not in stocke:
        return False
    sel = stocke.split("$", 1)[0]
    return hmac.compare_digest(hacher_mot_de_passe(mot_de_passe, sel), stocke)


def valider_mot_de_passe(mot_de_passe):
    """Vérifie la longueur minimale du mot de passe."""
    if len(mot_de_passe or "") < config.LONGUEUR_MIN_MOT_DE_PASSE:
        raise ErreurMetier("Le mot de passe doit contenir au moins "
                           f"{config.LONGUEUR_MIN_MOT_DE_PASSE} caractères.")


# --------------------------------------------------------------------------
# Dates
# --------------------------------------------------------------------------
def maintenant():
    """Date et heure courantes au format ISO (AAAA-MM-JJ HH:MM:SS)."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def aujourd_hui():
    """Date du jour au format ISO (AAAA-MM-JJ)."""
    return datetime.now().strftime("%Y-%m-%d")


def aujourd_hui_fr():
    """Date du jour au format JJ/MM/AAAA."""
    return datetime.now().strftime("%d/%m/%Y")


def formater_date(valeur):
    """Convertit une date ISO en JJ/MM/AAAA (avec l'heure si présente)."""
    if not valeur:
        return ""
    for fmt_in, fmt_out in (("%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M"),
                            ("%Y-%m-%d", "%d/%m/%Y")):
        try:
            return datetime.strptime(valeur, fmt_in).strftime(fmt_out)
        except ValueError:
            continue
    return str(valeur)


def date_fr_vers_iso(texte, nom_champ="La date", obligatoire=False):
    """Convertit « JJ/MM/AAAA » en « AAAA-MM-JJ ». Vide => None."""
    texte = (texte or "").strip()
    if not texte:
        if obligatoire:
            raise ErreurMetier(f"{nom_champ} est obligatoire.")
        return None
    try:
        return datetime.strptime(texte, "%d/%m/%Y").strftime("%Y-%m-%d")
    except ValueError:
        raise ErreurMetier(f"{nom_champ} est invalide : utilisez le format "
                           "JJ/MM/AAAA (exemple : 25/12/2025).") from None


# --------------------------------------------------------------------------
# Nombres et textes
# --------------------------------------------------------------------------
def formater_montant(montant):
    """Formate un montant : « 12 500 FC »."""
    montant = float(montant or 0)
    if abs(montant - round(montant)) < 0.005:
        texte = f"{montant:,.0f}"
    else:
        texte = f"{montant:,.2f}"
    texte = texte.replace(",", " ").replace(".", ",")
    return f"{texte} {config.DEVISE}"


def lire_entier(valeur, nom_champ, minimum=None):
    """Convertit une saisie en entier, avec message clair en cas d'erreur."""
    try:
        nombre = int(str(valeur).strip().replace(" ", ""))
    except ValueError:
        raise ErreurMetier(f"{nom_champ} doit être un nombre entier.") from None
    if minimum is not None and nombre < minimum:
        raise ErreurMetier(f"{nom_champ} doit être au moins égal à {minimum}.")
    return nombre


def lire_decimal(valeur, nom_champ, minimum=0.0):
    """Convertit une saisie en nombre décimal (virgule ou point acceptés)."""
    try:
        nombre = float(str(valeur).strip().replace(" ", "").replace(",", "."))
    except ValueError:
        raise ErreurMetier(f"{nom_champ} doit être un nombre.") from None
    if minimum is not None and nombre < minimum:
        raise ErreurMetier(f"{nom_champ} ne peut pas être inférieur à {minimum:g}.")
    return nombre


def texte_obligatoire(valeur, nom_champ):
    """Retourne le texte nettoyé ou lève une erreur s'il est vide."""
    valeur = (valeur or "").strip()
    if not valeur:
        raise ErreurMetier(f"{nom_champ} est obligatoire.")
    return valeur


def message_difference(difference):
    """Message affiché lors d'un échange de boisson."""
    if difference > 0:
        return f"Le client doit payer {formater_montant(difference)} de plus"
    if difference < 0:
        return f"Rembourser {formater_montant(-difference)} au client"
    return "Aucune différence de prix : rien à payer ni à rembourser"
