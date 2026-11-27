"""Onglet dédié à la saisie et au suivi des dépenses."""
import tkinter as tk
from tkinter import messagebox, ttk

from modules import depenses
from ui.style import (Dialogue, OngletBase, Tableau, barre_outils,
                      confirmer, securise)
from utils import (aujourd_hui_fr, date_fr_vers_iso, formater_date,
                  formater_montant)


class DialogueDepense(Dialogue):
    def __init__(self, parent):
        super().__init__(parent, "Nouvelle dépense")

    def construire(self, corps):
        self.libelle = tk.StringVar()
        self.categorie = tk.StringVar()
        self.montant = tk.StringVar()
        self.date = tk.StringVar(value=aujourd_hui_fr())
        self.note = tk.StringVar()
        champ = self.ajouter("Libellé", ttk.Entry(corps, textvariable=self.libelle, width=34))
        self.ajouter("Catégorie", ttk.Entry(corps, textvariable=self.categorie, width=34))
        self.ajouter("Montant", ttk.Entry(corps, textvariable=self.montant, width=34))
        self.ajouter("Date (JJ/MM/AAAA)", ttk.Entry(corps, textvariable=self.date, width=34))
        self.ajouter("Note", ttk.Entry(corps, textvariable=self.note, width=34))
        champ.focus_set()

    def valider(self):
        date_iso = date_fr_vers_iso(self.date.get(), "La date", obligatoire=True)
        depenses.ajouter(self.libelle.get(), self.categorie.get(),
                         self.montant.get(), date_iso + " 12:00:00",
                         self.note.get())
        self.resultat = True
        return True


class OngletDepenses(OngletBase):
    """Tableau des dépenses et total filtrable par date."""

    def __init__(self, parent):
        super().__init__(parent)
        ttk.Label(self, text="Dépenses", style="Titre.TLabel").pack(
            anchor="w", pady=(0, 8))

        outils = barre_outils(self)
        ttk.Button(outils, text="Ajouter une dépense",
                   style="Principal.TButton",
                   command=self.ajouter).pack(side="left", padx=(0, 8))
        ttk.Button(outils, text="Supprimer",
                   command=self.supprimer).pack(side="left", padx=(0, 8))

        filtres = ttk.Frame(self)
        filtres.pack(fill="x", pady=(0, 8))
        ttk.Label(filtres, text="Du").pack(side="left")
        self.debut = tk.StringVar()
        ttk.Entry(filtres, textvariable=self.debut, width=12).pack(
            side="left", padx=(4, 10))
        ttk.Label(filtres, text="au").pack(side="left")
        self.fin = tk.StringVar()
        ttk.Entry(filtres, textvariable=self.fin, width=12).pack(
            side="left", padx=(4, 10))
        ttk.Button(filtres, text="Filtrer", style="Principal.TButton",
                   command=self.rafraichir).pack(side="left", padx=(0, 6))
        ttk.Button(filtres, text="Aujourd'hui", command=self.aujourdhui).pack(side="left")

        self.total = ttk.Label(self, style="Alerte.TLabel")
        self.total.pack(anchor="e", pady=(0, 8))

        self.tableau = Tableau(self, (
            ("date", "Date", 140, "w"),
            ("libelle", "Libellé", 220, "w"),
            ("categorie", "Catégorie", 140, "w"),
            ("montant", "Montant", 120, "e"),
            ("note", "Note", 220, "w"),
            ("operateur", "Saisi par", 120, "w"),
        ), hauteur=16)
        self.tableau.pack(fill="both", expand=True)

    def periode(self):
        return (date_fr_vers_iso(self.debut.get(), "La date de début"),
                date_fr_vers_iso(self.fin.get(), "La date de fin"))

    def aujourdhui(self):
        jour = aujourd_hui_fr()
        self.debut.set(jour)
        self.fin.set(jour)
        self.rafraichir()

    def rafraichir(self):
        succes, periode = securise(self, self.periode)
        if not succes:
            return
        debut, fin = periode
        succes, lignes = securise(self, depenses.lister, debut, fin)
        if not succes:
            return
        self.tableau.remplir([
            (ligne["id"], (formater_date(ligne["date_depense"]),
                           ligne["libelle"], ligne["categorie"] or "",
                           formater_montant(ligne["montant"]),
                           ligne["note"] or "", ligne["operateur"] or ""), "")
            for ligne in lignes])
        succes, total = securise(self, depenses.total, debut, fin)
        if succes:
            self.total.configure(text="Total des dépenses : " + formater_montant(total))

    def ajouter(self):
        dialogue = DialogueDepense(self)
        self.wait_window(dialogue)
        if dialogue.resultat:
            self.rafraichir()

    def supprimer(self):
        depense_id = self.tableau.selection_id()
        if depense_id is None:
            messagebox.showinfo("Dépenses", "Sélectionnez une dépense.", parent=self)
            return
        if confirmer(self, "Voulez-vous supprimer cette dépense ?", "Suppression"):
            succes, _ = securise(self, depenses.supprimer, depense_id)
            if succes:
                self.rafraichir()
