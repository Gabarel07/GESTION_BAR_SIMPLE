"""Onglet Impression : rapports PDF du jour et de la semaine."""
import tkinter as tk
from tkinter import ttk

import config
from modules import impression
from ui.style import OngletBase, securise
from utils import (ErreurMetier, aujourd_hui_fr, date_fr_vers_iso,
                   formater_date)


class OngletImpression(OngletBase):
    def __init__(self, parent):
        super().__init__(parent)
        ttk.Label(self, text="Impression des rapports (PDF)",
                  style="Titre.TLabel").pack(anchor="w", pady=(0, 8))

        cadre = ttk.LabelFrame(self, text="Choisir la date", padding=12)
        cadre.pack(fill="x", pady=(0, 10))
        ttk.Label(cadre, text="Date").grid(row=0, column=0, sticky="w")
        self.date = tk.StringVar(value=aujourd_hui_fr())
        ttk.Entry(cadre, textvariable=self.date, width=14).grid(
            row=0, column=1, sticky="w", padx=10)
        self.date.trace_add("write", lambda *_: self._maj_semaine())
        self.lbl_semaine = ttk.Label(cadre, style="Sous.TLabel")
        self.lbl_semaine.grid(row=1, column=0, columnspan=2, sticky="w",
                              pady=(8, 0))

        boutons = ttk.Frame(self)
        boutons.pack(fill="x", pady=(0, 10))
        ttk.Button(boutons, text="Rapport du jour (PDF)",
                   style="Principal.TButton",
                   command=self.creer_journalier).pack(side="left", padx=(0, 10))
        ttk.Button(boutons, text="Rapport de la semaine (PDF)",
                   style="Principal.TButton",
                   command=self.creer_hebdomadaire).pack(side="left", padx=(0, 10))
        ttk.Button(boutons, text="Ouvrir le dossier des rapports",
                   command=self.ouvrir_dossier).pack(side="left")

        self.ouvrir_apres = tk.BooleanVar(value=True)
        ttk.Checkbutton(self, text="Ouvrir le PDF après sa création (pour "
                                   "l'imprimer ou le partager)",
                        variable=self.ouvrir_apres).pack(anchor="w")
        self.resultat = ttk.Label(self, style="Sous.TLabel", wraplength=800)
        self.resultat.pack(anchor="w", pady=(12, 0))
        ttk.Label(self, style="Sous.TLabel", wraplength=800, text=(
            "Les rapports sont enregistrés dans le dossier « rapports » à "
            "côté de l'application. Un rapport recréé pour la même date "
            "remplace le précédent.")).pack(anchor="w", pady=(6, 0))
        self._maj_semaine()

    def _date_iso(self):
        succes, date_iso = securise(self, date_fr_vers_iso, self.date.get(),
                                    "La date", True)
        return date_iso if succes else None

    def _maj_semaine(self):
        try:
            lundi, dimanche = impression.semaine_de(
                date_fr_vers_iso(self.date.get(), "La date", True))
            self.lbl_semaine.configure(
                text=f"Semaine du lundi {formater_date(lundi)} au dimanche "
                     f"{formater_date(dimanche)}")
        except ErreurMetier:
            self.lbl_semaine.configure(text="")

    def _creer(self, fonction):
        date_jour = self._date_iso()
        if date_jour is None:
            return
        succes, chemin = securise(self, fonction, date_jour)
        if not succes:
            return
        self.resultat.configure(text=f"PDF enregistré : {chemin}")
        if self.ouvrir_apres.get():
            securise(self, impression.ouvrir, chemin)

    def creer_journalier(self):
        self._creer(impression.rapport_journalier)

    def creer_hebdomadaire(self):
        self._creer(impression.rapport_hebdomadaire)

    def ouvrir_dossier(self):
        config.DOSSIER_RAPPORTS.mkdir(parents=True, exist_ok=True)
        securise(self, impression.ouvrir, config.DOSSIER_RAPPORTS)
