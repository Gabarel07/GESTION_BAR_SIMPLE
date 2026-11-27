"""Onglet Rapports : recettes, historiques, top 5, alertes, personnel."""
import tkinter as tk
from tkinter import ttk

import config
from auth import a_droit
from modules import boissons, rapports, journalier
from ui.style import SelecteurBoisson, Tableau, OngletBase, securise
from utils import (aujourd_hui_fr, date_fr_vers_iso, formater_date,
                   formater_montant)


class PanneauRapport(ttk.Frame):
    """Un rapport : ``charger`` (à définir) remplit ses widgets."""

    def __init__(self, parent):
        super().__init__(parent, padding=10)

    def rafraichir(self):
        """Recharge le rapport en affichant toute erreur."""
        securise(self, self.charger)

    def charger(self):
        raise NotImplementedError


class FiltreDates(ttk.Frame):
    """Deux champs « du / au » (JJ/MM/AAAA) et un bouton d'application."""

    def __init__(self, parent, commande):
        super().__init__(parent)
        self.debut, self.fin = tk.StringVar(), tk.StringVar()
        ttk.Label(self, text="Du").pack(side="left")
        ttk.Entry(self, textvariable=self.debut, width=12).pack(
            side="left", padx=(4, 10))
        ttk.Label(self, text="au").pack(side="left")
        ttk.Entry(self, textvariable=self.fin, width=12).pack(
            side="left", padx=(4, 10))
        ttk.Button(self, text="Filtrer", style="Principal.TButton",
                   command=commande).pack(side="left", padx=(0, 6))
        ttk.Button(self, text="Aujourd'hui", command=self._aujourdhui).pack(
            side="left", padx=(0, 6))
        ttk.Button(self, text="Effacer", command=self._effacer).pack(
            side="left")
        self._commande = commande

    def _aujourdhui(self):
        self.debut.set(aujourd_hui_fr())
        self.fin.set(aujourd_hui_fr())
        self._commande()

    def _effacer(self):
        self.debut.set("")
        self.fin.set("")
        self._commande()

    def periode(self):
        """Retourne (début, fin) au format ISO ; None si vide."""
        return (date_fr_vers_iso(self.debut.get(), "La date de début"),
                date_fr_vers_iso(self.fin.get(), "La date de fin"))


class PanneauRecettes(PanneauRapport):
    """Recettes journalières détaillées par boisson."""

    def __init__(self, parent):
        super().__init__(parent)
        self.dates = FiltreDates(self, self.rafraichir)
        self.dates.pack(anchor="w", pady=(0, 8))

        resume = ttk.Frame(self)
        resume.pack(fill="x", pady=(0, 8))
        resume.columnconfigure(1, weight=1)
        self.resume = {}
        for rang, (cle, libelle) in enumerate((
                ("ventes", "Ventes de la période"),
                ("cout", "Coût d'achat"),
                ("brut", "Bénéfice brut"),
                ("depenses", "Dépenses"),
                ("nettes", "Bénéfice net"))):
            ttk.Label(resume, text=libelle).grid(row=rang, column=0,
                                                 sticky="w", pady=2)
            etiquette = ttk.Label(resume, style="Titre.TLabel" if rang == 4
                                  else "TLabel")
            etiquette.grid(row=rang, column=1, sticky="w", padx=16)
            self.resume[cle] = etiquette

        self.tableau = Tableau(self, (
            ("boisson", "Boisson", 220, "w"),
            ("prix", "Prix unitaire", 120, "e"),
            ("entrees", "Entrées", 90, "e"),
            ("vendue", "Vendue", 90, "e"),
            ("montant", "Montant vendu", 140, "e"),
            ("cout", "Coût d'achat", 140, "e"),
            ("brut", "Bénéfice brut", 140, "e"),
            ("reste", "Stock restant", 110, "e"),
        ), hauteur=14)
        self.tableau.pack(fill="both", expand=True)

    def charger(self):
        debut, fin = self.dates.periode()
        jour = debut or fin
        if debut or fin:
            d = journalier.rapport_periode(debut, fin)
        else:
            d = journalier.rapport()
        self.resume["ventes"].configure(
            text=f"{d['nb_vendus']} boisson(s) vendue(s) — "
                 f"{formater_montant(d['total_recette'])}")
        self.resume["cout"].configure(text=formater_montant(d["total_cout"]))
        self.resume["brut"].configure(text=formater_montant(d["benefice_brut"]))
        self.resume["depenses"].configure(text=formater_montant(d["total_depenses"]))
        self.resume["nettes"].configure(text=formater_montant(d["benefice_net"]))
        self.tableau.remplir([
            (None, (ligne["nom"], formater_montant(ligne["prix_vente"]),
                    ligne["entrees"], ligne["quantite_vendue"],
                    formater_montant(ligne["recette"]),
                    formater_montant(ligne["cout_achat"]),
                    formater_montant(ligne["benefice_brut"]),
                    "—" if ligne["stock_restant"] is None else ligne["stock_restant"]),
             "alerte" if ligne["benefice_brut"] < 0 else "")
            for ligne in d["lignes"]])


class PanneauMouvements(PanneauRapport):
    """Historique des mouvements, filtrable par boisson et par date."""

    def __init__(self, parent):
        super().__init__(parent)
        filtres = ttk.Frame(self)
        filtres.pack(fill="x", pady=(0, 8))
        self.selecteur = SelecteurBoisson(filtres, avec_toutes=True, width=28)
        self.selecteur.pack(side="left", padx=(0, 12))
        self.dates = FiltreDates(filtres, self.rafraichir)
        self.dates.pack(side="left")
        self.tableau = Tableau(self, (
            ("date", "Date", 130, "w"),
            ("boisson", "Boisson", 200, "w"),
            ("type", "Type", 130, "w"),
            ("quantite", "Qté", 70, "e"),
            ("motif", "Motif", 220, "w"),
            ("operateur", "Opérateur", 110, "w"),
        ), hauteur=14)
        self.tableau.pack(fill="both", expand=True)

    def charger(self):
        self.selecteur.charger(boissons.lister())
        debut, fin = self.dates.periode()
        lignes = rapports.historique_mouvements(
            self.selecteur.boisson_id(), debut, fin)
        self.tableau.remplir([
            (None, (formater_date(m["date_mouvement"]), m["boisson_nom"],
                    m["type"], m["quantite"], m["motif"] or "",
                    m["operateur"] or ""), "")
            for m in lignes])


class PanneauEchanges(PanneauRapport):
    """Historique des échanges de boissons."""

    def __init__(self, parent):
        super().__init__(parent)
        self.dates = FiltreDates(self, self.rafraichir)
        self.dates.pack(anchor="w", pady=(0, 8))
        self.tableau = Tableau(self, (
            ("date", "Date", 130, "w"),
            ("rendue", "Boisson rendue", 170, "w"),
            ("prise", "Boisson prise", 170, "w"),
            ("quantite", "Qté", 60, "e"),
            ("difference", "Différence", 120, "e"),
            ("operateur", "Opérateur", 110, "w"),
        ), hauteur=14)
        self.tableau.pack(fill="both", expand=True)

    def charger(self):
        debut, fin = self.dates.periode()
        lignes = rapports.historique_echanges(debut, fin)
        self.tableau.remplir([
            (None, (formater_date(e["date_echange"]), e["nom_rendue"],
                    e["nom_prise"], e["quantite"],
                    formater_montant(e["difference"]), e["operateur"] or ""),
             "")
            for e in lignes])


class PanneauTop(PanneauRapport):
    """Les 5 boissons les plus vendues."""

    def __init__(self, parent):
        super().__init__(parent)
        self.tableau = Tableau(self, (
            ("rang", "Rang", 60, "center"),
            ("boisson", "Boisson", 260, "w"),
            ("quantite", "Quantité vendue", 130, "e"),
            ("total", "Chiffre d'affaires", 150, "e"),
        ), hauteur=6)
        self.tableau.pack(fill="both", expand=True)

    def charger(self):
        self.tableau.remplir([
            (None, (rang, ligne["boisson_nom"], ligne["quantite"],
                    formater_montant(ligne["total"])), "")
            for rang, ligne in enumerate(rapports.top_boissons(5), start=1)])


class PanneauAlertes(PanneauRapport):
    """Boissons dont le stock est sous le seuil d'alerte."""

    def __init__(self, parent):
        super().__init__(parent)
        self.message = ttk.Label(self, style="Succes.TLabel")
        self.message.pack(anchor="w", pady=(0, 8))
        self.tableau = Tableau(self, (
            ("nom", "Boisson", 240, "w"),
            ("categorie", "Catégorie", 140, "w"),
            ("quantite", "Quantité", 90, "e"),
            ("seuil", "Seuil d'alerte", 110, "e"),
        ), hauteur=12)
        self.tableau.pack(fill="both", expand=True)

    def charger(self):
        lignes = rapports.boissons_en_alerte()
        self.message.configure(
            text="" if lignes else "Aucune boisson sous le seuil d'alerte.")
        self.tableau.remplir([
            (None, (b["nom"], b["categorie"] or "", b["quantite"],
                    f"{b['seuil_alerte']:g}"), "alerte")
            for b in lignes])


class PanneauPersonnel(PanneauRapport):
    """Liste du personnel actif ou inactif."""

    def __init__(self, parent):
        super().__init__(parent)
        self.statut = tk.StringVar(value=config.STATUT_ACTIF)
        choix = ttk.Frame(self)
        choix.pack(anchor="w", pady=(0, 8))
        for libelle, valeur in (("Personnel actif", config.STATUT_ACTIF),
                                ("Personnel inactif", config.STATUT_INACTIF)):
            ttk.Radiobutton(choix, text=libelle, value=valeur,
                            variable=self.statut,
                            command=self.rafraichir).pack(side="left",
                                                          padx=(0, 16))
        self.tableau = Tableau(self, (
            ("nom", "Nom", 150, "w"),
            ("prenom", "Prénom", 120, "w"),
            ("role", "Rôle", 90, "w"),
            ("embauche", "Embauché le", 100, "center"),
            ("fin", "Fin le", 100, "center"),
            ("motif", "Motif", 110, "w"),
        ), hauteur=12)
        self.tableau.pack(fill="both", expand=True)

    def charger(self):
        lignes = rapports.personnel_par_statut(self.statut.get())
        self.tableau.remplir([
            (None, (p["nom"], p["prenom"], p["role"],
                    formater_date(p["date_embauche"]),
                    formater_date(p["date_fin"]), p["motif_fin"] or ""), "")
            for p in lignes])


class PanneauHistoriqueJournalier(PanneauRapport):
    """Historique des recettes calculées jour après jour."""

    def __init__(self, parent):
        super().__init__(parent)
        self.tableau = Tableau(self, (
            ("date", "Date", 140, "w"),
            ("quantite", "Quantité vendue", 140, "e"),
            ("recette", "Recette", 150, "e"),
            ("cout", "Coût d'achat", 150, "e"),
            ("brut", "Bénéfice brut", 150, "e"),
            ("depenses", "Dépenses", 140, "e"),
            ("net", "Bénéfice net", 150, "e"),
        ), hauteur=14)
        self.tableau.pack(fill="both", expand=True)

    def charger(self):
        lignes = journalier.historique()
        self.tableau.remplir([
            (None, (
                formater_date(ligne["date_jour"]),
                ligne["quantite_vendue"],
                formater_montant(ligne["total_recette"]),
                formater_montant(ligne["total_cout"]),
                formater_montant(ligne["benefice_brut"]),
                formater_montant(ligne["total_depenses"]),
                formater_montant(ligne["benefice_net"]),
            ), "")
            for ligne in lignes
        ])


class OngletRapports(OngletBase):
    """Sous-onglets de rapports (le rapport du personnel est réservé aux
    gestionnaires)."""

    def __init__(self, parent):
        super().__init__(parent)
        ttk.Label(self, text="Rapports", style="Titre.TLabel").pack(
            anchor="w", pady=(0, 8))
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)
        for permission, titre, classe in (
                ("rapports", "Recettes du jour", PanneauRecettes),
                ("rapports", "Mouvements de stock", PanneauMouvements),
                ("rapports", "Top 5 ventes", PanneauTop),
                ("rapports", "Boissons en alerte", PanneauAlertes),
                ("rapports", "Historique des recettes", PanneauHistoriqueJournalier)):
            if a_droit(permission):
                self.notebook.add(classe(self.notebook), text=titre)
        self.notebook.bind("<<NotebookTabChanged>>",
                           lambda _e: self._charger_panneau())

    def _charger_panneau(self):
        selection = self.notebook.select()
        if selection:
            self.nametowidget(selection).rafraichir()

    def rafraichir(self):
        """Recharge le rapport actuellement affiché."""
        self._charger_panneau()
