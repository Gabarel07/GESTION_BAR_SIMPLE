"""Onglet Ventes : saisie d'une vente avec total en temps réel."""
import tkinter as tk
from tkinter import ttk

from modules import boissons, ventes
from ui.style import OngletBase, SelecteurBoisson, Tableau, securise
from utils import ErreurMetier, formater_montant, lire_entier


def libelle_boisson(boisson):
    """Texte affiché dans les listes : nom, prix de vente et stock."""
    stock_txt = (f"stock : {boisson['quantite']}" if boisson["quantite"] > 0
                 else "épuisé")
    return f"{boisson['nom']} — {formater_montant(boisson['prix_vente'])} " \
           f"({stock_txt})"


class OngletVentes(OngletBase):
    """Formulaire de vente (caissier, manager, superadmin)."""

    def __init__(self, parent):
        super().__init__(parent)
        self.boissons = {}

        ttk.Label(self, text="Nouvelle vente", style="Titre.TLabel").pack(
            anchor="w", pady=(0, 8))

        formulaire = ttk.LabelFrame(self, text="Vente", padding=14)
        formulaire.pack(fill="x")
        formulaire.columnconfigure(1, weight=1)

        ttk.Label(formulaire, text="Boisson").grid(row=0, column=0,
                                                   sticky="w", pady=4)
        self.selecteur = SelecteurBoisson(
            formulaire, formateur=libelle_boisson, width=52)
        self.selecteur.grid(row=0, column=1, sticky="ew", padx=12, pady=4)
        self.selecteur.bind("<<ComboboxSelected>>", self.recalculer)

        ttk.Label(formulaire, text="Quantité").grid(row=1, column=0,
                                                    sticky="w", pady=4)
        self.quantite = tk.StringVar(value="1")
        self.quantite.trace_add("write", self.recalculer)
        champ = ttk.Entry(formulaire, textvariable=self.quantite, width=10)
        champ.grid(row=1, column=1, sticky="w", padx=12, pady=4)
        champ.bind("<Return>", lambda _e: self.valider())

        ttk.Label(formulaire, text="Prix total").grid(row=2, column=0,
                                                      sticky="w", pady=4)
        self.lbl_total = ttk.Label(formulaire, text="—",
                                   style="Titre.TLabel")
        self.lbl_total.grid(row=2, column=1, sticky="w", padx=12, pady=4)

        self.lbl_info = ttk.Label(formulaire, text="")
        self.lbl_info.grid(row=3, column=0, columnspan=2, sticky="w",
                           pady=(4, 8))
        ttk.Button(formulaire, text="Valider la vente",
                   style="Principal.TButton",
                   command=self.valider).grid(row=4, column=0, columnspan=2,
                                              sticky="w")

        entete = ttk.Frame(self)
        entete.pack(fill="x", pady=(16, 6))
        ttk.Label(entete, text="Ventes du jour",
                  style="Titre.TLabel").pack(side="left")
        self.lbl_total_jour = ttk.Label(entete, style="Succes.TLabel")
        self.lbl_total_jour.pack(side="right")

        self.tableau = Tableau(self, (
            ("heure", "Heure", 80, "center"),
            ("boisson", "Boisson", 240, "w"),
            ("quantite", "Qté", 70, "e"),
            ("prix", "Prix unitaire", 120, "e"),
            ("total", "Total", 130, "e"),
            ("operateur", "Vendeur", 120, "w"),
        ), hauteur=8)
        self.tableau.pack(fill="both", expand=True)

    def rafraichir(self):
        """Recharge la liste des boissons et les ventes du jour."""
        succes, liste = securise(self, boissons.lister)
        if succes:
            self.boissons = {b["id"]: b for b in liste}
            self.selecteur.charger(liste)
        succes, ventes_jour = securise(self, ventes.ventes_du_jour)
        if succes:
            self.tableau.remplir([
                (None, (v["date_vente"][11:16], v["boisson_nom"],
                        v["quantite"], formater_montant(v["prix_unitaire"]),
                        formater_montant(v["total"]), v["operateur"] or ""),
                 "")
                for v in ventes_jour])
            self.lbl_total_jour.configure(
                text="Total du jour : "
                     + formater_montant(sum(v["total"] for v in ventes_jour)))
        self.recalculer()

    def recalculer(self, *_):
        """Met à jour le prix total et l'avertissement de stock."""
        boisson = self.boissons.get(self.selecteur.boisson_id())
        self.lbl_info.configure(text="", style="TLabel")
        if boisson is None:
            self.lbl_total.configure(text="—")
            return
        try:
            quantite = lire_entier(self.quantite.get(), "La quantité",
                                   minimum=1)
        except ErreurMetier:
            self.lbl_total.configure(text="—")
            return
        self.lbl_total.configure(
            text=formater_montant(boisson["prix_vente"] * quantite))
        if quantite > boisson["quantite"]:
            self.lbl_info.configure(
                style="Alerte.TLabel",
                text=f"Stock insuffisant : {boisson['quantite']} "
                     "disponible(s).")
        else:
            self.lbl_info.configure(
                text=f"Stock disponible : {boisson['quantite']}")

    def valider(self):
        """Enregistre la vente (le stock est vérifié puis déduit)."""
        succes, resume = securise(self, ventes.vendre,
                                  self.selecteur.boisson_id(),
                                  self.quantite.get())
        if not succes:
            return
        self.quantite.set("1")
        self.rafraichir()
        self.notifier_changement()
        self.lbl_info.configure(
            style="Succes.TLabel",
            text=f"Vente enregistrée : {resume['quantite']} × "
                 f"{resume['boisson']} = {formater_montant(resume['total'])}")
