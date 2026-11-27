"""Rapports PDF : journalier et hebdomadaire (semaine du lundi au dimanche).

Les chiffres viennent des mêmes calculs que l'onglet Rapports (module
journalier) : le PDF et l'écran donnent toujours les mêmes montants.
"""
import os
import subprocess
import sys
from datetime import datetime, timedelta

import config
from auth import Session, exiger
from modules import depenses, journalier, pdf
from utils import ErreurMetier, aujourd_hui, formater_date

JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi",
         "dimanche")
TIRET = "—"


def _nombre(valeur):
    """12500 -> « 12 500 » (arrondi au franc)."""
    return f"{int(round(valeur)):,}".replace(",", " ")


def _couleur(valeur):
    return pdf.ROUGE if valeur < 0 else pdf.NOIR


def _analyser(date_jour):
    try:
        return datetime.strptime(date_jour, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ErreurMetier("La date est invalide.") from None


def _libelle_jour(jour):
    return f"{JOURS[jour.weekday()]} {formater_date(jour.isoformat())}"


def semaine_de(date_jour):
    """(lundi, dimanche) au format ISO pour la semaine qui contient la date."""
    jour = _analyser(date_jour)
    lundi = jour - timedelta(days=jour.weekday())
    return lundi.isoformat(), (lundi + timedelta(days=6)).isoformat()


def _pied():
    return (f"{config.NOM_APPLICATION} — rapport établi par {Session.nom()} "
            f"le {formater_date(aujourd_hui())}")


def _chemin(nom_fichier):
    config.DOSSIER_RAPPORTS.mkdir(parents=True, exist_ok=True)
    return config.DOSSIER_RAPPORTS / nom_fichier


def ouvrir(chemin):
    """Ouvre un fichier ou un dossier avec le programme du système."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(chemin))  # noqa: S606 (Windows uniquement)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(chemin)])
        else:
            subprocess.Popen(["xdg-open", str(chemin)])
    except OSError:
        raise ErreurMetier(
            f"Impossible d'ouvrir automatiquement : {chemin}") from None


# --------------------------------------------------------------------------
# Rapport journalier
# --------------------------------------------------------------------------
def lignes_du_jour(date_jour):
    """Lignes du tableau journalier (boissons actives, puis boissons archivées
    ayant vendu ce jour-là) et rapport de la journée."""
    rapport = journalier.rapport(date_jour)
    actives = journalier.lister(date_jour)
    ids_actifs = {ligne["boisson_id"] for ligne in actives}
    lignes = []
    for ligne in actives:
        cloture = ligne["stock_restant"] is not None
        lignes.append({
            "nom": ligne["nom"], "veille": ligne["stock_initial"],
            "ajoute": ligne["entrees"], "total": ligne["stock_disponible"],
            "reste": ligne["stock_restant"], "cloture": cloture,
            "vendu": ligne["quantite_vendue"], "prix": ligne["prix_vente"],
            "recette": ligne["recette"], "cout": ligne["cout_achat"],
            "benefice": ligne["benefice_brut"],
            "veille_incomplete": ligne["veille_incomplete"],
        })
    for ligne in rapport["lignes"]:
        if ligne["boisson_id"] not in ids_actifs:   # boisson archivée
            lignes.append({
                "nom": ligne["nom"], "veille": None, "ajoute": None,
                "total": None, "reste": ligne["stock_restant"],
                "cloture": True, "vendu": ligne["quantite_vendue"],
                "prix": ligne["prix_vente"], "recette": ligne["recette"],
                "cout": ligne["cout_achat"], "benefice": ligne["benefice_brut"],
                "veille_incomplete": False,
            })
    return lignes, rapport


def rapport_journalier(date_jour):
    """Crée le PDF de la journée et retourne son chemin."""
    exiger("rapports")
    jour = _analyser(date_jour)
    if date_jour > aujourd_hui():
        raise ErreurMetier("La date ne peut pas être dans le futur.")
    lignes, rapport = lignes_du_jour(date_jour)
    depenses_jour = depenses.lister(date_jour, date_jour)

    doc = pdf.DocumentPDF(paysage=True, pied=_pied())
    doc.entete("RAPPORT JOURNALIER", f"Journée du {_libelle_jour(jour)}",
               config.NOM_APPLICATION)

    doc.section("Détail par boisson")
    lignes_tableau = []
    for ligne in lignes:
        if ligne["cloture"]:
            benefice = (_nombre(ligne["benefice"]), _couleur(ligne["benefice"]))
            fin = [ligne["reste"], ligne["vendu"], _nombre(ligne["prix"]),
                   _nombre(ligne["recette"]), _nombre(ligne["cout"]), benefice]
        else:
            fin = [TIRET, TIRET, _nombre(ligne["prix"]), TIRET, TIRET, TIRET]
        debut = [ligne["nom"]] + [TIRET if ligne[cle] is None else ligne[cle]
                                  for cle in ("veille", "ajoute", "total")]
        lignes_tableau.append(debut + fin)

    cloturees = [ligne for ligne in lignes if ligne["cloture"]]
    total_recette = sum(ligne["recette"] for ligne in cloturees)
    total_cout = sum(ligne["cout"] for ligne in cloturees)
    total_vendu = sum(ligne["vendu"] for ligne in cloturees)
    total_benefice = total_recette - total_cout
    doc.tableau(
        [("Boisson", 22, "g"), ("Reste veille (A)", 10, "d"),
         ("Ajouté (B)", 9, "d"), ("Total A+B", 9, "d"), ("Reste", 8, "d"),
         ("Vendu", 8, "d"), ("Prix vente", 10, "d"), ("Recette (FC)", 12, "d"),
         ("Coût (FC)", 12, "d"), ("Bénéfice (FC)", 12, "d")],
        lignes_tableau,
        total=["TOTAL", "", "", "", "", total_vendu, "", _nombre(total_recette),
               _nombre(total_cout), (_nombre(total_benefice),
                                     _couleur(total_benefice))])

    manquantes = [ligne["nom"] for ligne in lignes if not ligne["cloture"]]
    if manquantes:
        doc.paragraphe("Attention : le reste du soir n'est pas saisi pour : "
                       + ", ".join(manquantes) + ". Ces boissons ne sont pas "
                       "comptées dans les bénéfices.", couleur=pdf.ROUGE)
    if any(ligne["veille_incomplete"] for ligne in lignes):
        doc.paragraphe("Remarque : le reste de la veille n'était pas saisi "
                       "pour certaines boissons, le report (A) est estimé.")

    total_depenses = sum(d["montant"] for d in depenses_jour)
    net = total_benefice - total_depenses
    doc.section("Résultat de la journée")
    doc.resume([
        ("Recette totale", _nombre(total_recette) + " FC", False, pdf.NOIR),
        ("Coût d'achat des boissons vendues", _nombre(total_cout) + " FC",
         False, pdf.NOIR),
        ("Bénéfice brut", _nombre(total_benefice) + " FC", True,
         _couleur(total_benefice) if total_benefice < 0 else pdf.VERT),
        ("Dépenses du jour", _nombre(total_depenses) + " FC", False, pdf.NOIR),
        ("Bénéfice net", _nombre(net) + " FC", True,
         pdf.ROUGE if net < 0 else pdf.VERT),
    ])

    arrivages = []
    for ligne in journalier.lister(date_jour):
        for ajout in journalier.ajouts_du_jour(date_jour, ligne["boisson_id"]):
            arrivages.append([ligne["nom"], (ajout["date_ajout"] or "")[11:16],
                              ajout["casiers"], ajout["quantite"],
                              ajout["operateur"] or ""])
    if arrivages:
        doc.section("Arrivages de la journée")
        doc.tableau([("Boisson", 30, "g"), ("Heure", 10, "c"),
                     ("Casiers", 12, "d"), ("Bouteilles (total)", 16, "d"),
                     ("Saisi par", 20, "g")], arrivages)

    if depenses_jour:
        doc.section("Dépenses de la journée")
        doc.tableau([("Libellé", 40, "g"), ("Catégorie", 25, "g"),
                     ("Montant (FC)", 15, "d")],
                    [[d["libelle"], d["categorie"] or "", _nombre(d["montant"])]
                     for d in depenses_jour],
                    total=["TOTAL", "", _nombre(total_depenses)])

    chemin = _chemin(f"rapport_journalier_{date_jour}.pdf")
    doc.enregistrer(chemin)
    return chemin


# --------------------------------------------------------------------------
# Rapport hebdomadaire
# --------------------------------------------------------------------------
def rapport_hebdomadaire(date_jour):
    """Crée le PDF de la semaine (lundi-dimanche) contenant la date."""
    exiger("rapports")
    lundi, dimanche = semaine_de(date_jour)
    jours = [_analyser(lundi) + timedelta(days=i) for i in range(7)]
    semaine = journalier.rapport_periode(lundi, dimanche)

    doc = pdf.DocumentPDF(paysage=False, pied=_pied())
    doc.entete("RAPPORT HEBDOMADAIRE",
               f"Semaine du {_libelle_jour(jours[0])} au {_libelle_jour(jours[6])}",
               config.NOM_APPLICATION)

    doc.section("Résultat par jour")
    lignes_jours, jours_saisis = [], 0
    for jour in jours:
        rapport = journalier.rapport(jour.isoformat())
        a_des_ventes = bool(rapport["lignes"])
        if not a_des_ventes and rapport["total_depenses"] == 0:
            lignes_jours.append([_libelle_jour(jour)] + [TIRET] * 6)
            continue
        jours_saisis += 1 if a_des_ventes else 0
        brut, net = rapport["benefice_brut"], rapport["benefice_net"]
        lignes_jours.append([
            _libelle_jour(jour), rapport["nb_vendus"],
            _nombre(rapport["total_recette"]), _nombre(rapport["total_cout"]),
            (_nombre(brut), _couleur(brut)), _nombre(rapport["total_depenses"]),
            (_nombre(net), _couleur(net))])
    doc.tableau(
        [("Jour", 26, "g"), ("Vendu", 9, "d"), ("Recette", 14, "d"),
         ("Coût", 13, "d"), ("Bénéfice brut", 14, "d"), ("Dépenses", 12, "d"),
         ("Bénéfice net", 14, "d")],
        lignes_jours,
        total=["TOTAL SEMAINE", semaine["nb_vendus"],
               _nombre(semaine["total_recette"]), _nombre(semaine["total_cout"]),
               (_nombre(semaine["benefice_brut"]),
                _couleur(semaine["benefice_brut"])),
               _nombre(semaine["total_depenses"]),
               (_nombre(semaine["benefice_net"]),
                _couleur(semaine["benefice_net"]))])

    doc.section("Résultat par boisson")
    doc.tableau(
        [("Boisson", 30, "g"), ("Vendu", 10, "d"), ("Recette (FC)", 18, "d"),
         ("Coût (FC)", 18, "d"), ("Bénéfice (FC)", 18, "d")],
        [[ligne["nom"], ligne["quantite_vendue"], _nombre(ligne["recette"]),
          _nombre(ligne["cout_achat"]),
          (_nombre(ligne["benefice_brut"]), _couleur(ligne["benefice_brut"]))]
         for ligne in semaine["lignes"]],
        total=["TOTAL", semaine["nb_vendus"], _nombre(semaine["total_recette"]),
               _nombre(semaine["total_cout"]),
               (_nombre(semaine["benefice_brut"]),
                _couleur(semaine["benefice_brut"]))])

    net = semaine["benefice_net"]
    doc.section("Résultat de la semaine")
    resume = [
        ("Recette totale", _nombre(semaine["total_recette"]) + " FC", False,
         pdf.NOIR),
        ("Coût d'achat des boissons vendues",
         _nombre(semaine["total_cout"]) + " FC", False, pdf.NOIR),
        ("Bénéfice brut", _nombre(semaine["benefice_brut"]) + " FC", True,
         pdf.ROUGE if semaine["benefice_brut"] < 0 else pdf.VERT),
        ("Dépenses de la semaine", _nombre(semaine["total_depenses"]) + " FC",
         False, pdf.NOIR),
        ("Bénéfice net", _nombre(net) + " FC", True,
         pdf.ROUGE if net < 0 else pdf.VERT),
        ("Jours avec ventes saisies", f"{jours_saisis} / 7", False, pdf.NOIR),
    ]
    if semaine["lignes"]:
        meilleure = max(semaine["lignes"], key=lambda x: x["quantite_vendue"])
        resume.append(("Boisson la plus vendue",
                       f"{meilleure['nom']} ({meilleure['quantite_vendue']})",
                       False, pdf.NOIR))
    doc.resume(resume)

    chemin = _chemin(f"rapport_hebdomadaire_{lundi}_au_{dimanche}.pdf")
    doc.enregistrer(chemin)
    return chemin
