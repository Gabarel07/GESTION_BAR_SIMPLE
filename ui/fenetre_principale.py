"""Fenêtre principale : en-tête, bandeau d'alerte et onglets autorisés."""
import tkinter as tk
from tkinter import ttk

import config
from auth import Session, a_droit
from modules import stock
from ui.onglet_boissons import OngletBoissons
from ui.onglet_depenses import OngletDepenses
from ui.onglet_impression import OngletImpression
from ui.onglet_rapports import OngletRapports
from ui.onglet_stock import OngletStock
from ui.onglet_entree_stock import OngletEntreeStock
from ui.onglet_reste import OngletReste
from ui.style import appliquer_style, confirmer
from utils import aujourd_hui_fr

# (permission requise, titre de l'onglet, classe). Pour ajouter un onglet :
# créer sa classe dans ui/ puis ajouter une ligne ici.
ONGLETS = (
    ("boissons", "Boissons", OngletBoissons),
    ("stock_modifier", "Entrée stock", OngletEntreeStock),
    ("stock_voir", "Restes", OngletReste),
    ("depenses", "Dépenses", OngletDepenses),
    ("rapports", "Rapports", OngletRapports),
    ("rapports", "Impression", OngletImpression),
)

NOMS_ROLES = {
    config.ROLE_SUPERADMIN: "Superadmin",
}


class FenetrePrincipale(tk.Tk):
    """Application : seuls les onglets autorisés pour le rôle sont créés."""

    def __init__(self):
        super().__init__()
        self.deconnexion = False  # lu par main.py à la fermeture
        self.title(config.NOM_APPLICATION)
        self.minsize(*config.TAILLE_MIN_FENETRE)
        self.geometry(config.TAILLE_INITIALE_FENETRE)
        appliquer_style(self)

        self._construire_entete()
        self.bandeau = ttk.Label(self, style="Bandeau.TLabel", anchor="center")

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=8)
        for permission, titre, classe in ONGLETS:
            if a_droit(permission):
                self.notebook.add(classe(self.notebook), text=titre)
        self.notebook.bind("<<NotebookTabChanged>>", self._onglet_change)

        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.actualiser_bandeau()
        self._onglet_change()

    def _construire_entete(self):
        """Bandeau bleu : nom de l'application, utilisateur, déconnexion."""
        entete = ttk.Frame(self, style="Entete.TFrame", padding=(16, 10))
        entete.pack(fill="x")
        ttk.Label(entete, text=config.NOM_APPLICATION,
                  style="EnteteTitre.TLabel").pack(side="left")
        ttk.Button(entete, text="Déconnexion",
                   command=self.se_deconnecter).pack(side="right")
        role = NOMS_ROLES.get(Session.role(), Session.role())
        ttk.Label(
            entete, style="Entete.TLabel",
            text=f"{Session.nom()} ({role})  —  {aujourd_hui_fr()}"
        ).pack(side="right", padx=16)

    def _onglet_change(self, _evenement=None):
        """Recharge les données de l'onglet qui vient d'être affiché."""
        selection = self.notebook.select()
        if selection:
            self.nametowidget(selection).rafraichir()

    def actualiser_bandeau(self):
        """Affiche (ou masque) le bandeau rouge si des boissons sont sous
        leur seuil d'alerte."""
        try:
            alertes = stock.boissons_en_alerte()
        except Exception:  # le bandeau ne doit jamais bloquer l'application
            alertes = []
        if not alertes:
            self.bandeau.pack_forget()
            return
        noms = ", ".join(f"{b['nom']} ({b['quantite']})" for b in alertes[:6])
        suite = " …" if len(alertes) > 6 else ""
        self.bandeau.configure(
            text=f"⚠  ALERTE STOCK : {len(alertes)} boisson(s) sous le seuil "
                 f"— {noms}{suite}")
        self.bandeau.pack(fill="x", before=self.notebook)

    def se_deconnecter(self):
        """Ferme la fenêtre et retourne à l'écran de connexion."""
        if confirmer(self, "Voulez-vous vraiment vous déconnecter ?",
                     "Déconnexion"):
            self.deconnexion = True
            self.destroy()
