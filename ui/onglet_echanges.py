"""Onglet Échanges : boisson rendue contre boisson prise."""
import tkinter as tk
from tkinter import messagebox, ttk

from modules import boissons, echanges
from ui.onglet_ventes import libelle_boisson
from ui.style import OngletBase, SelecteurBoisson, Tableau, securise
from utils import aujourd_hui, formater_montant, message_difference


class OngletEchanges(OngletBase):
    """Formulaire d'échange avec calcul de la différence en temps réel."""

    def __init__(self, parent):
        super().__init__(parent)

        ttk.Label(self, text="Échange de boisson", style="Titre.TLabel").pack(
            anchor="w", pady=(0, 8))

        formulaire = ttk.LabelFrame(self, text="Échange", padding=14)
        formulaire.pack(fill="x")
        formulaire.columnconfigure(1, weight=1)

        ttk.Label(formulaire, text="Boisson rendue").grid(
            row=0, column=0, sticky="w", pady=4)
        self.rendue = SelecteurBoisson(formulaire, formateur=libelle_boisson,
                                       width=52)
        self.rendue.grid(row=0, column=1, sticky="ew", padx=12, pady=4)

        ttk.Label(formulaire, text="Boisson prise").grid(
            row=1, column=0, sticky="w", pady=4)
        self.prise = SelecteurBoisson(formulaire, formateur=libelle_boisson,
                                      width=52)
        self.prise.grid(row=1, column=1, sticky="ew", padx=12, pady=4)

        ttk.Label(formulaire, text="Quantité").grid(row=2, column=0,
                                                    sticky="w", pady=4)
        self.quantite = tk.StringVar(value="1")
        champ = ttk.Entry(formulaire, textvariable=self.quantite, width=10)
        champ.grid(row=2, column=1, sticky="w", padx=12, pady=4)
        champ.bind("<Return>", lambda _e: self.valider())

        for selecteur in (self.rendue, self.prise):
            selecteur.bind("<<ComboboxSelected>>", self.recalculer)
        self.quantite.trace_add("write", self.recalculer)

        self.lbl_difference = ttk.Label(formulaire, text="",
                                        style="Titre.TLabel")
        self.lbl_difference.grid(row=3, column=0, columnspan=2, sticky="w",
                                 pady=(8, 8))
        ttk.Button(formulaire, text="Valider l'échange",
                   style="Principal.TButton",
                   command=self.valider).grid(row=4, column=0, columnspan=2,
                                              sticky="w")

        ttk.Label(self, text="Échanges du jour",
                  style="Titre.TLabel").pack(anchor="w", pady=(16, 6))
        self.tableau = Tableau(self, (
            ("heure", "Heure", 70, "center"),
            ("rendue", "Boisson rendue", 190, "w"),
            ("prise", "Boisson prise", 190, "w"),
            ("quantite", "Qté", 60, "e"),
            ("difference", "Différence", 120, "e"),
            ("reglement", "Règlement", 130, "w"),
            ("operateur", "Opérateur", 110, "w"),
        ), hauteur=8)
        self.tableau.pack(fill="both", expand=True)

    def rafraichir(self):
        """Recharge les listes de boissons et les échanges du jour."""
        succes, liste = securise(self, boissons.lister)
        if succes:
            self.rendue.charger(liste)
            self.prise.charger(liste)
        jour = aujourd_hui()
        succes, historique = securise(self, echanges.lister_echanges,
                                      jour, jour)
        if succes:
            self.tableau.remplir([
                (None, (e["date_echange"][11:16], e["nom_rendue"],
                        e["nom_prise"], e["quantite"],
                        formater_montant(e["difference"]),
                        self._reglement(e["difference"]),
                        e["operateur"] or ""), "")
                for e in historique])
        self.recalculer()

    @staticmethod
    def _reglement(difference):
        """Texte court pour le tableau."""
        if difference > 0:
            return "Client a payé"
        if difference < 0:
            return "Remboursé"
        return "Sans différence"

    def recalculer(self, *_):
        """Affiche la différence de prix (ou la raison pour laquelle elle
        ne peut pas encore être calculée)."""
        rendue_id, prise_id = self.rendue.boisson_id(), self.prise.boisson_id()
        self.lbl_difference.configure(style="Titre.TLabel")
        if rendue_id is None or prise_id is None:
            self.lbl_difference.configure(text="")
            return
        if rendue_id == prise_id:
            self.lbl_difference.configure(
                style="Alerte.TLabel",
                text="La boisson rendue et la boisson prise doivent être "
                     "différentes.")
            return
        difference = echanges.previsualiser(rendue_id, prise_id,
                                            self.quantite.get())
        self.lbl_difference.configure(
            text="" if difference is None else message_difference(difference))

    def valider(self):
        """Enregistre l'échange et annonce clairement la différence."""
        succes, resultat = securise(
            self, echanges.echanger, self.rendue.boisson_id(),
            self.prise.boisson_id(), self.quantite.get())
        if not succes:
            return
        messagebox.showinfo("Échange enregistré", resultat["message"],
                            parent=self)
        self.quantite.set("1")
        self.rafraichir()
        self.notifier_changement()
