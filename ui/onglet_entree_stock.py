"""Onglet Entrée stock : ajouts de la journée (cumulés) et détail de chaque ajout.

    A = reste de la veille (reporté automatiquement, non modifiable)
    B = ajouts du jour (chaque saisie s'ajoute au cumul)
    Total = A + B
"""
import tkinter as tk
from tkinter import messagebox, ttk

from modules import boissons, journalier
from ui.style import (OngletBase, SelecteurBoisson, Tableau, confirmer,
                      securise)
from utils import (ErreurMetier, aujourd_hui_fr, date_fr_vers_iso,
                   formater_montant)


class OngletEntreeStock(OngletBase):
    def __init__(self, parent):
        super().__init__(parent)
        ttk.Label(self, text="Entrée stock", style="Titre.TLabel").pack(
            anchor="w", pady=(0, 8))

        outils = ttk.Frame(self)
        outils.pack(fill="x", pady=(0, 8))
        ttk.Label(outils, text="Date").pack(side="left")
        self.date = tk.StringVar(value=aujourd_hui_fr())
        ttk.Entry(outils, textvariable=self.date, width=12).pack(
            side="left", padx=(6, 12))
        ttk.Button(outils, text="Afficher",
                   command=self.rafraichir).pack(side="left")

        formulaire = ttk.LabelFrame(self, text="Ajouter du stock", padding=12)
        formulaire.pack(fill="x", pady=(0, 6))
        ttk.Label(formulaire, text="Boisson").grid(
            row=0, column=0, sticky="w", pady=4)
        self.selecteur = SelecteurBoisson(formulaire, width=40)
        self.selecteur.grid(row=0, column=1, sticky="w", padx=10, pady=4)
        self.selecteur.bind("<<ComboboxSelected>>",
                            lambda _e: (self._maj_total(),
                                        self._charger_detail()))

        ttk.Label(formulaire, text="Nombre de casiers").grid(
            row=1, column=0, sticky="w", pady=4)
        self.casiers = tk.StringVar()
        ttk.Entry(formulaire, textvariable=self.casiers, width=12).grid(
            row=1, column=1, sticky="w", padx=10, pady=4)

        ttk.Label(formulaire, text="Bouteilles seules en plus "
                                   "(facultatif)").grid(
            row=2, column=0, sticky="w", pady=4)
        self.vrac = tk.StringVar()
        ttk.Entry(formulaire, textvariable=self.vrac, width=12).grid(
            row=2, column=1, sticky="w", padx=10, pady=4)

        ttk.Label(formulaire, text="Prix d'achat du casier "
                                   "(facultatif)").grid(
            row=3, column=0, sticky="w", pady=4)
        self.prix = tk.StringVar()
        ttk.Entry(formulaire, textvariable=self.prix, width=12).grid(
            row=3, column=1, sticky="w", padx=10, pady=4)

        self.lbl_total = ttk.Label(formulaire, style="Sous.TLabel")
        self.lbl_total.grid(row=4, column=0, columnspan=2, sticky="w",
                            pady=(4, 0))
        ttk.Button(formulaire, text="Ajouter au stock",
                   style="Principal.TButton", command=self.ajouter).grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))
        for variable in (self.casiers, self.vrac):
            variable.trace_add("write", lambda *_: self._maj_total())

        self.avertissement = ttk.Label(self, style="Alerte.TLabel",
                                       wraplength=900)
        self.avertissement.pack(anchor="w", pady=(0, 4))

        self.tableau = Tableau(self, (
            ("boisson", "Boisson", 230, "w"),
            ("veille", "Reste veille (A)", 120, "e"),
            ("ajoute", "Ajouté aujourd'hui (B)", 150, "e"),
            ("total", "Total (A + B)", 110, "e"),
            ("reste", "Reste du soir", 110, "e"),
            ("vendu", "Vendu", 90, "e"),
        ), hauteur=8)
        self.tableau.pack(fill="both", expand=True)
        self.tableau.lier_selection(self._selection)

        self.titre_detail = ttk.Label(self, style="Sous.TLabel")
        self.titre_detail.pack(anchor="w", pady=(8, 2))
        self.detail = Tableau(self, (
            ("heure", "Heure", 80, "center"),
            ("casiers", "Casiers", 90, "e"),
            ("quantite", "Bouteilles (total)", 140, "e"),
            ("prix", "Prix d'achat unitaire", 160, "e"),
            ("operateur", "Saisi par", 140, "w"),
        ), hauteur=4)
        self.detail.pack(fill="both", expand=True)
        ttk.Button(self, text="Annuler l'ajout sélectionné",
                   command=self.annuler).pack(anchor="w", pady=(6, 0))
        self.lignes = {}
        self.catalogue = {}

    # ------------------------------------------------------------------
    def _date(self, silencieux=False):
        """Date saisie au format ISO, ou None (avec message si pas silencieux)."""
        if silencieux:
            try:
                return date_fr_vers_iso(self.date.get(), "La date", True)
            except ErreurMetier:
                return None
        succes, date_iso = securise(self, date_fr_vers_iso, self.date.get(),
                                    "La date", True)
        return date_iso if succes else None

    def rafraichir(self):
        date_jour = self._date()
        if date_jour is None:
            return
        succes, liste = securise(self, boissons.lister)
        if succes:
            self.selecteur.charger(liste)
            self.catalogue = {b["id"]: b for b in liste}
        succes, lignes = securise(self, journalier.lister, date_jour)
        if not succes:
            return
        self.lignes = {ligne["boisson_id"]: ligne for ligne in lignes}
        self.tableau.remplir([
            (ligne["boisson_id"], (
                ligne["nom"], ligne["stock_initial"], ligne["entrees"],
                ligne["stock_disponible"],
                "—" if ligne["stock_restant"] is None
                else ligne["stock_restant"],
                ligne["quantite_vendue"] if ligne["stock_restant"] is not None
                else "—"),
             "alerte" if ligne["veille_incomplete"] else "")
            for ligne in lignes])
        incompletes = [ligne["nom"] for ligne in lignes
                       if ligne["veille_incomplete"]]
        self.avertissement.configure(
            text=("⚠ Reste de la veille non saisi pour : "
                  + ", ".join(incompletes) + ". Le reste veille (A) est "
                  "estimé : saisissez le reste de la veille dans l'onglet "
                  "Restes pour des bénéfices exacts.") if incompletes else "")
        self._maj_total()
        self._charger_detail()

    def _maj_total(self):
        """Affiche la conversion casiers -> bouteilles de l'arrivage saisi."""
        boisson = self.catalogue.get(self.selecteur.boisson_id())
        if boisson is None:
            self.lbl_total.configure(text="")
            return
        par_casier = boisson["bouteilles_par_casier"]
        try:
            casiers = int(self.casiers.get().strip() or 0)
            vrac = int(self.vrac.get().strip() or 0)
        except ValueError:
            self.lbl_total.configure(text="")
            return
        self.lbl_total.configure(
            text=f"1 casier = {par_casier} bouteilles  →  {casiers} × "
                 f"{par_casier} + {vrac} = {casiers * par_casier + vrac} "
                 "bouteilles à ajouter")

    def _selection(self):
        boisson_id = self.tableau.selection_id()
        if boisson_id in self.selecteur._ids:
            self.selecteur.current(self.selecteur._ids.index(boisson_id))
        self._maj_total()
        self._charger_detail()

    def _charger_detail(self):
        """Affiche le détail des ajouts de la boisson choisie pour la date."""
        boisson_id = self.selecteur.boisson_id()
        date_jour = self._date(silencieux=True)
        ligne = self.lignes.get(boisson_id)
        if boisson_id is None or date_jour is None or ligne is None:
            self.detail.remplir([])
            self.titre_detail.configure(
                text="Détail du jour : choisissez une boisson.")
            return
        succes, ajouts = securise(self, journalier.ajouts_du_jour, date_jour,
                                  boisson_id)
        if not succes:
            return
        self.titre_detail.configure(
            text=f"Détail du jour — {ligne['nom']} : {ligne['stock_initial']} "
                 f"(veille) + {ligne['entrees']} (ajouts) = "
                 f"{ligne['stock_disponible']}")
        self.detail.remplir([
            (a["id"], ((a["date_ajout"] or "")[11:16], a["casiers"],
                       a["quantite"],
                       "—" if a["prix_achat_unitaire"] is None
                       else formater_montant(a["prix_achat_unitaire"]),
                       a["operateur"] or ""), "")
            for a in ajouts])

    # ------------------------------------------------------------------
    def ajouter(self):
        date_jour = self._date()
        if date_jour is None:
            return
        succes, _ = securise(self, journalier.enregistrer_ajout, date_jour,
                             self.selecteur.boisson_id(), self.casiers.get(),
                             self.vrac.get(), self.prix.get())
        if succes:
            self.casiers.set("")
            self.vrac.set("")
            self.prix.set("")
            self.rafraichir()
            self.notifier_changement()

    def annuler(self):
        ajout_id = self.detail.selection_id()
        if ajout_id is None:
            messagebox.showinfo("Entrée stock",
                                "Sélectionnez un ajout dans le détail du jour.",
                                parent=self)
            return
        if not confirmer(self, "Annuler cet ajout ?\n\nLe cumul du jour et les "
                               "ventes calculées seront recalculés.",
                         "Annuler un ajout"):
            return
        succes, _ = securise(self, journalier.annuler_ajout, ajout_id)
        if succes:
            self.rafraichir()
            self.notifier_changement()
