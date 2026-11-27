"""Onglet Personnel : employés (ajout, modification, désactivation,
réintégration, suppression définitive)."""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import config
from auth import Session
from modules import personnel, utilisateurs
from ui.style import (Dialogue, OngletBase, Tableau, barre_outils, confirmer,
                      securise)
from utils import (ErreurMetier, aujourd_hui_fr, date_fr_vers_iso,
                   formater_date, formater_montant)

FILTRES_STATUT = (
    ("Actifs et inactifs", ""),
    ("Actifs", config.STATUT_ACTIF),
    ("Inactifs", config.STATUT_INACTIF),
    ("Supprimés", config.STATUT_SUPPRIME),
)
TOUS_LES_ROLES = "Tous les rôles"


class FormulairePersonnel(Dialogue):
    """Ajout (fiche=None) ou modification d'un employé, avec création
    facultative d'un compte de connexion."""

    def __init__(self, parent, fiche=None):
        self.fiche = fiche
        super().__init__(parent, "Modifier l'employé" if fiche
                         else "Nouvel employé")

    def construire(self, corps):
        f = self.fiche or {}
        roles = list(personnel.roles_assignables())
        if f.get("role") and f["role"] not in roles:
            roles.append(f["role"])
        salaire = f.get("salaire")
        self.v = {
            "nom": tk.StringVar(value=f.get("nom", "")),
            "prenom": tk.StringVar(value=f.get("prenom", "")),
            "telephone": tk.StringVar(value=f.get("telephone") or ""),
            "adresse": tk.StringVar(value=f.get("adresse") or ""),
            "role": tk.StringVar(value=f.get("role", roles[-1])),
            "date_embauche": tk.StringVar(
                value=formater_date(f["date_embauche"]) if f
                else aujourd_hui_fr()),
            "salaire": tk.StringVar(
                value="" if salaire is None else f"{salaire:g}"),
            "photo": tk.StringVar(value=f.get("photo") or ""),
        }
        premier = self.ajouter("Nom *", ttk.Entry(
            corps, textvariable=self.v["nom"], width=34))
        self.ajouter("Prénom *", ttk.Entry(
            corps, textvariable=self.v["prenom"], width=34))
        self.ajouter("Téléphone", ttk.Entry(
            corps, textvariable=self.v["telephone"], width=34))
        self.ajouter("Adresse", ttk.Entry(
            corps, textvariable=self.v["adresse"], width=34))
        self.ajouter("Rôle *", ttk.Combobox(
            corps, textvariable=self.v["role"], values=roles,
            state="readonly", width=20))
        self.ajouter("Date d'embauche *", ttk.Entry(
            corps, textvariable=self.v["date_embauche"], width=16))
        self.ajouter(f"Salaire ({config.DEVISE})", ttk.Entry(
            corps, textvariable=self.v["salaire"], width=16))

        cadre_photo = ttk.Frame(corps)
        cadre_photo.columnconfigure(0, weight=1)
        ttk.Entry(cadre_photo, textvariable=self.v["photo"]).grid(
            row=0, column=0, sticky="ew")
        ttk.Button(cadre_photo, text="Parcourir…",
                   command=self._choisir_photo).grid(row=0, column=1,
                                                     padx=(6, 0))
        self.ajouter("Photo (facultatif)", cadre_photo)

        self._construire_compte(corps)
        premier.focus_set()

    def _construire_compte(self, corps):
        """Zone « compte de connexion »."""
        self.creer_compte = tk.BooleanVar(value=False)
        self.nom_utilisateur = tk.StringVar()
        self.mot_de_passe = tk.StringVar()
        self.confirmation = tk.StringVar()

        if self.fiche and self.fiche.get("utilisateur_id"):
            self.ajouter(None, ttk.Label(
                corps, style="Sous.TLabel",
                text=f"Compte de connexion : {self.fiche.get('compte')}"))
            self.cadre_compte = None
            return
        self.ajouter(None, ttk.Checkbutton(
            corps, text="Créer un compte de connexion",
            variable=self.creer_compte, command=self._basculer_compte))
        self.cadre_compte = ttk.LabelFrame(corps, text="Compte", padding=10)
        self.cadre_compte.columnconfigure(1, weight=1)
        lignes = (("Nom d'utilisateur", self.nom_utilisateur, ""),
                  ("Mot de passe", self.mot_de_passe, "•"),
                  ("Confirmation", self.confirmation, "•"))
        for rang, (libelle, variable, masque) in enumerate(lignes):
            ttk.Label(self.cadre_compte, text=libelle).grid(
                row=rang, column=0, sticky="w", padx=(0, 10), pady=3)
            ttk.Entry(self.cadre_compte, textvariable=variable, show=masque,
                      width=26).grid(row=rang, column=1, sticky="ew", pady=3)
        self.ajouter(None, self.cadre_compte)
        # Masquée tant que la case n'est pas cochée
        self.cadre_compte.grid_remove()

    def _basculer_compte(self):
        """Affiche / masque la zone de compte ; propose un identifiant."""
        if self.creer_compte.get():
            if not self.nom_utilisateur.get():
                self.nom_utilisateur.set(utilisateurs.generer_nom_utilisateur(
                    self.v["prenom"].get(), self.v["nom"].get()))
            self.cadre_compte.grid()
        else:
            self.cadre_compte.grid_remove()
        self.update_idletasks()

    def _choisir_photo(self):
        chemin = filedialog.askopenfilename(
            parent=self, title="Choisir une photo",
            filetypes=(("Images", "*.png *.jpg *.jpeg *.gif *.bmp"),
                       ("Tous les fichiers", "*.*")))
        if chemin:
            self.v["photo"].set(chemin)

    def valider(self):
        donnees = {cle: variable.get() for cle, variable in self.v.items()}
        creer = self.creer_compte.get()
        if creer and self.mot_de_passe.get() != self.confirmation.get():
            raise ErreurMetier("Les deux mots de passe ne sont pas "
                               "identiques.")
        arguments = (donnees, creer, self.nom_utilisateur.get(),
                     self.mot_de_passe.get())
        if self.fiche:
            personnel.modifier(self.fiche["id"], *arguments)
        else:
            personnel.ajouter(*arguments)
        if creer:
            messagebox.showinfo(
                "Compte créé",
                f"Le compte « {self.nom_utilisateur.get().strip()} » a été "
                "créé : l'employé peut maintenant se connecter.", parent=self)
        self.resultat = True
        return True


class DialogueMotif(Dialogue):
    """Demande le motif et la date de fin (désactivation / suppression).

    ``resultat`` = (motif, date de fin au format JJ/MM/AAAA).
    """

    def __init__(self, parent, titre, message):
        self.message = message
        super().__init__(parent, titre)

    def construire(self, corps):
        self.motif = tk.StringVar()
        self.date_fin = tk.StringVar(value=aujourd_hui_fr())
        self.ajouter(None, ttk.Label(corps, text=self.message,
                                     wraplength=340))
        self.ajouter("Motif *", ttk.Combobox(
            corps, textvariable=self.motif, values=config.MOTIFS_FIN,
            state="readonly", width=22))
        self.ajouter("Date de fin *", ttk.Entry(
            corps, textvariable=self.date_fin, width=16))

    def valider(self):
        if not self.motif.get():
            raise ErreurMetier("Veuillez choisir un motif : "
                               + ", ".join(config.MOTIFS_FIN) + ".")
        date_fr_vers_iso(self.date_fin.get(), "La date de fin",
                         obligatoire=True)
        self.resultat = (self.motif.get(), self.date_fin.get())
        return True


class OngletPersonnel(OngletBase):
    """Liste des employés et actions sur l'employé sélectionné."""

    def __init__(self, parent):
        super().__init__(parent)
        self.fiches = {}

        ttk.Label(self, text="Gestion du personnel",
                  style="Titre.TLabel").pack(anchor="w", pady=(0, 8))

        outils = barre_outils(self)
        ttk.Button(outils, text="Ajouter un employé",
                   style="Principal.TButton",
                   command=self.ajouter).pack(side="left", padx=(0, 8))
        self.boutons = {}
        for cle, texte, commande, style in (
                ("modifier", "Modifier", self.modifier, "TButton"),
                ("desactiver", "Désactiver", self.desactiver, "TButton"),
                ("reintegrer", "Réintégrer", self.reintegrer, "TButton"),
                ("supprimer", "Supprimer définitivement", self.supprimer,
                 "Danger.TButton")):
            bouton = ttk.Button(outils, text=texte, command=commande,
                                style=style)
            bouton.pack(side="left", padx=(0, 8))
            self.boutons[cle] = bouton

        filtres = barre_outils(self)
        ttk.Label(filtres, text="Recherche :").pack(side="left")
        self.recherche = tk.StringVar()
        ttk.Entry(filtres, textvariable=self.recherche, width=24).pack(
            side="left", padx=(6, 16))
        ttk.Label(filtres, text="Rôle :").pack(side="left")
        self.role = ttk.Combobox(
            filtres, state="readonly", width=16,
            values=(TOUS_LES_ROLES,) + tuple(config.ROLES_PERSONNEL))
        self.role.current(0)
        self.role.pack(side="left", padx=(6, 16))
        ttk.Label(filtres, text="Statut :").pack(side="left")
        self.statut = ttk.Combobox(
            filtres, state="readonly", width=18,
            values=[libelle for libelle, _ in FILTRES_STATUT])
        self.statut.current(0)
        self.statut.pack(side="left", padx=(6, 0))
        self.recherche.trace_add("write", lambda *_: self.rafraichir())
        self.role.bind("<<ComboboxSelected>>", lambda _e: self.rafraichir())
        self.statut.bind("<<ComboboxSelected>>", lambda _e: self.rafraichir())

        self.tableau = Tableau(self, (
            ("nom", "Nom", 130, "w"),
            ("prenom", "Prénom", 110, "w"),
            ("telephone", "Téléphone", 110, "w"),
            ("role", "Rôle", 80, "w"),
            ("embauche", "Embauché le", 90, "center"),
            ("salaire", "Salaire", 100, "e"),
            ("statut", "Statut", 70, "center"),
            ("fin", "Fin le", 90, "center"),
            ("motif", "Motif", 100, "w"),
            ("compte", "Compte", 100, "w"),
        ), hauteur=16)
        self.tableau.pack(fill="both", expand=True)
        self.tableau.lier_selection(self._maj_boutons)
        self.tableau.lier_double_clic(self.modifier)

        # Menu clic droit : mêmes actions que les boutons
        self.menu = tk.Menu(self, tearoff=False)
        for cle, texte in (("modifier", "Modifier"),
                           ("desactiver", "Désactiver"),
                           ("reintegrer", "Réintégrer"),
                           ("supprimer", "Supprimer définitivement")):
            self.menu.add_command(label=texte,
                                  command=lambda c=cle: self._lancer(c))
        self.tableau.arbre.bind("<Button-3>", self._menu_contextuel)
        self._maj_boutons()

    # -- état des boutons --------------------------------------------------
    def _fiche_selectionnee(self):
        return self.fiches.get(self.tableau.selection_id())

    def _actions_possibles(self, fiche):
        """Actions autorisées pour la fiche (statut, rôle et droits)."""
        if fiche is None or fiche["statut"] == config.STATUT_SUPPRIME:
            return set()
        if not personnel.peut_gerer(fiche["role"]):
            return set()
        soi_meme = (fiche["utilisateur_id"] is not None
                    and fiche["utilisateur_id"] == Session.id())
        actions = {"modifier"}
        if fiche["statut"] == config.STATUT_ACTIF and not soi_meme:
            actions.add("desactiver")
        if fiche["statut"] == config.STATUT_INACTIF:
            actions.add("reintegrer")
        if not soi_meme:
            actions.add("supprimer")
        return actions

    def _maj_boutons(self):
        """Grise les boutons qui ne s'appliquent pas à la ligne choisie."""
        actions = self._actions_possibles(self._fiche_selectionnee())
        for cle, bouton in self.boutons.items():
            bouton.state(["!disabled" if cle in actions else "disabled"])

    def _menu_contextuel(self, evenement):
        ligne = self.tableau.arbre.identify_row(evenement.y)
        if not ligne:
            return
        self.tableau.arbre.selection_set(ligne)
        actions = self._actions_possibles(self._fiche_selectionnee())
        for position, cle in enumerate(
                ("modifier", "desactiver", "reintegrer", "supprimer")):
            self.menu.entryconfigure(
                position, state="normal" if cle in actions else "disabled")
        self.menu.tk_popup(evenement.x_root, evenement.y_root)

    def _lancer(self, cle):
        """Exécute une action seulement si elle est permise."""
        if cle in self._actions_possibles(self._fiche_selectionnee()):
            getattr(self, cle)()

    # -- données -----------------------------------------------------------
    def rafraichir(self):
        """Recharge la liste avec la recherche et les filtres choisis."""
        role = self.role.get()
        role = "" if role == TOUS_LES_ROLES else role
        statut = dict(FILTRES_STATUT).get(self.statut.get(), "")
        succes, liste = securise(self, personnel.lister, self.recherche.get(),
                                 role, statut)
        if not succes:
            return
        self.fiches = {p["id"]: p for p in liste}
        self.tableau.remplir([
            (p["id"],
             (p["nom"], p["prenom"], p["telephone"] or "", p["role"],
              formater_date(p["date_embauche"]),
              "" if p["salaire"] is None else formater_montant(p["salaire"]),
              p["statut"], formater_date(p["date_fin"]), p["motif_fin"] or "",
              p["compte"] or ""),
             "" if p["statut"] == config.STATUT_ACTIF else "inactif")
            for p in liste])
        self._maj_boutons()

    # -- actions -----------------------------------------------------------
    def ajouter(self):
        dialogue = FormulairePersonnel(self)
        self.wait_window(dialogue)
        if dialogue.resultat:
            self.rafraichir()

    def modifier(self):
        if "modifier" not in self._actions_possibles(
                self._fiche_selectionnee()):
            return
        succes, fiche = securise(self, personnel.obtenir,
                                 self.tableau.selection_id())
        if not succes or fiche is None:
            return
        dialogue = FormulairePersonnel(self, fiche)
        self.wait_window(dialogue)
        if dialogue.resultat:
            self.rafraichir()

    @staticmethod
    def _nom_complet(fiche):
        return f"{fiche['prenom']} {fiche['nom']}".strip()

    def desactiver(self):
        fiche = self._fiche_selectionnee()
        nom = self._nom_complet(fiche)
        dialogue = DialogueMotif(
            self, "Désactiver un employé",
            f"{nom} ne pourra plus se connecter mais restera dans "
            "l'historique. Indiquez le motif de départ.")
        self.wait_window(dialogue)
        if not dialogue.resultat:
            return
        motif, date_fin = dialogue.resultat
        succes, _ = securise(self, personnel.desactiver, fiche["id"], motif,
                             date_fin)
        if succes:
            self.rafraichir()

    def reintegrer(self):
        fiche = self._fiche_selectionnee()
        if not confirmer(self, f"Réintégrer {self._nom_complet(fiche)} ?",
                         "Réintégrer un employé"):
            return
        succes, _ = securise(self, personnel.reintegrer, fiche["id"])
        if succes:
            self.rafraichir()

    def supprimer(self):
        """Suppression définitive : double confirmation + motif."""
        fiche = self._fiche_selectionnee()
        nom = self._nom_complet(fiche)
        if not confirmer(
                self, f"Supprimer définitivement {nom} ?\n\n"
                "Ses données personnelles et son compte de connexion seront "
                "effacés. L'historique des ventes, échanges et mouvements "
                "sera conservé mais anonymisé.", "Suppression définitive"):
            return
        dialogue = DialogueMotif(self, "Motif de la suppression",
                                 f"Indiquez le motif de départ de {nom}.")
        self.wait_window(dialogue)
        if not dialogue.resultat:
            return
        if not confirmer(
                self, f"DERNIÈRE CONFIRMATION\n\nSupprimer {nom} ? Cette "
                "action est irréversible.", "Suppression définitive"):
            return
        motif, date_fin = dialogue.resultat
        succes, _ = securise(self, personnel.supprimer, fiche["id"], motif,
                             date_fin)
        if succes:
            messagebox.showinfo("Employé supprimé",
                                f"{nom} a été supprimé définitivement.",
                                parent=self)
            self.rafraichir()
