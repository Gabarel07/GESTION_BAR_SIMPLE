"""Onglet Stock : état du stock, entrées, sorties et historique."""
import tkinter as tk
from tkinter import messagebox, ttk

from auth import a_droit
from modules import stock
from ui.style import (Dialogue, OngletBase, Tableau, barre_outils, securise)
from utils import formater_date


class DialogueMouvement(Dialogue):
    """Saisie d'une entrée (réapprovisionnement) ou d'une sortie de stock."""

    def __init__(self, parent, boisson, entree=True):
        self.boisson = boisson
        self.entree = entree
        super().__init__(parent, "Entrée de stock" if entree
                         else "Sortie de stock")

    def construire(self, corps):
        self.quantite = tk.StringVar(value="1")
        self.motif = tk.StringVar()
        ttk.Label(corps, style="Titre.TLabel",
                  text=self.boisson["nom"]).grid(
            row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(corps, style="Sous.TLabel",
                  text=f"Stock actuel : {self.boisson['quantite']}").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(0, 8))
        self._ligne = 2
        champ = self.ajouter("Quantité",
                             ttk.Entry(corps, textvariable=self.quantite,
                                       width=14))
        self.ajouter("Motif (facultatif)",
                     ttk.Entry(corps, textvariable=self.motif, width=34))
        champ.focus_set()

    def valider(self):
        action = stock.entree_stock if self.entree else stock.sortie_stock
        action(self.boisson["id"], self.quantite.get(), self.motif.get())
        self.resultat = True
        return True


class OngletStock(OngletBase):
    """Tableau du stock (🟢 OK / 🔴 ALERTE) et historique des mouvements."""

    def __init__(self, parent):
        super().__init__(parent)
        self.boissons = {}

        ttk.Label(self, text="Stock actuel", style="Titre.TLabel").pack(
            anchor="w", pady=(0, 8))

        outils = barre_outils(self)
        peut_modifier = a_droit("stock_modifier")
        self.btn_entree = ttk.Button(
            outils, text="Entrée de stock", style="Principal.TButton",
            command=lambda: self.mouvement(True))
        self.btn_sortie = ttk.Button(
            outils, text="Sortie de stock",
            command=lambda: self.mouvement(False))
        for bouton in (self.btn_entree, self.btn_sortie):
            bouton.pack(side="left", padx=(0, 8))
            if not peut_modifier:  # rôle en consultation seule : grisé
                bouton.state(["disabled"])
        ttk.Button(outils, text="Actualiser",
                   command=self.rafraichir).pack(side="left")
        if not peut_modifier:
            ttk.Label(outils, style="Sous.TLabel",
                      text="Consultation seule").pack(side="right")

        self.tableau = Tableau(self, (
            ("nom", "Boisson", 240, "w"),
            ("categorie", "Catégorie", 140, "w"),
            ("quantite", "Quantité", 90, "e"),
            ("seuil", "Seuil d'alerte", 110, "e"),
            ("etat", "État", 120, "center"),
        ), hauteur=9)
        self.tableau.pack(fill="both", expand=True)
        self.tableau.lier_selection(self.afficher_historique)

        entete_histo = ttk.Frame(self)
        entete_histo.pack(fill="x", pady=(12, 6))
        self.titre_histo = ttk.Label(entete_histo, style="Titre.TLabel",
                                     text="Historique des mouvements")
        self.titre_histo.pack(side="left")
        ttk.Button(entete_histo, text="Tout l'historique",
                   command=self.tableau.deselectionner).pack(side="right")

        self.historique = Tableau(self, (
            ("date", "Date", 130, "w"),
            ("boisson", "Boisson", 200, "w"),
            ("type", "Type", 130, "w"),
            ("quantite", "Quantité", 80, "e"),
            ("motif", "Motif", 220, "w"),
            ("operateur", "Opérateur", 110, "w"),
        ), hauteur=7)
        self.historique.pack(fill="both", expand=True)

    def rafraichir(self):
        """Recharge le tableau du stock puis l'historique."""
        succes, lignes = securise(self, stock.lister_stock)
        if not succes:
            return
        self.boissons = {ligne["id"]: ligne for ligne in lignes}
        self.tableau.remplir([
            (b["id"],
             (b["nom"], b["categorie"] or "", b["quantite"],
              f"{b['seuil_alerte']:g}", b["etat"]),
             "alerte" if b["en_alerte"] else "")
            for b in lignes])
        self.afficher_historique()

    def afficher_historique(self):
        """Historique de la boisson sélectionnée (ou de toutes)."""
        boisson_id = self.tableau.selection_id()
        succes, lignes = securise(self, stock.historique, boisson_id,
                                  None, None, 200)
        if not succes:
            return
        if boisson_id in self.boissons:
            self.titre_histo.configure(
                text=f"Historique — {self.boissons[boisson_id]['nom']}")
        else:
            self.titre_histo.configure(text="Historique des mouvements")
        self.historique.remplir([
            (None, (formater_date(m["date_mouvement"]), m["boisson_nom"],
                    m["type"], m["quantite"], m["motif"] or "",
                    m["operateur"] or ""), "")
            for m in lignes])

    def mouvement(self, entree):
        """Ouvre la saisie d'entrée / sortie pour la boisson sélectionnée."""
        boisson = self.boissons.get(self.tableau.selection_id())
        if boisson is None:
            messagebox.showinfo("Stock", "Sélectionnez d'abord une boisson "
                                "dans le tableau.", parent=self)
            return
        dialogue = DialogueMouvement(self, boisson, entree)
        self.wait_window(dialogue)
        if dialogue.resultat:
            self.rafraichir()
            self.notifier_changement()
