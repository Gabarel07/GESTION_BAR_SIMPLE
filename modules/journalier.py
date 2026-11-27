"""Suivi journalier : reste de la veille (A) + ajouts du jour (B), reste du
soir, ventes, recettes et bénéfices.

Règles (une ligne par boisson et par jour dans « suivis_journaliers ») :

    A        = reste de la veille, reporté automatiquement (jamais saisi)
    B        = cumul des ajouts du jour (le détail est dans « ajouts_stock »)
    A + B    = stock disponible
    vendu    = (A + B) - reste du soir
    recette  = vendu x prix de vente du jour
    coût     = vendu x prix d'achat du jour
    bénéfice brut = recette - coût ; bénéfice net = brut - dépenses

Les prix sont figés quand le reste du soir est saisi : modifier un prix plus
tard ne change jamais un jour déjà clôturé. Les coûts sont arrondis au franc
ligne par ligne, donc chaque total affiché est exactement la somme des lignes.
"""
from auth import Session, exiger
from database import connexion
from modules import depenses, stock
from utils import (ErreurMetier, aujourd_hui, formater_date, lire_decimal,
                   lire_entier, maintenant)


def _vide_en_zero(valeur):
    texte = str(valeur if valeur is not None else "").strip()
    return texte or "0"


# --------------------------------------------------------------------------
# Outils internes
# --------------------------------------------------------------------------
def _arrondi(valeur):
    """Arrondi au franc le plus proche (0,5 vers le haut)."""
    return int(valeur + 0.5) if valeur >= 0 else -int(-valeur + 0.5)


def _sortie(ligne):
    """Stock en fin de journée : le reste saisi, sinon le stock disponible."""
    if ligne["reste_enregistre"]:
        return ligne["stock_restant"]
    return ligne["stock_initial"] + ligne["entrees"]


def _verifier_date(date_jour):
    if not date_jour:
        raise ErreurMetier("La date est obligatoire.")
    if date_jour > aujourd_hui():
        raise ErreurMetier("La date ne peut pas être dans le futur.")


def _boisson_active(conn, boisson_id):
    if not boisson_id:
        raise ErreurMetier("Veuillez sélectionner une boisson.")
    boisson = conn.execute(
        "SELECT * FROM boissons WHERE id = ? AND actif = 1",
        (boisson_id,)).fetchone()
    if boisson is None:
        raise ErreurMetier("Cette boisson n'existe plus.")
    return boisson


def _veille(conn, boisson_id, date_jour):
    """Dernière ligne de suivi strictement avant ``date_jour`` (ou None)."""
    return conn.execute(
        "SELECT * FROM suivis_journaliers "
        "WHERE boisson_id = ? AND date_jour < ? "
        "ORDER BY date_jour DESC LIMIT 1", (boisson_id, date_jour)).fetchone()


def _assurer_ligne(conn, boisson, date_jour):
    """Retourne la ligne du jour pour cette boisson, en la créant au besoin.

    A = reste de la veille ; pour la toute première journée d'une boisson,
    A = sa quantité initiale. Les prix sont ceux du moment.
    """
    ligne = conn.execute(
        "SELECT * FROM suivis_journaliers WHERE boisson_id = ? "
        "AND date_jour = ?", (boisson["id"], date_jour)).fetchone()
    if ligne is not None:
        return ligne
    veille = _veille(conn, boisson["id"], date_jour)
    initial = _sortie(veille) if veille else boisson["quantite_initiale"]
    conn.execute(
        "INSERT INTO suivis_journaliers (boisson_id, boisson_nom, date_jour, "
        "stock_initial, entrees, stock_restant, reste_enregistre, "
        "quantite_vendue, recette, prix_unitaire, prix_achat_unitaire, "
        "utilisateur_id, operateur, date_modification) "
        "VALUES (?, ?, ?, ?, 0, 0, 0, 0, 0, ?, ?, ?, ?, ?)",
        (boisson["id"], boisson["nom"], date_jour, initial,
         boisson["prix_vente"], boisson["prix_achat_unitaire"],
         Session.id(), Session.nom(), maintenant()))
    return conn.execute(
        "SELECT * FROM suivis_journaliers WHERE boisson_id = ? "
        "AND date_jour = ?", (boisson["id"], date_jour)).fetchone()


def _maj_entrees(conn, boisson_id, date_jour):
    """B = somme des ajouts du jour (toujours recalculée depuis le détail)."""
    conn.execute(
        "UPDATE suivis_journaliers SET entrees = (SELECT COALESCE(SUM(quantite), 0) "
        "FROM ajouts_stock WHERE boisson_id = ? AND date_jour = ?), "
        "utilisateur_id = ?, operateur = ?, date_modification = ? "
        "WHERE boisson_id = ? AND date_jour = ?",
        (boisson_id, date_jour, Session.id(), Session.nom(), maintenant(),
         boisson_id, date_jour))


def _recalculer(conn, boisson_id, a_partir_de):
    """Recalcule A, vendu et recette de la journée modifiée et des suivantes.

    Les jours antérieurs ne sont jamais touchés. Si une correction rend un
    jour incohérent (reste supérieur au disponible), tout est annulé.
    Met aussi à jour le stock actuel de la boisson.
    """
    lignes = conn.execute(
        "SELECT * FROM suivis_journaliers WHERE boisson_id = ? "
        "ORDER BY date_jour", (boisson_id,)).fetchall()
    sortie = None
    for ligne in lignes:
        if ligne["date_jour"] < a_partir_de:
            sortie = _sortie(ligne)
            continue
        initial = ligne["stock_initial"] if sortie is None else sortie
        disponible = initial + ligne["entrees"]
        if ligne["reste_enregistre"]:
            if ligne["stock_restant"] > disponible:
                raise ErreurMetier(
                    f"Le {formater_date(ligne['date_jour'])}, le reste "
                    f"({ligne['stock_restant']}) dépasserait le stock "
                    f"disponible ({disponible}). Corrigez d'abord le reste "
                    "de cette journée.")
            vendu = disponible - ligne["stock_restant"]
            recette = _arrondi(vendu * ligne["prix_unitaire"])
            sortie = ligne["stock_restant"]
        else:
            vendu, recette, sortie = 0, 0, disponible
        conn.execute(
            "UPDATE suivis_journaliers SET stock_initial = ?, "
            "quantite_vendue = ?, recette = ? WHERE id = ?",
            (initial, vendu, recette, ligne["id"]))
    if sortie is not None:
        conn.execute("UPDATE boissons SET quantite = ? WHERE id = ?",
                     (sortie, boisson_id))


# --------------------------------------------------------------------------
# Consultation d'une journée
# --------------------------------------------------------------------------
def _lignes_du_jour(conn, date_jour):
    boissons = conn.execute(
        "SELECT id, nom, prix_vente, prix_achat_unitaire, quantite_initiale "
        "FROM boissons WHERE actif = 1 ORDER BY nom").fetchall()
    par_id = {ligne["boisson_id"]: ligne for ligne in conn.execute(
        "SELECT * FROM suivis_journaliers WHERE date_jour = ?",
        (date_jour,)).fetchall()}

    lignes = []
    for boisson in boissons:
        suivi = par_id.get(boisson["id"])
        veille = _veille(conn, boisson["id"], date_jour)
        if suivi:
            initial, entrees = suivi["stock_initial"], suivi["entrees"]
        else:
            initial = _sortie(veille) if veille else boisson["quantite_initiale"]
            entrees = 0
        if suivi and suivi["reste_enregistre"]:
            prix_vente = suivi["prix_unitaire"]
            prix_achat = suivi["prix_achat_unitaire"]
            restant = suivi["stock_restant"]
            vendu, recette = suivi["quantite_vendue"], suivi["recette"]
        else:
            prix_vente = boisson["prix_vente"]
            prix_achat = boisson["prix_achat_unitaire"]
            restant, vendu, recette = None, 0, 0
        cout = _arrondi(vendu * prix_achat)
        lignes.append({
            "boisson_id": boisson["id"],
            "nom": boisson["nom"],
            "prix_vente": prix_vente,
            "prix_achat_unitaire": prix_achat,
            "stock_initial": initial,            # A : reste de la veille
            "entrees": entrees,                  # B : ajouts du jour
            "stock_disponible": initial + entrees,
            "stock_restant": restant,
            "quantite_vendue": vendu,
            "recette": recette,
            "cout_achat": cout,
            "benefice_brut": recette - cout,
            # True si la veille n'a pas de reste saisi : A est alors estimé
            "veille_incomplete": bool(veille and not veille["reste_enregistre"]),
        })
    return lignes


def lister(date_jour=None):
    """Une ligne par boisson active pour la journée demandée."""
    exiger("stock_voir")
    date_jour = date_jour or aujourd_hui()
    with connexion() as conn:
        return _lignes_du_jour(conn, date_jour)


def ajouts_du_jour(date_jour, boisson_id):
    """Détail des ajouts d'une boisson pour un jour (du plus ancien au plus récent)."""
    exiger("stock_voir")
    with connexion() as conn:
        lignes = conn.execute(
            "SELECT * FROM ajouts_stock WHERE boisson_id = ? AND date_jour = ? "
            "ORDER BY date_ajout, id", (boisson_id, date_jour)).fetchall()
    return [dict(ligne) for ligne in lignes]


# --------------------------------------------------------------------------
# Saisies
# --------------------------------------------------------------------------
def enregistrer_ajout(date_jour, boisson_id, casiers, bouteilles=0,
                      prix_casier=None):
    """Ajoute du stock à la journée : la quantité s'AJOUTE au cumul du jour.

    Quantité ajoutée = casiers x bouteilles par casier + bouteilles seules.
    ``prix_casier`` (facultatif) est le prix d'achat du casier pour cet
    arrivage : le prix d'achat unitaire de la boisson devient la moyenne
    pondérée entre le stock présent et l'arrivage, pour que les bénéfices
    restent justes.
    """
    exiger("stock_modifier")
    _verifier_date(date_jour)
    casiers = lire_entier(_vide_en_zero(casiers), "Le nombre de casiers",
                          minimum=0)
    vrac = lire_entier(_vide_en_zero(bouteilles),
                       "Le nombre de bouteilles en plus", minimum=0)
    texte_prix = str(prix_casier if prix_casier is not None else "").strip()
    prix_du_casier = None
    if texte_prix:
        prix_du_casier = lire_decimal(texte_prix, "Le prix d'achat du casier")
        if prix_du_casier <= 0:
            raise ErreurMetier("Le prix d'achat du casier doit être supérieur à 0.")

    with connexion() as conn:
        boisson = _boisson_active(conn, boisson_id)
        par_casier = boisson["bouteilles_par_casier"]
        quantite = casiers * par_casier + vrac
        if quantite < 1:
            raise ErreurMetier("Saisissez au moins un casier ou une bouteille.")
        prix = prix_du_casier / par_casier if prix_du_casier else None

        ligne = _assurer_ligne(conn, boisson, date_jour)
        if ligne["reste_enregistre"]:
            raise ErreurMetier(
                "Le reste de cette boisson est déjà saisi pour cette journée. "
                "Un arrivage reçu après le comptage du soir se saisit à la "
                "date du lendemain.")

        if prix is not None:
            plus_recent = conn.execute(
                "SELECT 1 FROM suivis_journaliers WHERE boisson_id = ? "
                "AND date_jour > ?", (boisson_id, date_jour)).fetchone()
            if plus_recent:
                raise ErreurMetier(
                    "Le prix d'achat ne peut pas être modifié pour une "
                    "journée passée : laissez ce champ vide.")
            stock_avant = boisson["quantite"]
            moyen = round((stock_avant * boisson["prix_achat_unitaire"]
                           + quantite * prix) / (stock_avant + quantite), 4)
            conn.execute("UPDATE boissons SET prix_achat_unitaire = ? "
                         "WHERE id = ?", (moyen, boisson_id))
            conn.execute("UPDATE suivis_journaliers SET prix_achat_unitaire = ? "
                         "WHERE id = ?", (moyen, ligne["id"]))

        conn.execute(
            "INSERT INTO ajouts_stock (boisson_id, boisson_nom, date_jour, "
            "quantite, casiers, prix_achat_unitaire, date_ajout, "
            "utilisateur_id, operateur) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (boisson_id, boisson["nom"], date_jour, quantite, casiers, prix,
             maintenant(), Session.id(), Session.nom()))
        _maj_entrees(conn, boisson_id, date_jour)
        stock.enregistrer_mouvement(conn, boisson_id, boisson["nom"],
                                    stock.MVT_ENTREE, quantite,
                                    "Ajout journalier")
        _recalculer(conn, boisson_id, date_jour)
        ligne = conn.execute(
            "SELECT * FROM suivis_journaliers WHERE boisson_id = ? "
            "AND date_jour = ?", (boisson_id, date_jour)).fetchone()
    return {"boisson": boisson["nom"], "casiers": casiers, "ajoute": quantite,
            "total_ajouts": ligne["entrees"],
            "stock_disponible": ligne["stock_initial"] + ligne["entrees"]}


def annuler_ajout(ajout_id):
    """Annule un ajout (erreur de saisie) : le cumul et les ventes sont recalculés."""
    exiger("stock_modifier")
    with connexion() as conn:
        ajout = conn.execute("SELECT * FROM ajouts_stock WHERE id = ?",
                             (ajout_id,)).fetchone()
        if ajout is None:
            raise ErreurMetier("Cet ajout n'existe plus.")
        conn.execute("DELETE FROM ajouts_stock WHERE id = ?", (ajout_id,))
        _maj_entrees(conn, ajout["boisson_id"], ajout["date_jour"])
        stock.enregistrer_mouvement(conn, ajout["boisson_id"],
                                    ajout["boisson_nom"], stock.MVT_SORTIE,
                                    ajout["quantite"], "Annulation d'un ajout")
        _recalculer(conn, ajout["boisson_id"], ajout["date_jour"])


def enregistrer_reste(date_jour, boisson_id, stock_restant):
    """Saisit le reste du soir ; calcule vendu, recette et fige les prix."""
    exiger("stock_modifier")
    _verifier_date(date_jour)
    stock_restant = lire_entier(stock_restant, "Le stock restant", minimum=0)

    with connexion() as conn:
        boisson = _boisson_active(conn, boisson_id)
        ligne = _assurer_ligne(conn, boisson, date_jour)
        disponible = ligne["stock_initial"] + ligne["entrees"]
        if stock_restant > disponible:
            raise ErreurMetier(
                f"Le stock restant ne peut pas dépasser le stock disponible "
                f"({disponible} = {ligne['stock_initial']} de la veille + "
                f"{ligne['entrees']} ajouté(s)).")
        if ligne["reste_enregistre"]:
            # Correction d'un reste déjà saisi : les prix figés sont conservés
            conn.execute(
                "UPDATE suivis_journaliers SET stock_restant = ?, "
                "utilisateur_id = ?, operateur = ?, date_modification = ? "
                "WHERE id = ?",
                (stock_restant, Session.id(), Session.nom(), maintenant(),
                 ligne["id"]))
        else:
            # Première saisie : les prix du moment sont figés pour ce jour
            conn.execute(
                "UPDATE suivis_journaliers SET stock_restant = ?, "
                "reste_enregistre = 1, boisson_nom = ?, prix_unitaire = ?, "
                "prix_achat_unitaire = ?, utilisateur_id = ?, operateur = ?, "
                "date_modification = ? WHERE id = ?",
                (stock_restant, boisson["nom"], boisson["prix_vente"],
                 boisson["prix_achat_unitaire"], Session.id(), Session.nom(),
                 maintenant(), ligne["id"]))
        _recalculer(conn, boisson_id, date_jour)
        ligne = conn.execute(
            "SELECT * FROM suivis_journaliers WHERE boisson_id = ? "
            "AND date_jour = ?", (boisson_id, date_jour)).fetchone()
    return {
        "boisson": boisson["nom"],
        "stock_disponible": ligne["stock_initial"] + ligne["entrees"],
        "stock_restant": ligne["stock_restant"],
        "quantite_vendue": ligne["quantite_vendue"],
        "recette": ligne["recette"],
    }


# --------------------------------------------------------------------------
# Bénéfices (une seule source : les journées clôturées)
# --------------------------------------------------------------------------
def _lignes_periode(conn, date_debut, date_fin):
    """Agrège les journées clôturées de la période, boisson par boisson."""
    sql = "SELECT * FROM suivis_journaliers WHERE reste_enregistre = 1"
    params = []
    if date_debut:
        sql += " AND date_jour >= ?"
        params.append(date_debut)
    if date_fin:
        sql += " AND date_jour <= ?"
        params.append(date_fin)
    sql += " ORDER BY date_jour"

    groupes = {}
    for ligne in conn.execute(sql, params).fetchall():
        g = groupes.setdefault(ligne["boisson_id"], {
            "boisson_id": ligne["boisson_id"], "quantite_vendue": 0,
            "recette": 0, "cout_achat": 0, "entrees": 0})
        g["nom"] = ligne["boisson_nom"]
        g["quantite_vendue"] += ligne["quantite_vendue"]
        g["recette"] += ligne["recette"]
        g["cout_achat"] += _arrondi(ligne["quantite_vendue"]
                                    * ligne["prix_achat_unitaire"])
        g["entrees"] += ligne["entrees"]
        g["stock_restant"] = ligne["stock_restant"]   # dernier jour de la période
        g["prix_unitaire"] = ligne["prix_unitaire"]

    resultat = []
    for g in sorted(groupes.values(), key=lambda x: x["nom"].lower()):
        vendu = g["quantite_vendue"]
        g["prix_vente"] = (g["recette"] / vendu) if vendu else g["prix_unitaire"]
        g["prix_achat_unitaire"] = (g["cout_achat"] / vendu) if vendu else 0
        g["benefice_brut"] = g["recette"] - g["cout_achat"]
        resultat.append(g)
    return resultat


def rapport_periode(date_debut=None, date_fin=None):
    """Bénéfices d'une période (toutes les journées si aucune date)."""
    exiger("rapports")
    with connexion() as conn:
        lignes = _lignes_periode(conn, date_debut, date_fin)
    total_recette = sum(ligne["recette"] for ligne in lignes)
    total_cout = sum(ligne["cout_achat"] for ligne in lignes)
    benefice_brut = total_recette - total_cout
    total_depenses = depenses.total(date_debut, date_fin)
    return {
        "date": date_debut or date_fin or aujourd_hui(),
        "lignes": lignes,
        "nb_vendus": sum(ligne["quantite_vendue"] for ligne in lignes),
        "total_recette": total_recette,
        "total_cout": total_cout,
        "benefice_brut": benefice_brut,
        "total_depenses": total_depenses,
        "benefice_net": benefice_brut - total_depenses,
    }


def rapport(date_jour=None):
    """Bénéfices d'une seule journée (aujourd'hui par défaut)."""
    date_jour = date_jour or aujourd_hui()
    return rapport_periode(date_jour, date_jour)


def historique():
    """Recette, coût, dépenses et bénéfices jour par jour (du plus récent)."""
    exiger("rapports")
    with connexion() as conn:
        suivis = conn.execute(
            "SELECT date_jour, quantite_vendue, recette, prix_achat_unitaire "
            "FROM suivis_journaliers WHERE reste_enregistre = 1").fetchall()
        depenses_jour = {ligne["jour"]: ligne["total"] for ligne in conn.execute(
            "SELECT substr(date_depense, 1, 10) AS jour, SUM(montant) AS total "
            "FROM depenses GROUP BY jour").fetchall()}

    jours = {}
    for ligne in suivis:
        j = jours.setdefault(ligne["date_jour"], {
            "date_jour": ligne["date_jour"], "quantite_vendue": 0,
            "total_recette": 0, "total_cout": 0})
        j["quantite_vendue"] += ligne["quantite_vendue"]
        j["total_recette"] += ligne["recette"]
        j["total_cout"] += _arrondi(ligne["quantite_vendue"]
                                    * ligne["prix_achat_unitaire"])
    for jour in depenses_jour:
        jours.setdefault(jour, {"date_jour": jour, "quantite_vendue": 0,
                                "total_recette": 0, "total_cout": 0})

    resultat = []
    for jour in sorted(jours, reverse=True):
        j = jours[jour]
        j["benefice_brut"] = j["total_recette"] - j["total_cout"]
        j["total_depenses"] = depenses_jour.get(jour, 0)
        j["benefice_net"] = j["benefice_brut"] - j["total_depenses"]
        resultat.append(j)
    return resultat
