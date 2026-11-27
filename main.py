"""Point d'entrée de l'application « GESTION BAR ».

Lancement : double-clic sur ce fichier, ou « python main.py ».
"""
import sys
import tkinter as tk
from tkinter import messagebox

import database
from auth import Session
from ui.fenetre_login import FenetreLogin
from ui.fenetre_principale import FenetrePrincipale


def main():
    """Initialise la base puis enchaîne connexion → application → déconnexion."""
    try:
        database.init_db()
    except Exception as erreur:  # base illisible, dossier protégé, etc.
        racine = tk.Tk()
        racine.withdraw()
        messagebox.showerror("Erreur de démarrage",
                             f"Impossible d'ouvrir la base de données :\n{erreur}")
        racine.destroy()
        sys.exit(1)

    while True:
        Session.fermer()
        fenetre_login = FenetreLogin()
        fenetre_login.mainloop()
        if not Session.est_connecte():
            break  # fenêtre de connexion fermée : on quitte

        application = FenetrePrincipale()
        application.mainloop()
        if not application.deconnexion:
            break  # fenêtre principale fermée : on quitte


if __name__ == "__main__":
    main()
