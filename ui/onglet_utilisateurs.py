"""Onglet Utilisateurs : comptes de connexion (superadmin uniquement)."""
import tkinter as tk
from tkinter import messagebox, ttk

import config
from auth import Session
from modules import utilisateurs
from ui.style import (Dialogue, OngletBase, Tableau, barre_outils, confirmer,
                      securise)
from utils import ErreurMetier, formater_date


def _champ_mot_de_passe(dialogue, libelle, variable):
    """Champ de saisie masqué."""
    return dialogue.ajouter(libelle, ttk.Entry(
        dialogue.corps, textvariable=variable, show="•", width=28))


class FormulaireUtilisateur(Dialogue):
    """Création d'un compte de connexion."""

    def __init__(self, parent):
        super().__init__(parent, "Nouvel utilisateur")

    def construire(self, corps):
        self.nom = tk.StringVar()
        self.mot_de_passe = tk.StringVar()
        self.confirmation = tk.StringVar()
        self.role = tk.StringVar(value=config.ROLE_CAISSIER)
        premier = self.ajouter("Nom d'utilisateur *", ttk.Entry(
            corps, textvariable=self.nom, width=28))
        _champ_mot_de_passe(self, "Mot de passe *", self.mot_de_passe)
        _champ_mot_de_passe(self, "Confirmation *", self.confirmation)
        self.ajouter("Rôle *", ttk.Combobox(
            corps, textvariable=self.role, state="readonly", width=18,
            values=config.ROLES_UTILISATEUR))
        premier.focus_set()

    def valider(self):
        if self.mot_de_passe.get() != self.confirmation.get():
            raise ErreurMetier("Les deux mots de passe ne sont pas "
                               "identiques.")
        utilisateurs.ajouter(self.nom.get(), self.mot_de_passe.get(),
                             self.role.get())
        self.resultat = True
        return True


class DialogueMotDePasse(Dialogue):
    """Définition d'un nouveau mot de passe."""

    def __init__(self, parent, nom):
        self.nom_compte = nom
        super().__init__(parent, "Changer le mot de passe")

    def construire(self, corps):
        self.mot_de_passe = tk.StringVar()
        self.confirmation = tk.StringVar()
        self.ajouter(None, ttk.Label(
            corps, text=f"Nouveau mot de passe pour « {self.nom_compte} »"))
        premier = _champ_mot_de_passe(self, "Mot de passe *",
                                      self.mot_de_passe)
        _champ_mot_de_passe(self, "Confirmation *", self.confirmation)
        premier.focus_set()

    def valider(self):
        if self.mot_de_passe.get() != self.confirmation.get():
            raise ErreurMetier("Les deux mots de passe ne sont pas "
                               "identiques.")
        self.resultat = self.mot_de_passe.get()
        return True


class OngletUtilisateurs(OngletBase):
    """Liste des comptes et actions sur le compte sélectionné."""

    def __init__(self, parent):
        super().__init__(parent)
        self.comptes = {}

        ttk.Label(self, text="Comptes utilisateurs",
                  style="Titre.TLabel").pack(anchor="w", pady=(0, 8))

        outils = barre_outils(self)
        ttk.Button(outils, text="Ajouter", style="Principal.TButton",
                   command=self.ajouter).pack(side="left", padx=(0, 8))
        self.btn_bascule = ttk.Button(outils, text="Activer / Désactiver",
                                      command=self.basculer)
        self.btn_bascule.pack(side="left", padx=(0, 8))
        self.btn_mdp = ttk.Button(outils, text="Changer le mot de passe",
                                  command=self.changer_mot_de_passe)
        self.btn_mdp.pack(side="left", padx=(0, 8))
        self.btn_supprimer = ttk.Button(outils, text="Supprimer",
                                        style="Danger.TButton",
                                        command=self.supprimer)
        self.btn_supprimer.pack(side="left")

        self.tableau = Tableau(self, (
            ("nom", "Nom d'utilisateur", 220, "w"),
            ("role", "Rôle", 120, "w"),
            ("etat", "État", 110, "center"),
            ("creation", "Créé le", 140, "center"),
        ), hauteur=16)
        self.tableau.pack(fill="both", expand=True)
        self.tableau.lier_selection(self._maj_boutons)
        self._maj_boutons()

    def _maj_boutons(self):
        compte = self.comptes.get(self.tableau.selection_id())
        etat = "!disabled" if compte else "disabled"
        for bouton in (self.btn_bascule, self.btn_mdp, self.btn_supprimer):
            bouton.state([etat])
        if compte:
            self.btn_bascule.configure(
                text="Désactiver" if compte["actif"] else "Activer")
        else:
            self.btn_bascule.configure(text="Activer / Désactiver")

    def rafraichir(self):
        """Recharge la liste des comptes."""
        succes, liste = securise(self, utilisateurs.lister)
        if not succes:
            return
        self.comptes = {c["id"]: c for c in liste}
        self.tableau.remplir([
            (c["id"],
             (c["nom_utilisateur"] + (" (vous)" if c["id"] == Session.id()
                                      else ""),
              c["role"], "Actif" if c["actif"] else "Désactivé",
              formater_date(c["date_creation"])),
             "" if c["actif"] else "inactif")
            for c in liste])
        self._maj_boutons()

    def _compte(self):
        return self.comptes.get(self.tableau.selection_id())

    def ajouter(self):
        dialogue = FormulaireUtilisateur(self)
        self.wait_window(dialogue)
        if dialogue.resultat:
            self.rafraichir()

    def basculer(self):
        compte = self._compte()
        if compte is None:
            return
        succes, _ = securise(self, utilisateurs.basculer_actif, compte["id"])
        if succes:
            self.rafraichir()

    def changer_mot_de_passe(self):
        compte = self._compte()
        if compte is None:
            return
        dialogue = DialogueMotDePasse(self, compte["nom_utilisateur"])
        self.wait_window(dialogue)
        if dialogue.resultat is None:
            return
        succes, _ = securise(self, utilisateurs.changer_mot_de_passe,
                             compte["id"], dialogue.resultat)
        if succes:
            messagebox.showinfo("Mot de passe modifié",
                                "Le mot de passe a été changé.", parent=self)

    def supprimer(self):
        compte = self._compte()
        if compte is None:
            return
        if not confirmer(self, f"Supprimer le compte "
                         f"« {compte['nom_utilisateur']} » ?\n\n"
                         "Cette action est irréversible.",
                         "Supprimer un compte"):
            return
        succes, _ = securise(self, utilisateurs.supprimer, compte["id"])
        if succes:
            self.rafraichir()
