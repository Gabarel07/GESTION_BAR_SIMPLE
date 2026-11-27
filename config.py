"""Configuration générale de l'application « GESTION BAR ».

Tous les paramètres modifiables (devise, couleurs, rôles, privilèges…)
sont regroupés ici pour rester faciles à adapter.
"""
import sys
from pathlib import Path

# --------------------------------------------------------------------------
# Application
# --------------------------------------------------------------------------
NOM_APPLICATION = "GESTION BAR"
VERSION = "1.4.0"
TAILLE_MIN_FENETRE = (1000, 650)
TAILLE_INITIALE_FENETRE = "1150x720"

# Dossier de l'application (fonctionne aussi une fois transformée en .exe)
if getattr(sys, "frozen", False):
    DOSSIER_APP = Path(sys.executable).resolve().parent
else:
    DOSSIER_APP = Path(__file__).resolve().parent

# Base de données SQLite locale
# (l'ancienne base « ange_bar.db » est reprise automatiquement, voir database.py)
CHEMIN_BD = DOSSIER_APP / "gestion_bar.db"
ANCIEN_CHEMIN_BD = DOSSIER_APP / "ange_bar.db"

# Dossier où sont enregistrés les rapports PDF
DOSSIER_RAPPORTS = DOSSIER_APP / "rapports"

# --------------------------------------------------------------------------
# Règles métier
# --------------------------------------------------------------------------
DEVISE = "FC"                 # Francs congolais (modifiable)
COEFFICIENT_SEUIL = 0.5       # seuil d'alerte = quantité initiale x 0.5
LONGUEUR_MIN_MOT_DE_PASSE = 6

# Échange de boisson : la boisson rendue par le client est-elle remise en
# stock ? (False = les deux stocks sont diminués, comme demandé au cahier
# des charges ; True = la boisson rendue revient en stock.)
REMETTRE_BOISSON_RENDUE_EN_STOCK = False

# --------------------------------------------------------------------------
# Rôles, statuts et motifs
# --------------------------------------------------------------------------
ROLE_SUPERADMIN = "superadmin"

ROLES_UTILISATEUR = (ROLE_SUPERADMIN,) 
ROLES_PERSONNEL = ()

STATUT_ACTIF = "actif"
STATUT_INACTIF = "inactif"
STATUT_SUPPRIME = "supprime"
STATUTS_PERSONNEL = (STATUT_ACTIF, STATUT_INACTIF, STATUT_SUPPRIME)

MOTIFS_FIN = ("démission", "fin de contrat", "renvoi", "autre")

CATEGORIES_PAR_DEFAUT = ("Bières", "Sodas", "Jus", "Eaux", "Vins",
                         "Spiritueux", "Autres", "Nouvelles Catégories")

# --------------------------------------------------------------------------
# Privilèges par rôle
# --------------------------------------------------------------------------
PERMISSIONS = {
    ROLE_SUPERADMIN: {"boissons", "stock_voir", "stock_modifier", "ventes",
                      "rapports", "depenses"},
}

# --------------------------------------------------------------------------
# Comptes créés au tout premier lancement
# --------------------------------------------------------------------------
COMPTES_PAR_DEFAUT = (
    ("superadmin", "admin123", ROLE_SUPERADMIN),
)

# --------------------------------------------------------------------------
# Thème clair
# --------------------------------------------------------------------------
COULEURS = {
    "entete": "#12306b",        # bleu foncé (en-têtes)
    "entete_clair": "#1f4a9c",
    "fond": "#ffffff",          # blanc
    "fond_alterne": "#f3f6fb",
    "texte": "#1b1b1b",
    "texte_clair": "#ffffff",
    "alerte": "#c62828",        # rouge
    "alerte_fond": "#fdeaea",
    "ok": "#2e7d32",            # vert
    "neutre": "#6b7280",
}

ETAT_OK = "🟢 OK"
ETAT_ALERTE = "🔴 ALERTE"
