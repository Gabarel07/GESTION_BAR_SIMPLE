"""Thème graphique et composants Tkinter réutilisables.

Ce fichier regroupe tout ce qui est partagé par les fenêtres et les onglets :
- le thème clair (bleu foncé / blanc / rouge / vert) ;
- ``Tableau`` : tableau (Treeview) avec barres de défilement ;
- ``SelecteurBoisson`` : liste déroulante de boissons ;
- ``Dialogue`` : fenêtre modale de saisie (formulaires) ;
- ``OngletBase`` : classe mère de tous les onglets ;
- ``securise`` / ``confirmer`` : gestion uniforme des erreurs et confirmations.
"""
import tkinter as tk
from tkinter import messagebox, ttk

import config
from utils import ErreurMetier

C = config.COULEURS
POLICE = ("Segoe UI", 10)
POLICE_GRASSE = ("Segoe UI", 10, "bold")
POLICE_TITRE = ("Segoe UI", 14, "bold")


# --------------------------------------------------------------------------
# Thème
# --------------------------------------------------------------------------
def _corriger_couleurs_treeview(style):
    """Contournement d'un défaut de Tk 8.6.9 : les couleurs des lignes
    (tags) du Treeview seraient ignorées sans cette correction."""
    def filtrer(option):
        return [element for element in style.map("Treeview", query_opt=option)
                if element[:2] != ("!disabled", "!selected")]

    style.map("Treeview",
              foreground=filtrer("foreground"),
              background=filtrer("background"))


def appliquer_style(racine):
    """Applique le thème clair à toute l'application."""
    racine.configure(background=C["fond"])
    style = ttk.Style(racine)
    try:
        style.theme_use("clam")  # thème le plus facile à colorer
    except tk.TclError:
        pass

    style.configure(".", font=POLICE, background=C["fond"],
                    foreground=C["texte"])
    style.configure("TFrame", background=C["fond"])
    style.configure("TLabel", background=C["fond"], foreground=C["texte"])
    style.configure("TLabelframe", background=C["fond"])
    style.configure("TLabelframe.Label", background=C["fond"],
                    foreground=C["entete"], font=POLICE_GRASSE)
    style.configure("TCheckbutton", background=C["fond"])
    style.configure("TRadiobutton", background=C["fond"])

    # En-têtes (bleu foncé)
    style.configure("Entete.TFrame", background=C["entete"])
    style.configure("Entete.TLabel", background=C["entete"],
                    foreground=C["texte_clair"], font=POLICE_GRASSE)
    style.configure("EnteteTitre.TLabel", background=C["entete"],
                    foreground=C["texte_clair"], font=("Segoe UI", 18, "bold"))

    # Libellés
    style.configure("Titre.TLabel", font=POLICE_TITRE,
                    foreground=C["entete"])
    style.configure("Sous.TLabel", foreground=C["neutre"])
    style.configure("Alerte.TLabel", foreground=C["alerte"],
                    font=POLICE_GRASSE)
    style.configure("Succes.TLabel", foreground=C["ok"], font=POLICE_GRASSE)
    style.configure("Bandeau.TLabel", background=C["alerte"],
                    foreground=C["texte_clair"], font=POLICE_GRASSE,
                    padding=8)

    # Boutons
    style.configure("TButton", padding=(10, 5))
    style.configure("Principal.TButton", background=C["entete"],
                    foreground=C["texte_clair"], font=POLICE_GRASSE)
    style.map("Principal.TButton",
              background=[("disabled", "#9aa7c4"),
                          ("active", C["entete_clair"])],
              foreground=[("disabled", "#e5e9f2")])
    style.configure("Danger.TButton", foreground=C["alerte"])

    # Onglets
    style.configure("TNotebook", background=C["fond"], borderwidth=0)
    style.configure("TNotebook.Tab", padding=(14, 7), background="#e3e9f5",
                    foreground=C["texte"])
    style.map("TNotebook.Tab",
              background=[("selected", C["entete"])],
              foreground=[("selected", C["texte_clair"])])

    # Tableaux
    style.configure("Treeview", rowheight=26, background=C["fond"],
                    fieldbackground=C["fond"], foreground=C["texte"])
    style.configure("Treeview.Heading", background=C["entete"],
                    foreground=C["texte_clair"], font=POLICE_GRASSE,
                    padding=5)
    style.map("Treeview.Heading",
              background=[("active", C["entete_clair"])])
    style.map("Treeview",
              background=[("selected", "#cfdcf5")],
              foreground=[("selected", C["texte"])])
    _corriger_couleurs_treeview(style)

    racine.option_add("*TCombobox*Listbox.font", POLICE)
    return style


def centrer(fenetre, parent=None):
    """Centre une fenêtre sur son parent (ou sur l'écran)."""
    fenetre.update_idletasks()
    largeur, hauteur = fenetre.winfo_reqwidth(), fenetre.winfo_reqheight()
    if parent is not None:
        parent = parent.winfo_toplevel()
        x = parent.winfo_rootx() + (parent.winfo_width() - largeur) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - hauteur) // 2
    else:
        x = (fenetre.winfo_screenwidth() - largeur) // 2
        y = (fenetre.winfo_screenheight() - hauteur) // 3
    fenetre.geometry(f"+{max(x, 0)}+{max(y, 0)}")


# --------------------------------------------------------------------------
# Erreurs et confirmations
# --------------------------------------------------------------------------
def securise(parent, fonction, *args, **kwargs):
    """Exécute une action métier en affichant toute erreur dans une boîte de
    dialogue. Retourne ``(succes, valeur)``."""
    try:
        return True, fonction(*args, **kwargs)
    except ErreurMetier as erreur:
        messagebox.showerror("Erreur", str(erreur), parent=parent)
    except Exception as erreur:  # erreur imprévue : on informe sans planter
        messagebox.showerror("Erreur inattendue",
                             f"Une erreur est survenue :\n{erreur}",
                             parent=parent)
    return False, None


def confirmer(parent, message, titre="Confirmation"):
    """Demande une confirmation (la réponse par défaut est « Non »)."""
    return messagebox.askyesno(titre, message, parent=parent,
                               icon="warning", default="no")


# --------------------------------------------------------------------------
# Tableau
# --------------------------------------------------------------------------
class Tableau(ttk.Frame):
    """Tableau avec barres de défilement.

    ``colonnes`` : liste de tuples (identifiant, titre, largeur, ancrage).
    """

    def __init__(self, parent, colonnes, hauteur=10):
        super().__init__(parent)
        self.arbre = ttk.Treeview(
            self, columns=[c[0] for c in colonnes], show="headings",
            height=hauteur, selectmode="browse")
        for identifiant, titre, largeur, ancrage in colonnes:
            self.arbre.heading(identifiant, text=titre)
            self.arbre.column(identifiant, width=largeur, anchor=ancrage,
                              minwidth=40)
        vertical = ttk.Scrollbar(self, orient="vertical",
                                 command=self.arbre.yview)
        horizontal = ttk.Scrollbar(self, orient="horizontal",
                                   command=self.arbre.xview)
        self.arbre.configure(yscrollcommand=vertical.set,
                             xscrollcommand=horizontal.set)
        self.arbre.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.arbre.tag_configure("alterne", background=C["fond_alterne"])
        self.arbre.tag_configure("alerte", foreground=C["alerte"],
                                 background=C["alerte_fond"])
        self.arbre.tag_configure("inactif", foreground=C["neutre"])

    def remplir(self, lignes):
        """Remplace le contenu. ``lignes`` : (identifiant|None, valeurs, tag).

        La sélection est conservée si la ligne existe toujours.
        """
        precedente = self.selection_id()
        self.arbre.delete(*self.arbre.get_children())
        for position, (identifiant, valeurs, tag) in enumerate(lignes):
            tags = (tag,) if tag else (("alterne",) if position % 2 else ())
            self.arbre.insert(
                "", "end", iid=None if identifiant is None
                else str(identifiant), values=valeurs, tags=tags)
        if precedente is not None and self.arbre.exists(str(precedente)):
            self.arbre.selection_set(str(precedente))

    def selection_id(self):
        """Identifiant (entier) de la ligne sélectionnée, ou None."""
        selection = self.arbre.selection()
        if not selection:
            return None
        try:
            return int(selection[0])
        except ValueError:
            return None

    def deselectionner(self):
        """Retire la sélection."""
        self.arbre.selection_remove(self.arbre.selection())

    def lier_selection(self, rappel):
        """Appelle ``rappel`` quand la sélection change."""
        self.arbre.bind("<<TreeviewSelect>>", lambda _e: rappel())

    def lier_double_clic(self, rappel):
        """Appelle ``rappel`` sur un double-clic."""
        self.arbre.bind("<Double-1>", lambda _e: rappel())


# --------------------------------------------------------------------------
# Liste déroulante de boissons
# --------------------------------------------------------------------------
class SelecteurBoisson(ttk.Combobox):
    """Liste déroulante associant un libellé à l'identifiant d'une boisson."""

    TOUTES = "Toutes les boissons"

    def __init__(self, parent, avec_toutes=False, formateur=None, **options):
        super().__init__(parent, state="readonly", **options)
        self._ids = []
        self._avec_toutes = avec_toutes
        self._formateur = formateur or (lambda boisson: boisson["nom"])

    def charger(self, boissons):
        """Recharge la liste en conservant le choix courant si possible."""
        courant = self.boisson_id()
        libelles, ids = [], []
        if self._avec_toutes:
            libelles.append(self.TOUTES)
            ids.append(None)
        for boisson in boissons:
            libelles.append(self._formateur(boisson))
            ids.append(boisson["id"])
        self._ids = ids
        self["values"] = libelles
        if courant in ids:
            self.current(ids.index(courant))
        elif self._avec_toutes:
            self.current(0)
        else:
            self.set("")

    def boisson_id(self):
        """Identifiant de la boisson choisie (None si « toutes » / vide)."""
        position = self.current()
        if 0 <= position < len(self._ids):
            return self._ids[position]
        return None


# --------------------------------------------------------------------------
# Fenêtre modale de saisie
# --------------------------------------------------------------------------
class Dialogue(tk.Toplevel):
    """Fenêtre modale à deux boutons (Valider / Annuler).

    Les classes filles définissent ``construire(corps)`` pour placer leurs
    champs avec ``ajouter`` et ``valider()`` qui retourne True pour fermer.
    Toute ``ErreurMetier`` levée dans ``valider`` s'affiche dans une boîte
    de dialogue et laisse la fenêtre ouverte. ``resultat`` contient la
    valeur à lire après ``wait_window``.
    """

    libelle_ok = "Valider"

    def __init__(self, parent, titre):
        super().__init__(parent)
        self.withdraw()
        self.title(titre)
        self.configure(background=C["fond"], padx=18, pady=14)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.resultat = None
        self._ligne = 0

        self.corps = ttk.Frame(self)
        self.corps.pack(fill="both", expand=True)
        self.corps.columnconfigure(1, weight=1)
        self.construire(self.corps)

        boutons = ttk.Frame(self)
        boutons.pack(fill="x", pady=(14, 0))
        ttk.Button(boutons, text="Annuler",
                   command=self.destroy).pack(side="right")
        self.bouton_ok = ttk.Button(boutons, text=self.libelle_ok,
                                    style="Principal.TButton",
                                    command=self._valider)
        self.bouton_ok.pack(side="right", padx=(0, 8))
        self.bind("<Return>", self._valider)
        self.bind("<Escape>", lambda _e: self.destroy())

        centrer(self, parent)
        self.deiconify()
        try:
            self.wait_visibility()
            self.grab_set()
        except tk.TclError:
            pass
        self.focus_set()

    # -- à surcharger ------------------------------------------------------
    def construire(self, corps):
        """Place les champs du formulaire."""

    def valider(self):
        """Traite la saisie ; retourne True pour fermer la fenêtre."""
        return True

    # -- outils ------------------------------------------------------------
    def ajouter(self, libelle, widget):
        """Ajoute une ligne « libellé + champ » (libellé None = pleine
        largeur)."""
        if libelle is None:
            widget.grid(row=self._ligne, column=0, columnspan=2,
                        sticky="ew", pady=4)
        else:
            ttk.Label(self.corps, text=libelle).grid(
                row=self._ligne, column=0, sticky="w", padx=(0, 12), pady=4)
            widget.grid(row=self._ligne, column=1, sticky="ew", pady=4)
        self._ligne += 1
        return widget

    def _valider(self, _evenement=None):
        try:
            if self.valider():
                self.destroy()
        except ErreurMetier as erreur:
            messagebox.showerror("Erreur", str(erreur), parent=self)
        except Exception as erreur:
            messagebox.showerror("Erreur inattendue",
                                 f"Une erreur est survenue :\n{erreur}",
                                 parent=self)


# --------------------------------------------------------------------------
# Onglet de base
# --------------------------------------------------------------------------
class OngletBase(ttk.Frame):
    """Classe mère des onglets : ``rafraichir`` recharge les données."""

    def __init__(self, parent):
        super().__init__(parent, padding=12)

    def rafraichir(self):
        """Recharge les données affichées (à surcharger)."""

    def notifier_changement(self):
        """Prévient la fenêtre principale (met à jour le bandeau d'alerte)."""
        fenetre = self.winfo_toplevel()
        if hasattr(fenetre, "actualiser_bandeau"):
            fenetre.actualiser_bandeau()


def barre_outils(parent):
    """Cadre horizontal pour aligner des boutons au-dessus d'un tableau."""
    cadre = ttk.Frame(parent)
    cadre.pack(fill="x", pady=(0, 8))
    return cadre
