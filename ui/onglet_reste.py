"""Onglet Reste : saisie de fin de journée et calcul automatique."""
import tkinter as tk
from tkinter import ttk

from modules import journalier
from ui.style import OngletBase, Tableau, SelecteurBoisson, securise
from utils import aujourd_hui_fr, date_fr_vers_iso, formater_montant


class OngletReste(OngletBase):
    def __init__(self, parent):
        super().__init__(parent)
        ttk.Label(self, text="Reste des boissons", style="Titre.TLabel").pack(
            anchor="w", pady=(0, 8))

        outils = ttk.Frame(self)
        outils.pack(fill="x", pady=(0, 8))
        ttk.Label(outils, text="Date").pack(side="left")
        self.date = tk.StringVar(value=aujourd_hui_fr())
        ttk.Entry(outils, textvariable=self.date, width=12).pack(side="left", padx=(6, 12))
        ttk.Button(outils, text="Afficher", command=self.rafraichir).pack(side="left")

        formulaire = ttk.LabelFrame(self, text="Saisir le reste de fin de journée", padding=12)
        formulaire.pack(fill="x", pady=(0, 10))
        ttk.Label(formulaire, text="Boisson").grid(row=0, column=0, sticky="w", pady=4)
        self.selecteur = SelecteurBoisson(formulaire, width=40)
        self.selecteur.grid(row=0, column=1, sticky="ew", padx=10, pady=4)
        ttk.Label(formulaire, text="Stock restant").grid(row=1, column=0, sticky="w", pady=4)
        self.restant = tk.StringVar(value="0")
        ttk.Entry(formulaire, textvariable=self.restant, width=12).grid(
            row=1, column=1, sticky="w", padx=10, pady=4)
        ttk.Button(formulaire, text="Calculer et enregistrer",
                   style="Principal.TButton", command=self.valider).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))

        resume = ttk.Frame(self)
        resume.pack(fill="x", pady=(0, 8))
        self.total_vendu = ttk.Label(resume, style="Succes.TLabel")
        self.total_vendu.pack(side="left")
        self.total_montant = ttk.Label(resume, style="Titre.TLabel")
        self.total_montant.pack(side="right")

        self.tableau = Tableau(self, (
            ("boisson", "Boisson", 220, "w"),
            ("initial", "Reste veille (A)", 120, "e"),
            ("entrees", "Ajouté (B)", 100, "e"),
            ("disponible", "Total (A + B)", 110, "e"),
            ("vendue", "Vendue", 90, "e"),
            ("reste", "Reste", 90, "e"),
            ("montant", "Recette", 140, "e"),
        ), hauteur=14)
        self.tableau.pack(fill="both", expand=True)
        self.lignes_journalieres = {}
        self.tableau.lier_selection(self.selection_boisson)

    def _date_iso(self):
        return date_fr_vers_iso(self.date.get(), "La date", True)

    def rafraichir(self):
        from modules import boissons
        succes, liste = securise(self, boissons.lister)
        if succes:
            self.selecteur.charger(liste)
        succes, date_jour = securise(self, self._date_iso)
        if not succes:
            return
        succes, lignes = securise(self, journalier.lister, date_jour)
        if not succes:
            return
        nb_vendu = 0
        montant = 0
        for ligne in lignes:
            nb_vendu += ligne["quantite_vendue"]
            montant += ligne["recette"]
        self.lignes_journalieres = {ligne["boisson_id"]: ligne for ligne in lignes}
        self.tableau.remplir([
            (ligne["boisson_id"], (
                ligne["nom"], ligne["stock_initial"], ligne["entrees"],
                ligne["stock_disponible"], ligne["quantite_vendue"],
                "—" if ligne["stock_restant"] is None else ligne["stock_restant"],
                formater_montant(ligne["recette"])),
             "alerte" if ligne["stock_restant"] == 0
             or ligne["veille_incomplete"] else "")
            for ligne in lignes
        ])
        self.total_vendu.configure(text=f"Total vendu : {nb_vendu}")
        self.total_montant.configure(text="Recette : " + formater_montant(montant))

    def selection_boisson(self):
        boisson_id = self.tableau.selection_id()
        ligne = self.lignes_journalieres.get(boisson_id)
        if ligne:
            if boisson_id in self.selecteur._ids:
                self.selecteur.current(self.selecteur._ids.index(boisson_id))
            if ligne["stock_restant"] is not None:
                self.restant.set(str(ligne["stock_restant"]))
            else:
                self.restant.set("0")

    def valider(self):
        succes, date_jour = securise(self, self._date_iso)
        if not succes:
            return
        succes, resultat = securise(self, journalier.enregistrer_reste,
                                    date_jour, self.selecteur.boisson_id(),
                                    self.restant.get())
        if succes:
            self.rafraichir()
            self.notifier_changement()
