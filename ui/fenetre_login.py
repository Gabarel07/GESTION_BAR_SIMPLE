"""Fenêtre de connexion (nom d'utilisateur + mot de passe masqué)."""
import tkinter as tk
from tkinter import messagebox, ttk

import config
from auth import authentifier
from ui.style import appliquer_style, centrer
from utils import ErreurMetier


class FenetreLogin(tk.Tk):
    """Demande les identifiants. En cas de succès, la session est ouverte
    et la fenêtre se ferme ; si on la ferme sans se connecter, l'application
    s'arrête (voir main.py)."""

    def __init__(self):
        super().__init__()
        self.title(f"{config.NOM_APPLICATION} — Connexion")
        self.resizable(False, False)
        appliquer_style(self)

        self.nom = tk.StringVar()
        self.mot_de_passe = tk.StringVar()
        self._construire()
        self.bind("<Return>", lambda _e: self.connecter())
        centrer(self)
        self.champ_nom.focus_set()

    def _construire(self):
        """Dessine l'en-tête et le formulaire."""
        entete = ttk.Frame(self, style="Entete.TFrame", padding=(40, 22))
        entete.pack(fill="x")
        ttk.Label(entete, text=config.NOM_APPLICATION,
                  style="EnteteTitre.TLabel").pack()
        ttk.Label(entete, text="Gestion du stock",
                  style="Entete.TLabel").pack(pady=(4, 0))

        formulaire = ttk.Frame(self, padding=(40, 24, 40, 8))
        formulaire.pack(fill="both", expand=True)
        formulaire.columnconfigure(0, weight=1)

        ttk.Label(formulaire, text="Nom d'utilisateur").grid(
            row=0, column=0, sticky="w")
        self.champ_nom = ttk.Entry(formulaire, textvariable=self.nom,
                                   width=32)
        self.champ_nom.grid(row=1, column=0, sticky="ew", pady=(2, 12))

        ttk.Label(formulaire, text="Mot de passe").grid(
            row=2, column=0, sticky="w")
        self.champ_mdp = ttk.Entry(formulaire, textvariable=self.mot_de_passe,
                                   show="•", width=32)
        self.champ_mdp.grid(row=3, column=0, sticky="ew", pady=(2, 18))

        ttk.Button(formulaire, text="Se connecter", style="Principal.TButton",
                   command=self.connecter).grid(row=4, column=0, sticky="ew")
        ttk.Label(formulaire, text=f"Version {config.VERSION}",
                  style="Sous.TLabel").grid(row=5, column=0, pady=(14, 0))

    def connecter(self):
        """Vérifie les identifiants ; message clair en cas d'échec."""
        try:
            authentifier(self.nom.get(), self.mot_de_passe.get())
        except ErreurMetier as erreur:
            messagebox.showerror("Connexion impossible", str(erreur),
                                 parent=self)
            self.mot_de_passe.set("")
            self.champ_mdp.focus_set()
            return
        except Exception as erreur:
            messagebox.showerror("Erreur inattendue",
                                 f"Connexion impossible :\n{erreur}",
                                 parent=self)
            return
        self.destroy()
