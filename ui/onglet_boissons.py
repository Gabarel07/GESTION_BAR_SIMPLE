"""Onglet Boissons : ajout, modification et suppression (manager+)."""
import tkinter as tk
from tkinter import messagebox, ttk

from modules import boissons
from ui.style import (Dialogue, OngletBase, Tableau, barre_outils, confirmer,
                      securise)
from utils import ErreurMetier, formater_montant


class FormulaireBoisson(Dialogue):
    """Formulaire d'ajout (boisson=None) ou de modification d'une boisson."""

    def __init__(self, parent, boisson=None):
        self.boisson = boisson
        super().__init__(parent, "Modifier la boisson" if boisson
                         else "Nouvelle boisson")

    def construire(self, corps):
        b = self.boisson or {}

        def texte(cle, defaut=""):
            valeur = b.get(cle)
            return defaut if valeur is None else valeur

        def nombre(cle):
            valeur = b.get(cle)
            return "" if valeur is None else f"{valeur:g}"

        self.nom = tk.StringVar(value=texte("nom"))
        self.categorie = tk.StringVar(value=texte("categorie"))
        self.fournisseur = tk.StringVar(value=texte("fournisseur"))
        self.nb_casiers = tk.StringVar(value=str(texte("nb_casiers", 0)))
        self.par_casier = tk.StringVar(
            value="" if not b else str(texte("bouteilles_par_casier", "")))
        self.prix_casier = tk.StringVar(value=nombre("prix_achat"))
        self.prix_vente = tk.StringVar(value=nombre("prix_vente"))

        premier = self.ajouter("Nom *", ttk.Entry(corps, textvariable=self.nom,
                                                  width=34))
        self.ajouter("Catégorie", ttk.Combobox(
            corps, textvariable=self.categorie, width=32,
            values=boissons.lister_categories()))
        self.ajouter("Fournisseur", ttk.Entry(
            corps, textvariable=self.fournisseur, width=34))
        self.ajouter("Nombre de casiers", ttk.Entry(
            corps, textvariable=self.nb_casiers, width=18))
        self.ajouter("Bouteilles par casier *", ttk.Entry(
            corps, textvariable=self.par_casier, width=18))
        self.ajouter("Prix d'achat du casier *", ttk.Entry(
            corps, textvariable=self.prix_casier, width=18))
        self.ajouter("Prix de vente (1 bouteille) *", ttk.Entry(
            corps, textvariable=self.prix_vente, width=18))

        cadre = ttk.LabelFrame(corps, text="Calculé automatiquement", padding=8)
        self.lbl_calcul = ttk.Label(cadre, style="Sous.TLabel", justify="left")
        self.lbl_calcul.pack(anchor="w")
        self.ajouter(None, cadre)
        self.lbl_alerte = ttk.Label(corps, style="Alerte.TLabel",
                                    wraplength=380)
        self.ajouter(None, self.lbl_alerte)

        for variable in (self.nb_casiers, self.par_casier, self.prix_casier,
                         self.prix_vente):
            variable.trace_add("write", self._maj_calculs)
        self._maj_calculs()
        if self.boisson:
            self.ajouter(None, ttk.Label(
                corps, style="Sous.TLabel", wraplength=380,
                text=f"Stock actuel : {self.boisson['quantite']} (non "
                     "modifié ici : utilisez l'onglet Entrée stock pour les "
                     "ajouts). Les nouveaux prix s'appliquent aux journées "
                     "à venir."))
        premier.focus_set()

    def _maj_calculs(self, *_):
        """Recalcule en direct ce qui découle de la saisie."""
        try:
            c = boissons.calculer_achat(
                self.nb_casiers.get(), self.par_casier.get(),
                self.prix_casier.get(), self.prix_vente.get())
        except ErreurMetier:
            self.lbl_calcul.configure(
                text="Prix d'achat unitaire : —\nQuantité initiale : —\n"
                     "Coût total d'achat : —\nBénéfice par bouteille : —")
            self.lbl_alerte.configure(text="")
            return
        lignes = [
            "Prix d'achat unitaire (1 bouteille) : "
            f"{formater_montant(c['prix_achat_unitaire'])}",
            f"Quantité initiale : {c['quantite_initiale']} bouteilles "
            f"({c['nb_casiers']} × {c['bouteilles_par_casier']})",
            f"Coût total d'achat : {formater_montant(c['cout_total'])}",
        ]
        alerte = ""
        if c["benefice_unitaire"] is None:
            lignes.append("Bénéfice par bouteille : —")
        else:
            lignes.append(
                "Bénéfice par bouteille : "
                f"{formater_montant(c['benefice_unitaire'])} "
                f"({c['marge']:.1f}".replace(".", ",") + " % du prix de vente)")
            if c["benefice_unitaire"] <= 0:
                alerte = ("⚠ Le prix de vente doit être supérieur au prix "
                          "d'achat unitaire.")
        lignes.append(f"Seuil d'alerte : {c['seuil']:g}")
        self.lbl_calcul.configure(text="\n".join(lignes))
        self.lbl_alerte.configure(text=alerte)

    def valider(self):
        saisie = (self.nom.get(), self.categorie.get(),
                  self.fournisseur.get(), self.nb_casiers.get(),
                  self.par_casier.get(), self.prix_casier.get(),
                  self.prix_vente.get())
        if self.boisson:
            boissons.modifier(self.boisson["id"], *saisie)
        else:
            boissons.ajouter(*saisie)
        self.resultat = True
        return True


class OngletBoissons(OngletBase):
    """Catalogue des boissons."""

    def __init__(self, parent):
        super().__init__(parent)
        self.boissons = {}

        ttk.Label(self, text="Gestion des boissons",
                  style="Titre.TLabel").pack(anchor="w", pady=(0, 8))

        outils = barre_outils(self)
        ttk.Button(outils, text="Ajouter", style="Principal.TButton",
                   command=self.ajouter).pack(side="left", padx=(0, 8))
        self.btn_modifier = ttk.Button(outils, text="Modifier",
                                       command=self.modifier)
        self.btn_modifier.pack(side="left", padx=(0, 8))
        self.btn_supprimer = ttk.Button(outils, text="Supprimer",
                                        style="Danger.TButton",
                                        command=self.supprimer)
        self.btn_supprimer.pack(side="left")

        self.recherche = tk.StringVar()
        self.recherche.trace_add("write", lambda *_: self.rafraichir())
        ttk.Entry(outils, textvariable=self.recherche, width=26).pack(
            side="right")
        ttk.Label(outils, text="Rechercher :").pack(side="right", padx=(0, 6))

        self.tableau = Tableau(self, (
            ("nom", "Boisson", 190, "w"),
            ("categorie", "Catégorie", 100, "w"),
            ("fournisseur", "Fournisseur", 120, "w"),
            ("casier", "Prix du casier", 110, "e"),
            ("par_casier", "Bout./casier", 90, "e"),
            ("achat_unitaire", "Prix unitaire", 105, "e"),
            ("vente", "Prix de vente", 105, "e"),
            ("benefice", "Bénéfice/bouteille", 130, "e"),
            ("quantite", "Stock actuel", 90, "e"),
            ("seuil", "Seuil", 70, "e"),
        ), hauteur=16)
        self.tableau.pack(fill="both", expand=True)
        self.tableau.lier_selection(self._maj_boutons)
        self.tableau.lier_double_clic(self.modifier)
        self._maj_boutons()

    def _maj_boutons(self):
        """Grise Modifier / Supprimer tant qu'aucune ligne n'est choisie."""
        etat = "!disabled" if self.tableau.selection_id() else "disabled"
        self.btn_modifier.state([etat])
        self.btn_supprimer.state([etat])

    def rafraichir(self):
        """Recharge le tableau (avec le filtre de recherche)."""
        succes, liste = securise(self, boissons.lister, self.recherche.get())
        if not succes:
            return
        self.boissons = {b["id"]: b for b in liste}
        self.tableau.remplir([
            (b["id"],
             (b["nom"], b["categorie"] or "", b["fournisseur"] or "",
              formater_montant(b["prix_achat"]), b["bouteilles_par_casier"],
              formater_montant(b["prix_achat_unitaire"]),
              formater_montant(b["prix_vente"]),
              formater_montant(b["prix_vente"] - b["prix_achat_unitaire"]),
              b["quantite"], f"{b['seuil_alerte']:g}"),
             "alerte" if b["quantite"] <= b["seuil_alerte"] else "")
            for b in liste])
        self._maj_boutons()

    def _terminer(self):
        self.rafraichir()
        self.notifier_changement()

    def ajouter(self):
        dialogue = FormulaireBoisson(self)
        self.wait_window(dialogue)
        if dialogue.resultat:
            self._terminer()

    def modifier(self):
        boisson = self.boissons.get(self.tableau.selection_id())
        if boisson is None:
            return
        dialogue = FormulaireBoisson(self, boisson)
        self.wait_window(dialogue)
        if dialogue.resultat:
            self._terminer()

    def supprimer(self):
        boisson = self.boissons.get(self.tableau.selection_id())
        if boisson is None:
            return
        if not confirmer(
                self, f"Supprimer la boisson « {boisson['nom']} » ?\n\n"
                "Elle disparaît des listes ; son historique et ses bénéfices passés sont conservés.",
                "Supprimer une boisson"):
            return
        succes, _ = securise(self, boissons.supprimer, boisson["id"])
        if succes:
            messagebox.showinfo("Boisson supprimée",
                                f"« {boisson['nom']} » a été retirée (archivée).",
                                parent=self)
            self._terminer()
