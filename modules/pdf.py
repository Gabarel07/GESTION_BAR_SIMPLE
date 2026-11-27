"""Mini-générateur de PDF (A4, texte et tableaux), sans aucune dépendance.

Utilise les polices standard Helvetica / Helvetica-Bold (accents français
inclus) : rien à installer, y compris dans le .exe.
"""
import unicodedata
import zlib

LARGEUR_A4, HAUTEUR_A4 = 595.28, 841.89

BLEU = (0.10, 0.25, 0.45)
BLEU_CLAIR = (0.88, 0.92, 0.97)
GRIS_CLAIR = (0.95, 0.95, 0.95)
GRIS = (0.45, 0.45, 0.45)
NOIR = (0, 0, 0)
BLANC = (1, 1, 1)
VERT = (0.05, 0.50, 0.20)
ROUGE = (0.75, 0.10, 0.10)

# Largeurs des caractères ASCII 32..126 (en 1/1000 de la taille de police)
_NORMAL = dict(zip(map(chr, range(32, 127)), [
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
    1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
    333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
    556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]))
_GRAS = dict(zip(map(chr, range(32, 127)), [
    278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611,
    975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556,
    333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
    611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584]))
_SPECIAUX = {"’": 278, "—": 1000, "–": 556, "×": 584, "°": 400, "«": 556,
             "»": 556, "…": 1000, "œ": 944, "Œ": 1000}


def largeur_texte(texte, taille, gras=False):
    """Largeur approximative d'un texte, en points."""
    table = _GRAS if gras else _NORMAL
    total = 0
    for caractere in texte:
        if caractere in table:
            total += table[caractere]
        elif caractere in _SPECIAUX:
            total += _SPECIAUX[caractere]
        else:  # lettre accentuée : même largeur que la lettre de base
            base = unicodedata.normalize("NFD", caractere)[0]
            total += table.get(base, 556)
    return total * taille / 1000


def _echapper(texte):
    octets = texte.encode("cp1252", "replace")
    return (octets.replace(b"\\", b"\\\\").replace(b"(", b"\\(")
            .replace(b")", b"\\)"))


class DocumentPDF:
    MARGE = 36

    def __init__(self, paysage=False, pied=""):
        if paysage:
            self.largeur, self.hauteur = HAUTEUR_A4, LARGEUR_A4
        else:
            self.largeur, self.hauteur = LARGEUR_A4, HAUTEUR_A4
        self.pied = pied
        self.pages = []
        self._nouvelle_page()

    @property
    def largeur_utile(self):
        return self.largeur - 2 * self.MARGE

    def _nouvelle_page(self):
        self._cmds = []
        self.pages.append(self._cmds)
        self.y = self.hauteur - self.MARGE

    def _saut_si_besoin(self, hauteur):
        """Passe à une nouvelle page s'il ne reste pas assez de place."""
        if self.y - hauteur < self.MARGE + 24:
            self._nouvelle_page()
            return True
        return False

    # ------------------------------------------------------------------
    # Primitives
    # ------------------------------------------------------------------
    def texte(self, x, y, texte, taille=9, gras=False, couleur=NOIR, align="g",
              cmds=None):
        largeur = largeur_texte(texte, taille, gras)
        if align == "d":
            x -= largeur
        elif align == "c":
            x -= largeur / 2
        police = b"/F2" if gras else b"/F1"
        commande = (b"BT %s %.2f Tf %.3f %.3f %.3f rg %.2f %.2f Td (%s) Tj ET"
                    % (police, taille, couleur[0], couleur[1], couleur[2],
                       x, y, _echapper(texte)))
        (self._cmds if cmds is None else cmds).append(commande)

    def rectangle(self, x, y, largeur, hauteur, fond=None, bordure=None,
                  epaisseur=0.5):
        """Rectangle ; (x, y) est le coin inférieur gauche."""
        morceaux = [b"q"]
        if fond:
            morceaux.append(b"%.3f %.3f %.3f rg" % fond)
        if bordure:
            morceaux.append(b"%.3f %.3f %.3f RG %.2f w" % (*bordure, epaisseur))
        morceaux.append(b"%.2f %.2f %.2f %.2f re" % (x, y, largeur, hauteur))
        morceaux.append(b"B" if fond and bordure else b"f" if fond else b"S")
        morceaux.append(b"Q")
        self._cmds.append(b" ".join(morceaux))

    def ligne(self, x1, y1, x2, y2, couleur=GRIS, epaisseur=0.5, cmds=None):
        (self._cmds if cmds is None else cmds).append(
            b"q %.3f %.3f %.3f RG %.2f w %.2f %.2f m %.2f %.2f l S Q"
            % (couleur[0], couleur[1], couleur[2], epaisseur, x1, y1, x2, y2))

    # ------------------------------------------------------------------
    # Éléments de mise en page
    # ------------------------------------------------------------------
    def entete(self, titre, sous_titre="", droite=""):
        hauteur = 46
        self.rectangle(self.MARGE, self.y - hauteur, self.largeur_utile,
                       hauteur, fond=BLEU)
        self.texte(self.MARGE + 12, self.y - 20, titre, 15, True, BLANC)
        self.texte(self.MARGE + 12, self.y - 36, sous_titre, 9.5, False, BLANC)
        if droite:
            self.texte(self.largeur - self.MARGE - 12, self.y - 36, droite, 8.5,
                       False, BLANC, align="d")
        self.y -= hauteur + 16

    def section(self, titre):
        self._saut_si_besoin(50)
        self.texte(self.MARGE, self.y - 11, titre, 11, True, BLEU)
        self.ligne(self.MARGE, self.y - 16, self.largeur - self.MARGE,
                   self.y - 16, BLEU, 0.8)
        self.y -= 26

    def paragraphe(self, texte, taille=8.5, couleur=GRIS):
        """Texte sur plusieurs lignes (retour à la ligne automatique)."""
        mots, ligne = texte.split(), ""
        lignes = []
        for mot in mots:
            essai = f"{ligne} {mot}".strip()
            if largeur_texte(essai, taille) > self.largeur_utile and ligne:
                lignes.append(ligne)
                ligne = mot
            else:
                ligne = essai
        if ligne:
            lignes.append(ligne)
        for ligne in lignes:
            self._saut_si_besoin(taille + 4)
            self.texte(self.MARGE, self.y - taille, ligne, taille, False, couleur)
            self.y -= taille + 4
        self.y -= 6

    def resume(self, lignes, largeur=330):
        """Encadré « libellé ........ valeur » : (libellé, valeur, gras, couleur)."""
        hauteur_ligne = 17
        self._saut_si_besoin(hauteur_ligne * len(lignes) + 8)
        x0 = self.MARGE
        for i, (libelle, valeur, gras, couleur) in enumerate(lignes):
            bas = self.y - hauteur_ligne
            if gras:
                self.rectangle(x0, bas, largeur, hauteur_ligne, fond=BLEU_CLAIR)
            self.texte(x0 + 6, bas + 5, libelle, 9.5, gras)
            self.texte(x0 + largeur - 6, bas + 5, valeur, 9.5, True, couleur,
                       align="d")
            self.ligne(x0, bas, x0 + largeur, bas, (0.8, 0.8, 0.8), 0.4)
            self.y = bas
        self.y -= 12

    def _tronquer(self, texte, largeur, taille, gras):
        if largeur_texte(texte, taille, gras) <= largeur:
            return texte
        while texte and largeur_texte(texte + "…", taille, gras) > largeur:
            texte = texte[:-1]
        return texte + "…"

    def _cellule(self, x, bas, largeur, hauteur, texte, align, taille, gras,
                 couleur):
        texte = self._tronquer(str(texte), largeur - 8, taille, gras)
        base = bas + (hauteur - taille) / 2 + 1.5
        if align == "d":
            self.texte(x + largeur - 4, base, texte, taille, gras, couleur, "d")
        elif align == "c":
            self.texte(x + largeur / 2, base, texte, taille, gras, couleur, "c")
        else:
            self.texte(x + 4, base, texte, taille, gras, couleur)

    def tableau(self, colonnes, lignes, total=None, taille=8, hauteur_ligne=15):
        """colonnes : [(titre, largeur relative, 'g'|'d'|'c')].
        lignes : listes de textes ; une cellule peut être (texte, couleur).
        total : ligne de totaux facultative (en gras)."""
        somme = sum(c[1] for c in colonnes)
        largeurs = [self.largeur_utile * c[1] / somme for c in colonnes]

        def dessiner_entete():
            self.rectangle(self.MARGE, self.y - hauteur_ligne,
                           self.largeur_utile, hauteur_ligne, fond=BLEU)
            x = self.MARGE
            for (titre, _, align), largeur in zip(colonnes, largeurs):
                self._cellule(x, self.y - hauteur_ligne, largeur, hauteur_ligne,
                              titre, align, taille, True, BLANC)
                x += largeur
            self.y -= hauteur_ligne

        def dessiner_ligne(cellules, fond, gras):
            bas = self.y - hauteur_ligne
            if fond:
                self.rectangle(self.MARGE, bas, self.largeur_utile,
                               hauteur_ligne, fond=fond)
            x = self.MARGE
            for (_, _, align), largeur, cellule in zip(colonnes, largeurs,
                                                       cellules):
                texte, couleur = (cellule if isinstance(cellule, tuple)
                                  else (cellule, NOIR))
                self._cellule(x, bas, largeur, hauteur_ligne, texte, align,
                              taille, gras, couleur)
                x += largeur
            self.ligne(self.MARGE, bas, self.MARGE + self.largeur_utile, bas,
                       (0.85, 0.85, 0.85), 0.3)
            self.y = bas

        self._saut_si_besoin(hauteur_ligne * 3)
        dessiner_entete()
        for i, cellules in enumerate(lignes):
            if self._saut_si_besoin(hauteur_ligne):
                dessiner_entete()
            dessiner_ligne(cellules, GRIS_CLAIR if i % 2 else None, False)
        if total:
            if self._saut_si_besoin(hauteur_ligne):
                dessiner_entete()
            dessiner_ligne(total, BLEU_CLAIR, True)
            self.ligne(self.MARGE, self.y + hauteur_ligne,
                       self.MARGE + self.largeur_utile, self.y + hauteur_ligne,
                       BLEU, 0.8)
        self.y -= 14

    # ------------------------------------------------------------------
    # Fichier
    # ------------------------------------------------------------------
    def octets(self):
        nombre = len(self.pages)
        contenus = []
        for numero, commandes in enumerate(self.pages, 1):
            pied = []
            self.ligne(self.MARGE, self.MARGE - 4, self.largeur - self.MARGE,
                       self.MARGE - 4, (0.8, 0.8, 0.8), 0.5, cmds=pied)
            self.texte(self.MARGE, self.MARGE - 16, self.pied, 7.5, False, GRIS,
                       cmds=pied)
            self.texte(self.largeur - self.MARGE, self.MARGE - 16,
                       f"Page {numero} / {nombre}", 7.5, False, GRIS, "d",
                       cmds=pied)
            contenus.append(b"\n".join(commandes + pied))

        objets = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [" + b" ".join(
                b"%d 0 R" % (5 + 2 * i) for i in range(nombre))
            + b"] /Count %d >>" % nombre,
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
            b"/Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold "
            b"/Encoding /WinAnsiEncoding >>",
        ]
        for i, contenu in enumerate(contenus):
            objets.append(
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] "
                b"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                b"/Contents %d 0 R >>" % (self.largeur, self.hauteur, 6 + 2 * i))
            compresse = zlib.compress(contenu)
            objets.append(b"<< /Length %d /Filter /FlateDecode >>\nstream\n"
                          % len(compresse) + compresse + b"\nendstream")

        sortie = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        decalages = []
        for numero, corps in enumerate(objets, 1):
            decalages.append(len(sortie))
            sortie += b"%d 0 obj\n" % numero + corps + b"\nendobj\n"
        debut_xref = len(sortie)
        sortie += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objets) + 1)
        for decalage in decalages:
            sortie += b"%010d 00000 n \n" % decalage
        sortie += (b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
                   % (len(objets) + 1, debut_xref))
        return bytes(sortie)

    def enregistrer(self, chemin):
        with open(chemin, "wb") as fichier:
            fichier.write(self.octets())
