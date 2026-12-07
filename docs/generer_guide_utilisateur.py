# -*- coding: utf-8 -*-
"""
Génère les guides utilisateurs ANaTT (.docx) à partir du contenu ci-dessous :
  - Guide-Utilisateur-ANaTT.docx        : guide de l'application (tous les profils) ;
  - Guide-Agent-Preuves-de-Mission.docx : guide de l'agent bénéficiaire, sans compte,
    pour le portail public de dépôt des preuves de mission (/preuve) ;
  - fiches-reflexes/Fiche-reflexe-*.docx : une fiche de 2 à 4 pages par profil
    (gestionnaire OM, contrôleur, DAF, DG, agent financier, administrateur).

Usage :
    python docs/generer_guide_utilisateur.py
Dépendance :
    pip install python-docx

Le contenu reflète l'implémentation réelle de l'application (rôles, workflows,
barème, statuts). Les figures sont les captures de l'application réelle
(docs/ecrans/, produites par docs/capturer_ecrans.cjs). À régénérer après toute
évolution fonctionnelle majeure.
"""
import os
from datetime import date
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ICI = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(ICI, "logoannat.png")
SORTIE = os.path.join(ICI, "Guide-Utilisateur-ANaTT.docx")
SORTIE_AGENT = os.path.join(ICI, "Guide-Agent-Preuves-de-Mission.docx")

# Couleurs de la charte ANaTT
VERT = RGBColor(0x1D, 0x9E, 0x4F)
VERT_FONCE = RGBColor(0x0A, 0x3D, 0x1F)
OR = RGBColor(0xB8, 0x89, 0x1A)
ROUGE = RGBColor(0xCE, 0x11, 0x26)
GRIS = RGBColor(0x4B, 0x55, 0x63)
BLANC = RGBColor(0xFF, 0xFF, 0xFF)

def nouveau_document():
    """Document vierge aux styles de la charte. Les fonctions ci-dessous écrivent dans le `doc` global."""
    d = Document()
    normal = d.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    for i, taille in [(1, 18), (2, 14), (3, 12)]:
        s = d.styles[f"Heading {i}"]
        s.font.name = "Calibri"
        s.font.size = Pt(taille)
        s.font.bold = True
        s.font.color.rgb = VERT if i == 1 else (VERT_FONCE if i == 2 else OR)
    return d


doc = nouveau_document()


def shade(cell, hexa):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:fill"), hexa)
    tcPr.append(sh)


def set_cell_text(cell, texte, bold=False, color=None, size=10, align=None):
    cell.text = ""
    p = cell.paragraphs[0]
    if align:
        p.alignment = align
    run = p.add_run(texte)
    run.bold = bold
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = color


def flag_bar():
    """Barre tricolore (vert / or / rouge) sur toute la largeur."""
    t = doc.add_table(rows=1, cols=3)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for cell, couleur in zip(t.rows[0].cells, ["1D9E4F", "D4A843", "CE1126"]):
        shade(cell, couleur)
        cell.paragraphs[0].add_run(" ").font.size = Pt(2)
    for cell in t.rows[0].cells:
        cell.width = Cm(5.6)


# Numérotation des étapes : chaque titre ouvre une nouvelle procédure, dont les
# étapes repartent à 1 (sinon « List Number » continue sur tout le document).
_liste_etapes = None


def _titre(t, niveau):
    global _liste_etapes
    _liste_etapes = None
    doc.add_heading(t, level=niveau)


def h1(t): _titre(t, 1)
def h2(t): _titre(t, 2)
def h3(t): _titre(t, 3)


def para(t, bold=False, italic=False, color=None):
    p = doc.add_paragraph()
    r = p.add_run(t)
    r.bold = bold
    r.italic = italic
    if color:
        r.font.color.rgb = color
    return p


def bullet(t):
    doc.add_paragraph(t, style="List Bullet")


def etape(t):
    global _liste_etapes
    p = doc.add_paragraph(t, style="List Number")
    if _liste_etapes is None:
        # Nouvelle instance de la liste numérotée du style, redémarrée à 1.
        numbering = doc.part.numbering_part.element
        num_style = doc.styles["List Number"].element.pPr.numPr.numId.val
        abstrait = numbering.num_having_numId(num_style).abstractNumId.val
        num = numbering.add_num(abstrait)
        num.add_lvlOverride(ilvl=0).add_startOverride(1)
        _liste_etapes = num.numId
    numPr = p._p.get_or_add_pPr().get_or_add_numPr()
    numPr.get_or_add_ilvl().val = 0
    numPr.get_or_add_numId().val = _liste_etapes


def encadre(titre, t):
    """Petit encadré coloré (note / attention)."""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.rows[0].cells[0]
    shade(cell, "EDFAF2")
    cell.width = Cm(16.8)
    p = cell.paragraphs[0]
    r = p.add_run(titre + " : ")
    r.bold = True
    r.font.color.rgb = VERT_FONCE
    r.font.size = Pt(10)
    r2 = p.add_run(t)
    r2.font.size = Pt(10)
    doc.add_paragraph()


ECRANS = os.path.join(ICI, "ecrans")


def capture(nom, legende):
    """Capture de l'écran réel (docs/ecrans, produite par capturer_ecrans.cjs), avec sa légende."""
    chemin = os.path.join(ECRANS, f"{nom}.jpg")
    if not os.path.exists(chemin):
        print(f"  capture absente, ignorée : {nom}.jpg")
        return
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(chemin, width=Cm(16))
    leg = doc.add_paragraph(); leg.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = leg.add_run(f"Figure — {legende}"); run.italic = True; run.font.size = Pt(9); run.font.color.rgb = GRIS


def tableau(entetes, lignes, largeurs=None):
    t = doc.add_table(rows=1, cols=len(entetes))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.style = "Table Grid"
    for j, e in enumerate(entetes):
        c = t.rows[0].cells[j]
        shade(c, "1D9E4F")
        set_cell_text(c, e, bold=True, color=BLANC, size=10)
    for ligne in lignes:
        cells = t.add_row().cells
        for j, val in enumerate(ligne):
            set_cell_text(cells[j], str(val), size=10)
    if largeurs:
        # Largeurs fixes : sur les cellules (Word) ET sur la grille du tableau,
        # que LibreOffice lit seule — sinon les colonnes y restent égales.
        t.autofit = False
        for j, w in enumerate(largeurs):
            t.columns[j].width = Cm(w)
        for row in t.rows:
            for j, w in enumerate(largeurs):
                row.cells[j].width = Cm(w)
    doc.add_paragraph()
    return t


def toc():
    """Champ Sommaire Word (se met à jour à l'ouverture : F9 / Mettre à jour les champs)."""
    p = doc.add_paragraph()
    run = p.add_run()
    fldChar = OxmlElement("w:fldChar"); fldChar.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-3" \\h \\z \\u'
    fld2 = OxmlElement("w:fldChar"); fld2.set(qn("w:fldCharType"), "separate")
    t = OxmlElement("w:t"); t.text = "Faites un clic droit ici puis « Mettre à jour les champs » pour générer le sommaire."
    fld3 = OxmlElement("w:fldChar"); fld3.set(qn("w:fldCharType"), "end")
    for el in (fldChar, instr, fld2, t, fld3):
        run._r.append(el)


# =========================================================================
# PAGE DE GARDE
# =========================================================================
flag_bar()
doc.add_paragraph()
if os.path.exists(LOGO):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(LOGO, width=Cm(6))
doc.add_paragraph()

t = doc.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = t.add_run("Guide Utilisateur"); r.bold = True; r.font.size = Pt(30); r.font.color.rgb = VERT

s = doc.add_paragraph(); s.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = s.add_run("Système de Gestion des Ordres de Mission"); r.font.size = Pt(15); r.font.color.rgb = GRIS

s = doc.add_paragraph(); s.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = s.add_run("ANaTT — Agence Nationale des Transports Terrestres\nRépublique du Bénin")
r.font.size = Pt(12); r.font.color.rgb = GRIS

for _ in range(6):
    doc.add_paragraph()
m = doc.add_paragraph(); m.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = m.add_run("Version 1.5.0  •  Décembre 2026"); r.bold = True; r.font.color.rgb = OR
m = doc.add_paragraph(); m.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = m.add_run("Document destiné aux utilisateurs de l'application"); r.italic = True; r.font.size = Pt(10); r.font.color.rgb = GRIS
doc.add_page_break()

# =========================================================================
# SOMMAIRE
# =========================================================================
h1("Sommaire")
toc()
doc.add_page_break()

# =========================================================================
# NOUVEAUTÉS
# =========================================================================
h1("Nouveautés de la version 1.5 (décembre 2026)")
para("Cette version subordonne le paiement du reliquat à la preuve que la mission a eu lieu, et empêche "
     "quiconque de signer, payer ou justifier un dossier dont il est lui-même bénéficiaire. Les changements "
     "visibles pour les utilisateurs sont résumés ci-dessous, avec le chapitre où ils sont détaillés. Les "
     "nouveautés des versions précédentes sont intégrées aux chapitres.")
tableau(
    ["Domaine", "Ce qui change", "Chapitre"],
    [
        ["Preuves de mission", "Le reliquat n'est payé qu'après le dépôt d'une preuve (attestation V-SEMO, compte "
         "rendu, photos) ACCEPTÉE par la comptabilité. L'avance n'est pas concernée.", "9.6"],
        ["Portail agent", "Chaque agent dépose lui-même ses preuves sur une page publique, sans compte, avec la "
         "référence de son OM et son matricule, et y suit son reliquat étape par étape. Un guide séparé lui est "
         "destiné : « Guide de l'agent — Preuves de mission ».", "9.6"],
        ["PDF de l'OM", "Un encadré rappelle à l'agent l'adresse du portail, sa référence et la règle du reliquat.", "6.2"],
        ["Écran « Preuves de mission »", "Nouvel écran du menu Finances : file de vérification, aperçu et impression "
         "des pièces, contrôles automatiques, acceptation ou refus motivé. Droit « Paiements — preuves », "
         "donné par défaut à l'agent financier.", "9.6"],
        ["Fiche de l'OM", "Bloc « Preuves de mission » : statut du reliquat, pièces déposées, dépôt au guichet "
         "pour l'agent qui remet ses pièces sur papier ou par e-mail.", "6.2, 9.6"],
        ["État des reliquats", "Il ne retient que les OM justifiés ; les autres sont listés à part (« écarté(s) faute "
         "de preuve acceptée »). Il se met à jour seul à chaque acceptation tant qu'il est en brouillon, et joint "
         "le bordereau des pièces (A-1, A-2…) ; « Imprimer l'état + preuves » produit un seul PDF.", "7.1, 7.3"],
        ["Ordre des tranches", "Un reliquat n'entre dans un fichier de paiement qu'une fois l'avance du même OM "
         "versée (lot d'avance confirmé). L'aperçu de génération signale les reliquats retenus.", "9, 9.1"],
        ["État général", "Le document de clôture montre l'exécution du paiement : colonne « Payé le », versé à ce "
         "jour, reste à payer et liste des lots confirmés.", "7.3"],
        ["Signataire non bénéficiaire", "Une personne ne contrôle, ne vise ni ne valide un état dont elle est "
         "bénéficiaire, ni ne valide son propre OM — même avec un compte super administrateur.", "2.3, 7.2"],
        ["Payeur non bénéficiaire", "L'agent financier ne génère ni ne confirme un lot où il est payé, et ne constate "
         "pas son propre recouvrement : l'écran de génération l'annonce et grise le bouton.", "2.3, 9.1, 9.5"],
        ["Vérificateur non bénéficiaire", "Personne n'accepte, ne refuse ni ne supprime la preuve de son propre OM.",
         "2.3, 9.6"],
        ["Fiche agent d'un compte", "Un compte peut être rattaché à la fiche agent de son titulaire (création du compte "
         "ou « Modifier le compte ») : c'est ce rattachement qui fait jouer les trois règles ci-dessus.", "13.1"],
        ["Amendement", "Pour un OM réparti sur plusieurs types de prise en charge, « Amender » propose un champ de "
         "jours par type (et non plus un seul nombre).", "6.3"],
        ["Lot corrigé", "À la confirmation d'un lot, seuls les versements présents dans le fichier déposé passent "
         "CONFIRMÉ : un versement retiré du fichier lors d'une régénération reste à payer.", "9.3"],
        ["Journal d'audit", "Les décisions sur les preuves y figurent ; revenir sur une décision (preuve refusée puis "
         "acceptée, ou l'inverse) est signalé « Revient sur une décision », avec la décision annulée. Le filtre "
         "« Actions » propose aussi les connexions échouées, changements de mot de passe et restaurations.", "12"],
    ],
    largeurs=[3.6, 11.0, 2.2],
)
doc.add_page_break()

# =========================================================================
# 1. PRÉSENTATION
# =========================================================================
h1("1. Présentation de l'application")
para("L'application ANaTT de gestion des ordres de mission permet de retranscrire les ordres de "
     "mission (OM) émis par SEMO, de calculer les indemnités (per diem) selon le barème officiel, "
     "puis de générer les fichiers de paiement Mobile Money à déposer sur les plateformes MTN et Moov.")
encadre("Périmètre important",
        "L'application NE crée PAS les ordres de mission (c'est SEMO qui les émet) et NE réalise PAS "
        "les paiements (effectués sur les plateformes MTN / Moov). Elle RETRANSCRIT les OM puis GÉNÈRE "
        "les fichiers de paiement. La confirmation d'un paiement est manuelle, après dépôt réussi.")

h2("1.1 Cycle de vie en bref")
para("Le parcours complet d'un dossier suit toujours la même séquence. Le paiement se fait en DEUX "
     "temps — d'abord les avances, puis les reliquats — et chaque tranche a son propre état de paiement "
     "et son propre circuit de validation :")
etape("SEMO émet les ordres de mission (hors application).")
etape("Un gestionnaire retranscrit les OM dans l'application, regroupés par mission.")
etape("Le système calcule le per diem (catégorie × zone × type de prise en charge × nombre de jours).")
etape("Le gestionnaire établit le récapitulatif de l'ÉTAT DES AVANCES (brouillon).")
etape("Contrôleur → visa DAF → validation DG sur l'état des avances.")
etape("La validation du DG arrête l'état des avances, rend les OM VALIDE et ouvre les fichiers d'AVANCE.")
etape("L'agent financier génère et dépose les fichiers d'avance (.txt MTN / .xlsx Moov), puis les confirme.")
etape("Au retour de mission, chaque agent dépose sa PREUVE DE MISSION (attestation V-SEMO, compte rendu, photos) "
      "sur le portail agent ; la comptabilité la vérifie et l'accepte ou la refuse.")
etape("Une fois l'état des avances validé, le gestionnaire établit l'ÉTAT DES RELIQUATS, qui ne retient que les OM "
      "justifiés par une preuve acceptée, et suit le même circuit.")
etape("La validation de l'état des reliquats ouvre les fichiers de RELIQUAT (pour les OM dont l'avance est versée), "
      "générés, déposés puis confirmés.")
encadre("Ce qui est validé, c'est l'état — et il y en a deux",
        "La validation ne se fait pas ordre par ordre. Chaque mission possède DEUX états de paiement : "
        "l'état des AVANCES puis l'état des RELIQUATS. Chacun passe le circuit contrôle → visa DAF → "
        "validation DG et ouvre les fichiers de SA tranche. L'état des reliquats ne peut être établi "
        "qu'une fois l'état des avances validé. Les OM, eux, conservent le statut sous lequel ils ont été "
        "retranscrits depuis SEMO jusqu'à la validation de l'état des avances, qui les rend payables.")

h2("1.2 Notions clés")
bullet("Mission : un événement (atelier, supervision…) qui regroupe plusieurs ordres de mission.")
bullet("Ordre de mission (OM) : 1 enregistrement = 1 bénéficiaire. Sa référence SEMO est unique.")
bullet("État de paiement : le document récapitulatif d'une TRANCHE d'une mission (deux par mission : "
       "l'état des avances puis l'état des reliquats), numéroté à la main, qui porte le circuit de "
       "validation et les signatures du DAF et du Directeur Général.")
bullet("CAV (conducteur de véhicule administratif) : bénéficiaire à part entière, payé selon SA catégorie.")
bullet("Per diem : indemnité journalière, répartie en AVANCE (70 % par défaut) et RELIQUAT (le reste). "
       "La part de l'avance est paramétrable par le SUPER_ADMIN.")
bullet("Versement : une tranche (AVANCE ou RELIQUAT) d'un OM, pour un opérateur donné.")
bullet("Lot de paiement : 1 mission × 1 tranche × 1 opérateur = 1 fichier généré. Un lot "
       "« complémentaire » peut s'y ajouter pour les versements devenus payables après sa confirmation.")
bullet("Amendement (avenant) : ajustement des jours facturés d'un OM après paiement de l'avance ; "
       "l'avance est figée et seul le reliquat absorbe l'écart (voir chapitre 6.3).")
bullet("Trop-perçu (régularisation) : reliquat devenu négatif après un amendement à la baisse ; il est "
       "récupéré par retenue sur salaire, jamais par Mobile Money (voir chapitre 9.5).")
bullet("Preuve de mission : pièce attestant que la mission a eu lieu (attestation V-SEMO, compte rendu signé, "
       "photos). Le reliquat d'un OM n'est payé qu'avec au moins une preuve ACCEPTÉE (voir chapitre 9.6).")
bullet("Portail agent : page publique, sans compte, où l'agent dépose ses preuves avec la référence de son OM et "
       "son matricule, puis suit son reliquat.")

# =========================================================================
# 2. RÔLES ET PERMISSIONS
# =========================================================================
h1("2. Rôles et accès")
para("Chaque utilisateur possède un profil qui détermine ce qu'il peut voir et faire. Le menu et les "
     "boutons s'adaptent automatiquement aux droits de l'utilisateur connecté.")
tableau(
    ["Profil", "Rôle principal"],
    [
        ["SUPER_ADMIN", "Accès total. Seul à gérer les super administrateurs et les paramètres système."],
        ["ADMIN", "Utilisateurs (hors super admins), référentiels, barème, audit. Supervise sans exécuter les paiements."],
        ["GESTIONNAIRE_OM", "Retranscrit et gère les missions, les OM et les agents ; établit le récapitulatif de l'état."],
        ["AGENT_FINANCIER", "Génère les fichiers MTN/Moov, confirme les paiements et vérifie les preuves de mission."],
        ["CONTROLEUR", "Étape 1 du circuit : contrôle de conformité de l'état de paiement ; consulte paiements et audit."],
        ["DAF", "Étape 2 : appose le visa « Vu » sur l'état de paiement (Directeur de l'Administration et des Finances)."],
        ["DG", "Étape 3 et dernière : valide définitivement l'état, ce qui ouvre le paiement (Directeur Général)."],
        ["LECTEUR", "Lecture seule (tableau de bord, OM, rapports)."],
    ],
    largeurs=[4.2, 12.6],
)
encadre("Séparation des tâches",
        "Le DAF et le DG autorisent, l'agent financier exécute : ni le DAF ni le DG ne génèrent ni ne "
        "confirment les paiements. Les trois signataires d'un même état doivent être TROIS personnes "
        "distinctes : celui qui a contrôlé ne peut pas viser ni valider, et celui qui a visé (DAF) ne "
        "peut pas valider (DG). Un compte cumulant plusieurs droits (ex. super administrateur) est donc "
        "refusé s'il tente d'enchaîner deux étapes du même dossier ; le message l'explique (« Vous avez "
        "contrôlé cet état : le visa DAF revient à une autre personne. »).")

h2("2.1 Matrice détaillée des permissions")
para("Légende : ✔ = autorisé. Le SUPER_ADMIN dispose implicitement de toutes les permissions.")
P = ["ADMIN", "GEST.", "FINANC.", "CONTR.", "DAF", "DG", "LECT."]
def row(nom, a, g, f, c, daf, dg, l):
    conv = lambda x: "✔" if x else ""
    return [nom, conv(a), conv(g), conv(f), conv(c), conv(daf), conv(dg), conv(l)]
tableau(
    ["Permission"] + P,
    [
        #      ADMIN GEST FIN CONTR DAF DG LECT
        row("Tableau de bord",        1, 1, 1, 1, 1, 1, 1),
        row("Personnel — consulter",  1, 1, 1, 1, 1, 1, 0),
        row("Personnel — gérer",      1, 1, 0, 0, 0, 0, 0),
        row("OM — consulter",         1, 1, 1, 1, 1, 1, 1),
        row("OM — retranscrire",      0, 1, 0, 0, 0, 0, 0),
        row("État — contrôler",       0, 0, 0, 1, 0, 0, 0),
        row("État — viser (DAF)",     0, 0, 0, 0, 1, 0, 0),
        row("État — valider (DG)",    0, 0, 0, 0, 0, 1, 0),
        row("État — numéroter",       0, 0, 0, 1, 1, 1, 0),
        row("État — rejeter",         0, 0, 0, 1, 1, 1, 0),
        row("Paiements — consulter",  1, 1, 1, 1, 1, 1, 0),
        row("Paiements — générer",    0, 0, 1, 0, 0, 0, 0),
        row("Paiements — confirmer",  0, 0, 1, 0, 0, 0, 0),
        row("Paiements — preuves",    0, 0, 1, 0, 0, 0, 0),
        row("Barème — consulter",     1, 1, 1, 1, 1, 1, 0),
        row("Barème — modifier",      1, 0, 0, 0, 0, 0, 0),
        row("Rapports — consulter",   1, 1, 1, 1, 1, 1, 1),
        row("Audit — consulter",      1, 0, 0, 1, 1, 1, 0),
        row("Utilisateurs — gérer",   1, 0, 0, 0, 0, 0, 0),
    ],
    largeurs=[4.6] + [1.6] * 7,
)
encadre("Cette matrice est le défaut — elle est personnalisable",
        "Le tableau ci-dessus est la configuration par défaut. Depuis la version 1.3, le SUPER_ADMIN peut "
        "l'ajuster à chaud (voir chapitre 13.2), y compris créer des profils sur mesure. Les droits réels "
        "d'un utilisateur peuvent donc différer de ce défaut.")

h2("2.2 RBAC flexible : ajuster les droits sans redéploiement")
para("Les autorisations reposent sur des clés de permission (ex. « Paiements — générer »). Ce qui est "
     "attribué à chaque profil est modifiable par le SUPER_ADMIN, sur trois niveaux cumulables :")
bullet("Par profil : cocher / décocher les permissions d'un rôle dans la Matrice des permissions ; "
       "réinitialisable au défaut à tout moment.")
bullet("Par utilisateur : accorder une permission supplémentaire à une personne précise, ou lui en "
       "retirer une que son profil donnerait (droits effectifs = profil + accordées − retirées).")
bullet("Rôles personnalisés : créer de nouveaux profils au-delà des huit profils système (eux, non "
       "supprimables), avec leur propre jeu de permissions, puis y affecter des utilisateurs.")
encadre("Garde-fous",
        "Le SUPER_ADMIN garde toujours l'accès total et n'est pas modifiable. Certaines clés sensibles "
        "(gestion des super admins, des paramètres, de la matrice elle-même) lui restent exclusives. Enfin, "
        "la séparation ordonnateur / payeur est vérifiée à chaque modification : un profil ou un compte qui "
        "valide l'état (DG) ne peut pas aussi générer ou confirmer les paiements. Cette règle est vérifiée "
        "pour chaque membre d'un profil modifié, droits individuels compris : la modification est refusée "
        "et les comptes concernés sont nommés. Toute modification est tracée au journal d'audit.")
capture("33_gestion_roles", "matrice des permissions")
para("Les nouveaux droits d'un utilisateur prennent effet à sa connexion (ou à son prochain "
     "rafraîchissement). La lecture de la matrice est ouverte à l'ADMIN ; sa modification est réservée "
     "au SUPER_ADMIN.")

h2("2.3 Personne ne signe, ne paie ni ne justifie pour soi-même")
para("Un agent de l'ANaTT peut être à la fois utilisateur de l'application et bénéficiaire d'une mission. "
     "Dès que son compte est rattaché à sa fiche agent (voir chapitre 13.1), l'application l'empêche d'agir "
     "sur un dossier où il est payé. Ces règles sont toujours actives, quel que soit le profil, super "
     "administrateur compris :")
tableau(
    ["Règle", "Ce qui est refusé", "Message affiché"],
    [
        ["Signataire non bénéficiaire", "Contrôler, viser ou valider un état de paiement où l'on figure ; "
         "valider son propre OM (mission sans état).",
         "Vous êtes bénéficiaire de cet état (OM …) : sa signature revient à une autre personne."],
        ["Payeur non bénéficiaire", "Générer ou confirmer un lot de paiement où l'on est payé ; constater le "
         "recouvrement de son propre trop-perçu.",
         "Vous êtes bénéficiaire de ce paiement (OM …) : … revient à une autre personne."],
        ["Vérificateur non bénéficiaire", "Accepter, refuser ou supprimer la preuve de mission de son propre OM "
         "(la déposer reste possible).",
         "Vous êtes bénéficiaire de cet ordre de mission (OM …) : … de sa preuve revient à une autre personne."],
    ],
    largeurs=[3.6, 6.4, 6.8],
)
encadre("À faire par l'administrateur",
        "Ces règles ne reconnaissent une personne que par la fiche agent rattachée à son compte. Rattachez donc "
        "la fiche agent de chaque utilisateur qui peut aussi partir en mission (signataires, agents financiers, "
        "comptables…). Prévoyez aussi un second titulaire pour chaque étape : quand le titulaire habituel est "
        "bénéficiaire, l'action revient à un autre compte qui détient le même droit.")

# =========================================================================
# 3. PREMIERS PAS
# =========================================================================
h1("3. Premiers pas")
h2("3.1 Connexion")
etape("Ouvrez l'application dans votre navigateur.")
etape("Saisissez votre adresse e-mail professionnelle et votre mot de passe.")
etape("Cliquez sur « Se connecter ». Vous arrivez sur le tableau de bord.")
encadre("Sécurité",
        "Pour votre protection, le message d'erreur en cas d'échec est volontairement identique "
        "(« Identifiants incorrects. ») quelle que soit la cause. Après plusieurs tentatives infructueuses, "
        "la connexion est temporairement bloquée.")

capture("01_login", "écran de connexion")

h2("3.2 Mot de passe oublié")
etape("Sur l'écran de connexion, cliquez sur « Mot de passe oublié ? ».")
etape("Saisissez votre e-mail. Un lien de réinitialisation vous est envoyé (si le compte existe).")
etape("Suivez le lien reçu, puis définissez un nouveau mot de passe.")

h2("3.3 Changement de mot de passe obligatoire")
para("À la création de votre compte ou après une réinitialisation par un administrateur, l'application "
     "vous demande de définir un nouveau mot de passe à votre première connexion. Tant que ce changement "
     "n'est pas effectué, l'accès aux autres écrans est bloqué.")
etape("Saisissez votre mot de passe actuel (temporaire).")
etape("Choisissez un nouveau mot de passe : au moins 12 caractères, avec majuscules, minuscules, chiffres et symboles.")
etape("Confirmez. Vous accédez ensuite normalement à l'application.")

h2("3.4 Erreur momentanée du serveur, maintenance")
para("Si le serveur ne répond pas correctement au moment où vous ouvrez ou rechargez une page (trop de "
     "requêtes en peu de temps, erreur passagère, coupure du réseau), l'application affiche l'écran "
     "« Erreur serveur » au lieu de la page demandée. Votre session est conservée : vous n'avez pas à "
     "vous reconnecter.")
etape("Patientez quelques instants (une minute au plus après « Trop de tentatives »).")
etape("Cliquez sur « Réessayer » : l'application vous ramène à la page que vous vouliez ouvrir.")
para("Pendant une mise à jour ou lorsque le super administrateur active le mode maintenance, l'écran "
     "« Maintenance en cours » s'affiche ; il revient de lui-même à votre page dès que le service reprend. "
     "Seule une session réellement expirée (durée de session dépassée, compte désactivé, mot de passe "
     "réinitialisé) vous renvoie à l'écran de connexion.")

h2("3.5 Quand une action est refusée")
para("Lorsque l'application refuse une action ou une saisie, un message en haut à droite de l'écran en "
     "donne la raison, en français, et indique quoi faire. Rien n'est enregistré : corrigez, puis "
     "recommencez. Exemples :")
tableau(
    ["Situation", "Message affiché"],
    [
        ["Le DAF tente de viser un état qu'il a lui-même contrôlé",
         "Vous avez contrôlé cet état : le visa DAF revient à une autre personne."],
        ["Le DG valide un état sans numéro de registre",
         "Renseignez le numéro de l'état avant la validation finale."],
        ["Numéro d'état déjà employé", "Le numéro « … » est déjà attribué à un autre état."],
        ["Amendement d'un OM dont le fichier de paiement attend son dépôt",
         "Un fichier de paiement contenant cet ordre de mission est en attente de dépôt : confirmez le lot "
         "ou passez-le en erreur avant d'amender."],
        ["Création d'un compte avec une adresse déjà enregistrée", "Cette adresse e-mail est déjà utilisée."],
        ["Motif trop court", "Le champ motif doit contenir au moins 10 caractères."],
        ["Part de l'avance hors limites (Paramètres)",
         "Le pourcentage d'avance doit être un entier entre 0 et 100."],
        ["Agent créé sans indice ni salaire brut",
         "L'indice ou le salaire brut est requis pour déterminer la catégorie."],
        ["Mission dont la date de retour précède le départ",
         "La date de retour doit être postérieure ou égale à la date de départ."],
        ["Export de rapport sur une période à l'envers",
         "La date de fin doit être postérieure ou égale à la date de début."],
        ["Signature, paiement ou vérification d'un dossier dont on est bénéficiaire",
         "Vous êtes bénéficiaire de … : … revient à une autre personne. (voir chapitre 2.3)"],
        ["Preuve dont la référence justifie déjà un autre OM",
         "La référence … est déjà utilisée pour un autre ordre de mission : une même preuve ne justifie qu'un seul OM."],
        ["Suppression d'une preuve jointe à un état des reliquats contrôlé",
         "Cette preuve est jointe à l'état des reliquats déjà signé : elle ne peut plus être modifiée. Rejetez "
         "d'abord l'état si elle doit changer."],
    ],
    largeurs=[7.0, 9.8],
)
para("Sur chaque écran, y compris le barème et les exports de rapports, c'est la raison donnée par le "
     "serveur qui s'affiche. Un message général (« Échec de l'enregistrement. », « Échec de l'export. ») "
     "n'apparaît que si le serveur n'a pas pu répondre (réseau coupé) : réessayez alors un peu plus tard.")

# =========================================================================
# 4. TABLEAU DE BORD
# =========================================================================
h1("4. Tableau de bord")
para("À la connexion, le tableau de bord présente une vue d'ensemble : indicateurs clés (ordres de "
     "mission actifs — hors rejetés/annulés, versements confirmés et montant payé du mois, opérateurs "
     "actifs), graphiques et accès rapides aux principales actions. Les indicateurs affichés dépendent "
     "de vos droits.")

capture("04_dashboard", "tableau de bord (profil super administrateur)")

# =========================================================================
# 5. PERSONNEL / AGENTS
# =========================================================================
h1("5. Gestion du personnel (agents)")
para("Le référentiel des agents centralise les bénéficiaires. C'est lui qui fournit le téléphone et "
     "l'opérateur (MTN / Moov) utilisés pour le paiement — jamais l'ordre de mission.")

h2("5.1 Consulter la liste")
capture("05_personnel_liste", "liste du personnel")
bullet("Recherche par nom, matricule ou IFU.")
bullet("Filtres par catégorie d'indice (≥ 800 / 400-799 / < 400), par opérateur et par statut actif/inactif.")
bullet("Pagination et accès à la fiche détaillée d'un agent.")

h2("5.2 Créer ou modifier un agent")
para("Réservé aux profils disposant de « Personnel — gérer » (GESTIONNAIRE_OM, ADMIN).")
etape("Cliquez sur « Nouvel agent » (ou « Modifier » depuis une fiche).")
etape("Renseignez l'identité, le matricule, l'indice ou le salaire brut (la catégorie en est déduite).")
etape("Saisissez le téléphone (10 chiffres, commençant par 01) et l'opérateur cohérent avec le numéro.")
etape("Enregistrez. La catégorie d'indice (≥ 800 / 400-799 / < 400) est calculée automatiquement.")
bullet("Sans indice ni salaire brut, l'agent n'est pas créé : « L'indice ou le salaire brut est requis pour "
       "déterminer la catégorie. ». Un numéro qui ne correspond pas à l'opérateur choisi est refusé de même "
       "(« Le numéro correspond à l'opérateur MTN, pas à MOOV. »).")

h2("5.3 Importer des agents (Excel / CSV)")
etape("Ouvrez « Import » dans le module Personnel.")
etape("Déposez votre fichier Excel/CSV et lancez la prévisualisation.")
etape("Consultez le rapport de contrôle : chaque ligne est vérifiée (unicité du matricule et du téléphone, cohérence numéro/opérateur).")
etape("Validez l'import.")
encadre("À savoir",
        "L'import est « tout ou rien » : à la moindre erreur sur une ligne, aucun agent n'est créé "
        "(annulation complète). Corrigez le fichier puis relancez.")

# =========================================================================
# 6. ORDRES DE MISSION
# =========================================================================
h1("6. Ordres de mission")
para("C'est le cœur de l'application. Les OM sont retranscrits depuis SEMO ; ils ne sont jamais saisis "
     "ni modifiés individuellement à la main après coup.")

h2("6.1 Retranscrire une mission (assistant en 3 étapes)")
para("Réservé au GESTIONNAIRE_OM (permission « OM — retranscrire »). Une mission regroupe plusieurs "
     "bénéficiaires (participants + CAV).")
capture("12_om_creation", "assistant de retranscription, étape 1")
h3("Étape 1 — Contexte de la mission")
bullet("Objet, destination, zone (déduite de la destination), dates de départ et de retour. Une date de "
       "retour antérieure au départ est signalée sous le champ et « Suivant » refuse d'avancer : « La date de "
       "retour doit être postérieure ou égale à la date de départ. » (une mission d'un jour, retour le jour du "
       "départ, est acceptée).")
bullet("Indiquez s'il y a prise en charge par un tiers (exonération : aucun frais alloué).")
h3("Étape 2 — Bénéficiaires")
bullet("Ajoutez chaque bénéficiaire (participant ou CAV) avec sa référence SEMO unique et son type de prise en charge.")
bullet("Répartition détaillée (facultative) : cochez « Répartition détaillée par type de repas » pour "
       "saisir le nombre de jours par type (ex. 1 jour « un repas » + 6 jours « journée complète »), "
       "comme sur l'état de paiement officiel. Sinon, un seul type × le nombre de jours suffit.")
bullet("Transport (facultatif) : renseignez un montant de transport ; il s'ajoute au total et entre "
       "dans la répartition avance / reliquat.")
bullet("Le per diem (per diem + transport = total, puis avance / reliquat) se calcule en temps réel "
       "pour chaque bénéficiaire.")
bullet("Les doublons de référence SEMO sont détectés immédiatement.")
bullet("Un même agent ne peut figurer qu'une fois dans une mission : un OM par bénéficiaire. Un agent "
       "ajouté deux fois est signalé sur sa fiche (« Agent déjà présent dans cette mission ») et bloque "
       "le passage au récapitulatif.")
h3("Étape 3 — Récapitulatif")
bullet("Vérifiez les totaux (avance / reliquat) puis enregistrez.")
para("À l'enregistrement, chaque OM est créé au statut IMPORTE, accompagné de ses versements AVANCE et "
     "RELIQUAT (sauf exonération). Les OM conservent ce statut jusqu'à la validation finale de l'état "
     "de paiement de la mission.")

h2("6.2 Consulter un ordre de mission")
bullet("Liste filtrable par statut, zone, opérateur, agent, dates ; recherche par référence SEMO. "
       "Le filtre « opérateur » porte sur l'opérateur du paiement (celui des versements), même si l'agent "
       "a changé d'opérateur depuis.")
bullet("La fiche détaillée affiche la mission, le bénéficiaire, les montants et les versements.")
bullet("La fiche renvoie vers l'état de paiement de la mission : c'est là que se fait la validation, "
       "pas sur l'OM lui-même.")
bullet("En haut de la fiche, « Historique » ouvre le journal d'audit de l'OM et « PDF de l'OM » ouvre "
       "l'aperçu du PDF officiel, avec le bouton « Télécharger PDF ». Ce lien reste disponible une fois "
       "l'OM validé. Avant validation, « Télécharger le brouillon » fournit en plus une épreuve filigranée.")
bullet("Le PDF de l'OM reprend les signatures de l'état des avances de sa mission, au fur et à mesure "
       "du circuit (contrôle, puis visa DAF, puis validation DG), avec le même code de vérification que "
       "l'état. Un OM rejeté n'en porte aucune, et un brouillon jamais. Le document de référence reste "
       "l'état de paiement.")
bullet("Quand l'OM a un reliquat, son PDF porte l'encadré « Preuve de mission — paiement du reliquat » : l'adresse "
       "du portail agent, la référence de l'OM et le rappel que le reliquat n'est payé qu'après acceptation de la "
       "preuve. Remettez ce PDF à l'agent avant son départ.")
bullet("Le bloc « Preuves de mission » de la fiche indique si le reliquat est justifié ou retenu (« Reliquat "
       "retenu : preuve attendue »), liste les pièces déposées et, pour la comptabilité, permet de les vérifier "
       "ou d'en déposer au guichet (chapitre 9.6).")

capture("15_detail_om", "fiche d'un OM amendé après paiement de l'avance (trop-perçu)")
para("La validation des ordres de mission ne se fait pas un par un : elle se joue sur l'état de paiement "
     "de la mission (chapitre 7).")
encadre("Exception : mission sans état de paiement (reprise de données)",
        "Pour une mission dont aucun état de paiement n'a été établi, la fiche d'un OM au statut IMPORTE "
        "propose les boutons « Valider » (CONTROLEUR) et « Rejeter » (motif d'au moins 10 caractères). "
        "Dès qu'un état existe pour la mission, ces boutons disparaissent : la validation passe alors "
        "obligatoirement par l'état. Un OM rejeté voit ses versements en attente ANNULÉS : il ne sera "
        "jamais payé. Un OM exonéré (prise en charge par un tiers) validé ainsi passe directement SOLDÉ.")

h2("6.3 Amender un ordre de mission (avenant)")
para("Il arrive qu'une mission soit rallongée ou écourtée après le paiement de l'avance. L'application "
     "permet alors d'amender un OM : ajuster son nombre de jours facturés (ou sa répartition détaillée) "
     "sans repasser par toute la retranscription. Réservé au GESTIONNAIRE_OM.")
etape("Depuis la fiche de l'OM, cliquez sur « Amender ».")
etape("Saisissez le nouveau nombre de jours et un motif obligatoire (≥ 10 caractères). Un OM réparti sur plusieurs "
      "types de prise en charge (un repas, journée complète…) propose un champ de jours par type : ajustez la ligne "
      "concernée, les autres sont conservées.")
etape("Validez : le nouveau montant total est recalculé et le reliquat ajusté.")
encadre("L'avance est figée, seul le reliquat bouge",
        "Une fois l'état des avances validé, l'avance payée est gelée. Un amendement ne touche donc jamais "
        "l'avance : c'est le reliquat qui absorbe tout l'écart (reliquat = montant total − avance figée). "
        "Le reliquat peut ainsi augmenter (rallonge) ou diminuer, voire devenir négatif (réduction) : on "
        "parle alors de trop-perçu (voir chapitre 9.5).")
bullet("Chaque amendement est historisé (jours et montants avant / après, écart, motif, auteur, date) et "
       "consultable sur la fiche de l'OM, le plus récent en tête ; il est tracé au journal d'audit.")
bullet("L'amendement est refusé si l'OM est rejeté ou annulé, si un état de tranche est en cours de "
       "signature (contrôle / visa en cours), si l'état des reliquats est déjà validé, si le reliquat "
       "de l'OM a déjà été payé, ou si un trop-perçu de l'OM a déjà été recouvré. Ces derniers cas relèvent "
       "d'un avenant formel, hors application. Un amendement qui ramène le reliquat à zéro, l'avance étant "
       "payée, solde l'OM ; une rallonge sur un OM soldé (avance versée à 100 %) le rouvre.")
bullet("Il est aussi refusé tant qu'un fichier de paiement contenant l'OM attend son dépôt (lot GÉNÉRÉ) : "
       "confirmez d'abord le lot, ou signalez-le en erreur, puis amendez.")
bullet("Quand un amendement est refusé, le message indique lequel de ces cas s'applique et quoi faire (par "
       "exemple « rejetez-le avant d'amender » pour un état en cours de signature) ; rien n'est modifié.")
bullet("Mission sans état de paiement : si l'avance a déjà été confirmée, elle est figée au moment de "
       "l'amendement, exactement comme après la validation d'un état des avances.")
bullet("La fiche de l'OM, l'aperçu « PDF de l'OM » et le PDF officiel (régénéré après l'amendement) n'affichent plus "
       "« Avance (70 %) / Reliquat (30 %) » mais « Avance engagée », puis « Reliquat (ajusté par "
       "amendement) » ou, en cas de réduction forte, « Trop-perçu (à recouvrer par retenue sur salaire) » "
       "avec un montant négatif et la mention « Montant total dû ». Un encadré rappelle l'amendement : "
       "date, nombre de jours avant et après, motif.")

# =========================================================================
# 7. ÉTAT DE PAIEMENT (CIRCUIT DE VALIDATION)
# =========================================================================
h1("7. États de paiement et circuit de validation")
para("Le paiement d'une mission se fait en DEUX temps : d'abord les AVANCES, puis les RELIQUATS. À chaque "
     "tranche correspond un état de paiement : le document récapitulatif qui liste tous les bénéficiaires, "
     "les montants de la tranche et le total arrêté en toutes lettres. Ce sont ces états — et non les OM "
     "pris séparément — qui suivent le circuit de validation. L'écran « États de paiement » présente, pour "
     "chaque mission, ses deux onglets : Avances et Reliquats.")
encadre("Les reliquats viennent après les avances",
        "L'état des RELIQUATS ne peut être établi qu'une fois l'état des AVANCES entièrement validé par le "
        "Directeur Général. Tant que ce n'est pas le cas, l'onglet Reliquats reste verrouillé.")

h2("7.1 Établir le récapitulatif (brouillon)")
para("Acteur : GESTIONNAIRE_OM. Depuis la mission, choisissez la tranche (Avances par défaut) puis cliquez "
     "sur « Établir le récapitulatif ».")
bullet("L'application agrège les OM de la mission et produit l'état de la tranche au statut BROUILLON.")
bullet("Le brouillon est téléchargeable en PDF : il porte le filigrane « BROUILLON — NON VALIDE » et "
       "ne comporte aucune signature. C'est l'épreuve que l'on relit avant d'engager le circuit.")
bullet("Tant qu'aucune signature n'est apposée, « Rafraîchir » recalcule l'état si les OM ont changé.")
bullet("La tranche Reliquats n'est proposée qu'après validation de l'état des avances.")
bullet("L'état des RELIQUATS ne retient que les OM justifiés par une preuve de mission acceptée (chapitre 9.6). "
       "Les autres sont listés à part (« N bénéficiaire(s) écarté(s) faute de preuve acceptée ») et ne comptent "
       "ni dans le total ni dans le nombre de bénéficiaires. Si aucun OM n'est justifié, le récapitulatif est refusé.")
bullet("Tant que l'état des reliquats est en brouillon, chaque preuve acceptée l'y ajoute automatiquement : inutile "
       "de le rafraîchir. Dès qu'il est contrôlé, la liste est arrêtée et ses preuves sont figées (ni modification, "
       "ni suppression) ; un rejet de l'état les libère.")
encadre("Preuve acceptée après la signature",
        "Un OM justifié après le contrôle de l'état des reliquats n'y figure pas et ne peut donc pas être payé "
        "par cet état ; le portail l'indique à l'agent. Pour l'intégrer, rejetez l'état (avec un motif), établissez "
        "à nouveau le récapitulatif, puis refaites le circuit de signature.")
bullet("Les onglets « Avances (… %) » et « Reliquats (… %) » indiquent la part de l'avance de la mission, "
       "celle avec laquelle ses OM ont été retranscrits : elle ne change pas si la part est modifiée "
       "ensuite dans « Paramètres ».")

capture("18_file_etats", "file de travail des états de paiement (profil contrôleur)")

h2("7.2 Le circuit en trois étapes")
para("Chaque état (avances, puis reliquats) passe successivement entre trois mains. Le circuit est donc "
     "parcouru DEUX fois : une fois pour l'état des avances, une fois pour l'état des reliquats. Chacun "
     "retrouve les états qui l'attendent dans l'écran « États de paiement », ouvert d'emblée sur sa "
     "propre file.")
tableau(
    ["Étape", "Acteur", "Action", "Nouveau statut"],
    [
        ["1", "Contrôleur", "Contrôle de conformité de l'état.", "CONTRÔLÉ"],
        ["2", "DAF", "Appose le visa « Vu ».", "VISÉ DAF"],
        ["3", "Directeur Général", "Valide définitivement (numéro requis).", "VALIDÉ"],
    ],
    largeurs=[1.6, 3.2, 8.0, 4.0],
)
bullet("Le numéro de l'état est saisi manuellement, suivant le registre de l'agence. Il est requis "
       "avant la validation finale du DG, puis figé. Sans numéro, ou avec un numéro déjà attribué à un "
       "autre état, la validation est refusée avec un message qui le dit.")
bullet("À chaque étape, la signature du titulaire (nom, prénoms, fonction et paraphe scanné) est apposée "
       "sur le document, avec un code de vérification.")
bullet("Validation de l'état des AVANCES : elle arrête l'état, fait passer les OM de la mission au "
       "statut VALIDE (un OM rejeté auparavant reste rejeté), fige l'avance de chacun et ouvre les "
       "fichiers d'avance.")
bullet("Validation de l'état des RELIQUATS : elle ouvre les fichiers de reliquat (les OM sont déjà VALIDE).")
bullet("Nul ne signe un état dont il est bénéficiaire : si votre fiche agent figure parmi les lignes de l'état, "
       "la signature est refusée et revient à un autre titulaire du même droit (chapitre 2.3).")
bullet("Notifications (cloche et e-mail) : à chaque étape, sont prévenus les comptes actifs qui détiennent "
       "la permission de l'étape suivante — contrôler, viser, puis valider ; à la validation finale, ceux qui "
       "génèrent les fichiers de paiement ; en cas de rejet, ceux qui retranscrivent les missions. Un rôle "
       "personnalisé ou un droit accordé à titre individuel est donc notifié ; un droit retiré ne l'est plus. "
       "Le super administrateur n'est pas notifié, et un compte désactivé ne l'est jamais. Si le serveur de "
       "messagerie ne répond pas, la signature est tout de même enregistrée et la cloche prévient le "
       "suivant : seul l'e-mail manque. Un type de notification coupé dans « Paramètres » n'est plus "
       "émis ; la file de travail des états montre toujours ce qui attend chacun.")
capture("17_etat_paiement", "état des avances validé : numéro, montants et circuit signé")
encadre("Rejet possible à chaque étape",
        "Le contrôleur, le DAF ou le DG peuvent rejeter l'état avec un motif (≥ 10 caractères). Le rejet "
        "efface les signatures déjà apposées et renvoie l'état en correction ; les ordres de mission "
        "gardent leur statut. Le gestionnaire peut alors refaire le récapitulatif.")

h2("7.3 Les états définitifs et l'état général")
para("Une fois un état VALIDÉ, son PDF définitif est téléchargeable : sans filigrane, avec les deux "
     "signatures (DAF puis Directeur Général) et le total de la tranche arrêté en toutes lettres. Il est "
     "édité au format paysage.")
bullet("Il existe donc deux documents définitifs : l'état des avances et l'état des reliquats.")
encadre("L'état des reliquats porte le montant réellement payé",
        "Le total de l'état des reliquats est la somme des reliquats POSITIFS : c'est exactement ce que les "
        "fichiers de paiement verseront. Un trop-perçu (reliquat négatif après amendement) ne diminue pas ce "
        "total ; il apparaît sur la ligne du bénéficiaire et dans une mention distincte « trop-perçus hors "
        "total, à recouvrer par retenue sur salaire » (voir chapitre 9.5).")
bullet("L'état des reliquats joint le bordereau des preuves de mission (pièces numérotées A-1, A-2…), sur son "
       "PDF comme à l'écran. Le bouton « Imprimer l'état + preuves » assemble l'état et toutes ses pièces en un "
       "seul PDF, prêt à classer ou à transmettre.")
bullet("Une fois les DEUX états validés, un « état général » consolidé est disponible : il réunit, par "
       "bénéficiaire, l'avance et le reliquat, avec le total général de la mission arrêté en toutes lettres. "
       "C'est le document de clôture de la mission.")
bullet("L'état général montre aussi l'exécution du paiement : une colonne « Payé le » par tranche (date de "
       "confirmation, ou « non payé », « à recouvrer », « recouvré »), le montant versé à ce jour, le reste à "
       "payer (« néant (mission soldée) » à la fin) et la liste des lots confirmés. Les montants arrêtés restent "
       "ceux signés.")

h2("7.4 Signatures des titulaires (paramétrage)")
para("Réservé au SUPER_ADMIN, écran « Signatures ». Pour le contrôleur, le DAF et le DG, on y enregistre "
     "les nom et prénoms, la fonction imprimée et l'image de la signature manuscrite scannée.")
encadre("Titulaire en poste ≠ compte connecté",
        "Les identités imprimées sur l'état sont celles des titulaires en poste, indépendamment du compte "
        "qui effectue la validation (utile en cas d'intérim). Le compte réellement utilisé reste, lui, "
        "tracé au journal d'audit. Sans signature enregistrée, l'état sort sans paraphe.")
bullet("Si l'écran « Signatures » ne renseigne pas un poste, l'état imprime le nom du compte qui signe ; "
       "pour la fonction, celle enregistrée sur ce compte, à défaut le libellé du poste (« Le Directeur "
       "Général »…). Nom et fonction sont figés au moment de la signature.")

# =========================================================================
# 8. CALCUL DU PER DIEM
# =========================================================================
h1("8. Calcul du per diem")
para("Le montant est calculé automatiquement par l'application :")
para("Per diem = somme, pour chaque type de prise en charge, de (taux journalier × nombre de jours). "
     "Montant total = per diem + transport éventuel.", bold=True)
bullet("Nombre de jours : décompte inclusif des dates (règle des 12 h : une période ≥ 12 h compte pour un jour entier).")
bullet("Répartition détaillée : un même bénéficiaire peut cumuler plusieurs types (ex. 1 jour « un repas » "
       "à 15 000 + 6 jours « journée complète » à 45 000 = 285 000), comme sur l'état de paiement officiel.")
bullet("Transport : montant facultatif ajouté au total avant la répartition avance / reliquat. Il reste "
       "dû même si aucun jour n'est facturé (per diem à 0).")
bullet("Avance = arrondi de (montant total × part de l'avance). La part est de 70 % par défaut et se "
       "règle dans les Paramètres (SUPER_ADMIN) ; elle s'applique aux OM retranscrits ensuite. Une mission "
       "déjà saisie garde ses montants, et ses écrans (fiche et PDF de l'OM, état de paiement, génération "
       "des fichiers) affichent la part avec laquelle elle a été retranscrite.")
bullet("Reliquat = montant total − avance (30 % par défaut ; le reliquat absorbe l'arrondi).")
bullet("Exonération (prise en charge par un tiers) : tous les montants sont à 0, transport compris, et "
       "aucun versement n'est créé.")
para("Les 4 zones sont : INTERIEUR, EXT_ZONE_I, EXT_ZONE_II et EXT_ZONE_III (les zones II et III ont des "
     "taux identiques). Les types « repas » (un repas, deux repas) ne s'appliquent qu'à l'intérieur ; les "
     "types d'hébergement (logé/nourri…) ne s'appliquent qu'à l'extérieur.")

# =========================================================================
# 9. PAIEMENTS
# =========================================================================
h1("9. Paiements")
para("L'application GÉNÈRE des fichiers de paiement ; elle ne décaisse pas. Réservé à l'AGENT_FINANCIER.")
encadre("Préalable — éligibilité par tranche",
        "Un versement n'est payable que si l'état de SA tranche est VALIDÉ par le Directeur Général : la "
        "validation de l'état des avances ouvre les fichiers d'avance, celle de l'état des reliquats ouvre "
        "les fichiers de reliquat. Un versement déjà CONFIRMÉ n'est jamais réinclus dans un nouveau fichier "
        "(protection anti-double-paiement). Un RELIQUAT exige en plus : une preuve de mission acceptée, la "
        "présence de l'OM dans l'état des reliquats signé, et l'avance du même OM déjà versée (lot d'avance "
        "confirmé).")

h2("9.1 Générer un fichier de paiement (MTN ou Moov)")
etape("Dans le menu Paiements, ouvrez « Générer MTN » ou « Générer Moov ».")
etape("Sélectionnez la mission et la tranche (AVANCE ou RELIQUAT) : l'« Aperçu des bénéficiaires » éligibles s'affiche aussitôt. Une fois la mission choisie, la tranche est libellée avec la part de cette mission (par exemple « Avance (60 %) » pour une mission retranscrite à 60 %).")
etape("Cliquez sur « Générer le fichier.txt » (MTN) ou « Générer le fichier.xlsx » (Moov) : le fichier est téléchargé et le lot passe au statut GÉNÉRÉ.")
para("Pour un volume important (plus de 50 bénéficiaires), la génération peut se faire en arrière-plan : "
     "un bandeau de suivi s'affiche et le fichier se télécharge automatiquement dès qu'il est prêt. Restez "
     "sur l'écran pendant le traitement ; le lot reste ensuite re-téléchargeable depuis la liste des lots. "
     "Sur l'hébergement de production, le traitement se fait d'un seul tenant : si une erreur s'affiche, "
     "l'écran recharge le lot de lui-même. Un lot précédemment généré a pu passer en erreur : « Confirmer "
     "le paiement » n'est alors plus proposé et « Régénérer » reste disponible.")
para("Au-dessus de l'aperçu, des bandeaux signalent les bénéficiaires écartés et pourquoi :")
tableau(
    ["Bandeau", "Que faire"],
    [
        ["« N reliquat(s) retenu(s) faute de preuve de mission acceptée (ou absent(s) de l'état des reliquats signé) »",
         "Vérifier les preuves en attente (lien « Voir les preuves de mission ») ; pour un OM justifié après la "
         "signature, reprendre l'état des reliquats (chapitre 7.1)."],
        ["« N reliquat(s) retenu(s) : l'avance de l'OM n'est pas encore versée »",
         "Générer, déposer et confirmer d'abord le lot d'avance de la mission."],
        ["« Vous êtes bénéficiaire de ce lot (OM …) : sa génération et sa confirmation reviennent à un autre "
         "agent financier »", "Le bouton est grisé : un autre agent financier génère et confirme ce lot."],
    ],
    largeurs=[8.4, 8.4],
)
capture("19_generation_mtn", "génération MTN : aperçu des bénéficiaires et lot généré, en attente de dépôt")

h2("9.2 Déposer puis confirmer")
etape("Déposez le fichier généré sur la plateforme de l'opérateur (hors application).")
etape("Une fois le dépôt réussi, revenez sur l'écran de génération et cliquez sur « Confirmer le paiement ».")
etape("Le lot et ses versements passent au statut CONFIRMÉ et sont horodatés. L'OM dont tout ce qui est dû est réglé passe au statut SOLDÉ (une tranche à 0 ne compte pas).")

h2("9.3 Régénérer ou signaler une erreur")
bullet("Tant qu'un lot n'est pas confirmé, vous pouvez le régénérer (« Régénérer le fichier »).")
bullet("En cas de problème de dépôt, cliquez sur « Marquer en erreur » : cela réautorise une nouvelle génération. "
       "Ses versements redeviennent EN ATTENTE et reprennent le téléphone et l'opérateur ACTUELS de "
       "l'agent : si le dépôt a échoué à cause d'un mauvais numéro, corrigez la fiche de l'agent, puis "
       "régénérez.")
bullet("Seul un lot au statut GÉNÉRÉ peut être confirmé : un lot en erreur doit d'abord être régénéré "
       "(on ne confirme jamais un fichier invalidé), et un lot confirmé est définitif.")
bullet("La confirmation ne porte que sur les versements présents dans le dernier fichier généré : un versement "
       "sorti du fichier à la régénération (agent passé chez l'autre opérateur, trop-perçu…) reste à payer et "
       "partira dans le lot adéquat.")
encadre("Lots complémentaires",
        "Un lot confirmé n'est jamais réécrit. Si un versement devient payable après coup (OM validé plus "
        "tard, agent passé d'un opérateur à l'autre, reliquat redevenu positif…), une nouvelle génération "
        "crée un lot COMPLÉMENTAIRE qui ne contient que ces nouveaux bénéficiaires : sur l'écran MTN ou Moov, "
        "l'aperçu les liste et le bouton devient « Générer le lot complémentaire ». Il est signalé par un "
        "badge « complémentaire n° 2, 3… » dans la liste des lots et son fichier porte le suffixe "
        "« _COMPL2 », « _COMPL3 »… Il se dépose et se confirme comme un lot ordinaire.")

h2("9.4 Suivi des paiements")
bullet("« Statuts » : synthèse des versements par opérateur et par statut.")
bullet("« Historique » : versements confirmés (avec le bénéficiaire), filtrables par période.")
bullet("« Réconciliation » : rappel du modèle manuel (aucun réimport de fichier opérateur).")

h2("9.5 Régularisations (trop-perçus)")
para("Quand un OM est amendé à la baisse après paiement de l'avance, son reliquat peut devenir négatif : "
     "l'agent a été trop payé. Ce trop-perçu ne part jamais en Mobile Money ; il est récupéré par retenue "
     "sur salaire, hors application. L'écran « Régularisations » (module Paiements) centralise ces cas.")
bullet("Le versement concerné bascule automatiquement au statut À RECOUVRER et sort du périmètre payable.")
bullet("Les comptes qui constatent les recouvrements (« Paiements — confirmer », l'agent financier par défaut) "
       "en sont prévenus dans la cloche et par e-mail, sauf si cette notification est coupée dans "
       "« Paramètres » : l'écran « Régularisations » reste alors la seule alerte.")
etape("Ouvrez « Régularisations » : la liste des trop-perçus (à recouvrer / recouvrés) s'affiche, filtrable et paginée.")
etape("Cliquez sur « Document » pour télécharger le « document de retenue sur salaire » (PDF) à remettre à la RH ; il porte le montant à retenir, en chiffres et en toutes lettres, et le motif du dernier amendement.")
etape("Une fois la retenue appliquée par la RH, cliquez sur « Marquer recouvré » : le versement passe au statut RECOUVRÉ. Si l'avance de l'OM est payée, l'OM passe SOLDÉ.")
capture("47_regularisations", "régularisations : un trop-perçu à recouvrer")
para("Le rapport « Trop-perçus » (chapitre 11) donne la synthèse des montants à recouvrer et déjà recouvrés. "
     "La consultation est ouverte aux profils disposant de « Paiements — consulter » ; le constat de "
     "recouvrement requiert « Paiements — confirmer ». Nul ne constate le recouvrement de son propre trop-perçu "
     "(chapitre 2.3).")

h2("9.6 Preuves de mission (justification du reliquat)")
para("Le reliquat d'un OM n'est payé que sur preuve que la mission a eu lieu : attestation V-SEMO, compte rendu "
     "signé, photos… Un OM peut porter plusieurs preuves ; une seule preuve ACCEPTÉE suffit à débloquer son "
     "reliquat. L'avance n'est jamais concernée. Un OM sans reliquat à payer (exonéré, avance à 100 %, trop-perçu, "
     "reliquat déjà payé, OM rejeté) n'attend aucune preuve.")
tableau(
    ["Canal de dépôt", "Qui", "Comment"],
    [
        ["Portail agent (page publique « /preuve »)", "L'agent bénéficiaire, sans compte",
         "Référence de l'OM + matricule ; jusqu'à 5 fichiers PDF, JPG ou PNG de 5 Mo ; il reçoit un numéro de "
         "dépôt (DEP-AAAA-NNNNN) et suit son reliquat. Voir le « Guide de l'agent — Preuves de mission »."],
        ["Guichet (fiche de l'OM)", "La comptabilité (« Paiements — preuves »)",
         "Pour l'agent qui remet ses pièces sur papier (numérisées) ou par e-mail : bouton « Déposer au guichet » "
         "du bloc « Preuves de mission »."],
    ],
    largeurs=[4.6, 4.2, 8.0],
)
h3("La file de vérification")
para("Menu Finances › « Preuves de mission » (droit « Paiements — preuves », agent financier par défaut).")
bullet("Compteurs en tête : preuves à vérifier, acceptées, refusées, et OM dont le reliquat est retenu faute de "
       "preuve acceptée.")
bullet("Onglets « À vérifier » (dans l'ordre d'arrivée : premier déposé, premier vérifié), « Acceptées », "
       "« Refusées » et « Toutes » (du plus récent au plus ancien). Le motif d'un refus s'affiche sous le nom du "
       "fichier.")
bullet("Recherche par bénéficiaire, matricule, référence SEMO ou numéro de dépôt ; chaque ligne indique la "
       "source du dépôt (« Portail agent » ou « Guichet »).")
capture("55_preuves_liste", "file de vérification des preuves de mission")
h3("Vérifier une preuve")
etape("Ouvrez la preuve depuis la file (ou « Vérifier » sur la fiche de l'OM) : le fichier s'affiche, à ouvrir "
      "en grand ou à imprimer, avec le rappel de l'OM (bénéficiaire, mission, reliquat) et les autres pièces de l'OM.")
etape("Lisez les « Contrôles automatiques » : la référence de l'attestation n'a jamais servi pour un autre OM, et "
      "la date de réalisation tombe dans la période de la mission.")
etape("Complétez ou corrigez la référence, la date de réalisation et le lieu (« Informations de la preuve »).")
etape("Cliquez sur « Accepter » : le reliquat de l'OM est justifié et devient payable (sous réserve des autres "
      "conditions du chapitre 9). Ou cliquez sur « Refuser » et saisissez un motif d'au moins 10 caractères : "
      "l'agent le lit sur le portail et peut déposer une nouvelle preuve.")
capture("56_preuve_verification", "vérification d'une preuve : aperçu, contrôles automatiques et décision")
bullet("Une même attestation ne justifie qu'un seul OM : une référence déjà portée par la preuve d'un autre OM "
       "est refusée.")
bullet("Revenir sur un refus reste possible : « Accepter » ouvre alors une confirmation (« Accepter une preuve "
       "refusée ») qui rappelle le motif. Tout revirement est tracé au journal d'audit.")
bullet("« Supprimer » retire un dépôt erroné (mauvais fichier). Une preuve jointe à un état des reliquats déjà "
       "contrôlé ne peut plus être ni modifiée ni supprimée : rejetez d'abord l'état si elle doit changer.")
bullet("Nul ne décide de la preuve de son propre OM : acceptation, refus et suppression reviennent à un autre "
       "vérificateur (chapitre 2.3). Le dépôt, lui, reste possible.")
encadre("Bonnes pratiques",
        "Vérifiez les preuves avant d'établir l'état des reliquats : seuls les OM justifiés y entrent. Un OM "
        "justifié après la signature de l'état n'est pas payable par cet état (chapitre 7.1). Les fichiers sont "
        "conservés sur le serveur, hors de la base de données : ils se sauvegardent avec le dossier « storage ».")

# =========================================================================
# 10. BARÈME
# =========================================================================
h1("10. Barème per diem")
bullet("Consultation : profils disposant de « Barème — consulter » (tous sauf le LECTEUR, par défaut).")
bullet("Modification des taux : réservée à l'ADMIN (« Barème — modifier »). Un taux refusé (valeur négative, "
       "par exemple) est signalé avec sa raison. Si plusieurs taux sont modifiés à la fois, les taux valides sont "
       "enregistrés (« N taux mis à jour. ») et seul le taux refusé reste en orange, avec sa saisie, à corriger.")
para("Le détail complet des taux figure en Annexe B.")

# =========================================================================
# 11. RAPPORTS
# =========================================================================
h1("11. Rapports et états")
para("Les états sont alimentés par les versements confirmés.")
bullet("Rapport mensuel : synthèse par opérateur, par tranche et par statut. Un paiement est rangé dans le "
       "mois de sa confirmation, à l'heure du Bénin.")
bullet("Par agent, par opérateur, par zone, par imputation budgétaire.")
bullet("Trop-perçus : synthèse des régularisations (montants à recouvrer vs déjà recouvrés).")
bullet("Export Excel ou PDF (immédiat ou en arrière-plan pour les gros volumes). Une période invalide (date "
       "de fin avant la date de début) est refusée avec sa raison.")
capture("26_rapport_mensuel", "état mensuel")

# =========================================================================
# 12. AUDIT
# =========================================================================
h1("12. Journal d'audit")
para("Le journal trace les actions sensibles : qui a fait quoi, quand, et depuis quelle adresse IP — "
     "connexions, retranscription des OM, contrôle/visa/validation et rejet des états, génération et "
     "confirmation des paiements, dépôt et vérification des preuves de mission, création/modification/suppression "
     "des barèmes, gestion des comptes, restaurations de sauvegarde. Accessible par défaut à l'ADMIN, au "
     "CONTROLEUR, au DAF et au DG. Chaque entrée peut être consultée en détail.")
bullet("Filtres : par action (dont les actions sur les preuves, les connexions échouées, les changements de mot "
       "de passe et les restaurations), par entité (ordre de mission, état, lot, barème, utilisateur, session, "
       "sauvegarde), et par plage de dates (Du / Au).")
bullet("Revenir sur une décision (preuve refusée puis acceptée, ou l'inverse) est signalé « Revient sur une "
       "décision » : le résumé et le détail reprennent la décision annulée (qui, quand, motif d'un refus). "
       "L'historique d'un OM nomme aussi les actions sur ses preuves.")

# =========================================================================
# 13. ADMINISTRATION
# =========================================================================
h1("13. Administration")
para("Module réservé aux administrateurs.")
h2("13.1 Gestion des utilisateurs")
bullet("Créer, modifier, activer/désactiver, supprimer des comptes ; réinitialiser un mot de passe.")
bullet("Modifier le rôle d'un compte existant depuis la liste (action « Modifier le rôle et la fiche agent », "
       "fenêtre « Modifier le compte ») : les profils système et les rôles personnalisés y sont proposés ; le "
       "changement de rôle révoque aussitôt les sessions actives de l'utilisateur et est tracé au journal d'audit.")
bullet("Fiche agent (facultatif) : à la création du compte ou dans « Modifier le compte », recherchez la fiche "
       "agent de la personne (nom, matricule). Une fiche ne se rattache qu'à un seul compte. Ce rattachement fait "
       "jouer les règles « non bénéficiaire » du chapitre 2.3 : renseignez-le pour toute personne susceptible "
       "d'être aussi bénéficiaire d'une mission.")
bullet("Ajuster les permissions d'un utilisateur au-delà de son profil (accorder / retirer une permission ; "
       "voir chapitre 2.2). Réservé au SUPER_ADMIN.")
bullet("Toute action sur un super administrateur est réservée à un super administrateur.")
bullet("Le dernier super administrateur actif ne peut être ni rétrogradé, ni désactivé, ni supprimé.")
bullet("On ne peut pas désactiver ou supprimer son propre compte.")
capture("31_gestion_utilisateurs", "gestion des utilisateurs")
encadre("Sécurité des sessions",
        "Lorsqu'un compte est désactivé, supprimé, change de rôle ou voit son mot de passe réinitialisé, "
        "ses sessions actives sont immédiatement révoquées.")
h2("13.2 Autres écrans d'administration")
bullet("Matrice des permissions : consultation par l'ADMIN ; édition à chaud par le SUPER_ADMIN — cocher / "
       "décocher les droits d'un profil, créer / renommer / supprimer des rôles personnalisés, réinitialiser "
       "un profil au défaut (voir chapitre 2.2).")
bullet("Signatures : identités et paraphes scannés du contrôleur, du DAF et du Directeur Général, "
       "imprimés sur l'état de paiement (voir chapitre 7.4).")
bullet("Paramètres (onglet Général) : nom de l'application (titre de l'onglet du navigateur, et préfixe de "
       "l'objet des e-mails) et part de l'avance (%) appliquée à la répartition avance / reliquat (70 % par "
       "défaut). La part ne vaut que pour les OM retranscrits après la modification : les missions déjà "
       "saisies gardent leurs montants et leur part. Le fuseau horaire (heure du Bénin) y est affiché pour "
       "information : il est réglé sur le serveur.")
para("Tous les réglages de l'écran Paramètres sont appliqués par le serveur dès l'enregistrement (au plus "
     "tard une minute après). Un réglage jamais enregistré garde le comportement par défaut ; une valeur "
     "hors limites est refusée : l'écran indique laquelle et pourquoi (par exemple « Le pourcentage d'avance "
     "doit être un entier entre 0 et 100. ») et n'enregistre rien.")
encadre("« Enregistrer tout »",
        "Le bouton enregistre tous les onglets en une fois, et chacun s'applique aussitôt. Avant de changer "
        "un seul réglage (la part de l'avance, par exemple), relisez les autres onglets : n'activez « Forcer "
        "HTTPS » que si l'adresse de l'application commence déjà par https://, et vérifiez que le mode "
        "maintenance est bien désactivé.")
tableau(
    ["Onglet", "Réglage", "Effet"],
    [
        ["Paiements", "MTN / Moov activé", "Un opérateur désactivé n'est plus ouvert à la génération de fichiers : "
         "l'écran de génération l'indique et grise le bouton. L'aperçu reste consultable et les lots déjà "
         "générés restent confirmables."],
        ["Notifications", "Une bascule par notification", "Une notification désactivée n'est plus émise du tout, "
         "ni dans la cloche ni par e-mail."],
        ["Sécurité", "Durée de session (5 à 1440 min)", "Durée de validité d'une connexion ; au-delà, l'utilisateur "
         "doit se reconnecter (480 min par défaut)."],
        ["Sécurité", "Tentatives de connexion (3 à 20 par minute)", "Au-delà, la connexion est momentanément "
         "refusée : « Trop de tentatives en peu de temps » (5 par défaut)."],
        ["Sécurité", "Forcer HTTPS", "L'application refuse toute requête non chiffrée. À n'activer que si "
         "l'adresse de l'application commence déjà par https://."],
        ["Sécurité", "Journaliser les connexions", "Les connexions échouées sont aussi tracées au journal "
         "d'audit (e-mail saisi, motif) ; les connexions réussies le sont toujours."],
        ["Maintenance", "Mode maintenance", "Tous les utilisateurs voient l'écran « Maintenance en cours », sauf "
         "le super administrateur, qui peut continuer à travailler puis lever le mode."],
    ],
    largeurs=[2.6, 4.6, 9.6],
)
bullet("Année fiscale : l'exercice en cours est paramétrable — année (liste dynamique) et mois de début "
       "d'exercice. Par défaut, l'exercice coïncide avec l'année civile (début janvier) ; un mois de début "
       "différent produit un exercice à cheval, libellé « 2026-2027 ». À ce jour, ce réglage n'agit ni sur "
       "les montants, ni sur les rapports, ni sur les documents, qui se filtrent par dates.")
bullet("Configuration e-mail (SMTP) : un serveur renseigné remplace, dès l'e-mail suivant, celui du fichier "
       ".env du serveur (laissé vide, c'est le .env qui s'applique) ; l'adresse et le nom d'expéditeur aussi. "
       "Le bouton « Envoyer un e-mail de test » enregistre puis écrit à votre adresse : un échec affiche le "
       "message du serveur de messagerie. Le mot de passe est stocké chiffré et n'est jamais réaffiché en clair. "
       "L'écran liste les sept notifications envoyées (état à signer, état validé ou rejeté, OM validé ou "
       "rejeté, lot confirmé, trop-perçu créé) avec la permission de leurs destinataires.")
capture("51_config_email", "configuration e-mail : serveur SMTP, expéditeur et e-mail de test")
bullet("Sauvegardes : création, téléchargement, restauration et suppression des sauvegardes de la "
       "base de données (voir chapitre 13.3).")

h2("13.3 Sauvegardes et restauration")
para("Réservé au SUPER_ADMIN, écran « Sauvegardes ». Une sauvegarde automatique est faite chaque nuit "
     "(02:00) par le serveur ; le bouton « Nouvelle sauvegarde » en crée une immédiatement.")
bullet("La liste est classée de la plus récente à la plus ancienne. Deux sauvegardes prises dans la même "
       "seconde portent des noms distincts (suffixe « -2 », « -3 »…) : aucune n'en écrase une autre.")
bullet("Télécharger : survolez une sauvegarde et cliquez sur l'icône de téléchargement pour en garder "
       "une copie hors du serveur.")
h3("Restaurer une sauvegarde")
etape("Survolez la sauvegarde voulue et cliquez sur l'icône « Restaurer ».")
etape("Lisez l'avertissement : la base actuelle sera entièrement remplacée.")
etape("Recopiez exactement le nom du fichier pour confirmer, puis cliquez sur « Restaurer ».")
encadre("Une restauration se défait",
        "Juste avant d'écraser la base, l'application crée automatiquement une sauvegarde de l'état "
        "courant. En cas d'erreur, il suffit de restaurer cette sauvegarde de sécurité, la plus récente de "
        "la liste. Toutes les données saisies après la date de la sauvegarde restaurée sont perdues : "
        "prévenez les utilisateurs et choisissez un moment sans activité. L'opération est tracée au "
        "journal d'audit.")
bullet("Après une restauration, la matrice des droits d'accès de la sauvegarde s'applique immédiatement, "
       "sans autre manipulation.")
encadre("Ce que la sauvegarde ne contient pas",
        "La sauvegarde porte sur la base de données. Les réglages de l'écran « Paramètres » (part de "
        "l'avance, exercice, messagerie), les paraphes de l'écran « Signatures » et les fichiers produits "
        "(PDF, fichiers de paiement) sont conservés sur le serveur, hors de la base : une restauration ne "
        "les modifie pas. Leur copie relève de l'hébergement (dossier « storage » du serveur).")

# =========================================================================
# ANNEXES
# =========================================================================
doc.add_page_break()
h1("Annexe A — Statuts")
h2("État de paiement (un par tranche : avances puis reliquats)")
tableau(["Statut", "Signification"],
        [["BROUILLON", "Récapitulatif établi, épreuve téléchargeable ; en attente du contrôle."],
         ["CONTROLE", "Contrôlé par le contrôleur ; en attente du visa du DAF."],
         ["VISA_DAF", "Visé par le DAF ; en attente de la validation du Directeur Général."],
         ["VALIDE", "Validé par le DG — verrouillé ; ouvre les fichiers de sa tranche."],
         ["REJETE", "Rejeté (avec motif) ; le récapitulatif peut être refait."]],
        largeurs=[4.0, 12.8])
h2("Ordre de mission")
tableau(["Statut", "Signification"],
        [["IMPORTE", "Retranscrit depuis SEMO ; statut conservé jusqu'à la validation de l'état des avances."],
         ["VERIFIE / VISA_DAF", "Valeurs héritées de l'ancien circuit par OM, qui n'existe plus : elles ne sont plus produites."],
         ["VALIDE", "L'état des avances de sa mission a été validé par le DG — payable."],
         ["REJETE", "Rejeté individuellement (reprise de données ; motif requis) ; ses versements sont annulés."],
         ["SOLDE", "Tout ce qui est dû est réglé : versements non nuls confirmés, trop-perçu recouvré, ou OM exonéré validé. Encore amendable si le reliquat n'est ni payé ni recouvré."]],
        largeurs=[4.0, 12.8])
h2("Versement")
tableau(["Statut", "Signification"],
        [["EN_ATTENTE", "Créé, pas encore inclus dans un fichier."],
         ["GENERE", "Inclus dans un fichier généré, non confirmé."],
         ["CONFIRME", "Paiement confirmé après dépôt."],
         ["ANNULE", "Versement d'un OM rejeté : ne sera jamais payé."],
         ["A_RECOUVRER", "Trop-perçu (reliquat négatif après amendement) : à récupérer par retenue sur salaire."],
         ["RECOUVRE", "Trop-perçu régularisé : la retenue sur salaire a été constatée."]],
        largeurs=[4.0, 12.8])
h2("Lot de paiement")
para("Un lot porte aussi un numéro de séquence : 1 pour le lot initial, 2, 3… pour les lots "
     "complémentaires créés après la confirmation du précédent.", italic=True, color=GRIS)
tableau(["Statut", "Signification"],
        [["GENERE", "Fichier généré, régénérable."],
         ["CONFIRME", "Paiement confirmé — définitif."],
         ["ERREUR", "Signalé en erreur — versements remis en attente, régénération autorisée."]],
        largeurs=[4.0, 12.8])
h2("Preuve de mission")
tableau(["Statut", "Signification"],
        [["À vérifier", "Déposée (portail ou guichet), en attente de la décision de la comptabilité."],
         ["Acceptée", "Vérifiée : le reliquat de l'OM est justifié."],
         ["Refusée", "Rejetée avec un motif, visible par l'agent, qui peut déposer une nouvelle preuve."]],
        largeurs=[4.0, 12.8])
h2("Suivi du reliquat (portail agent et fiche de l'OM)")
tableau(["Libellé", "Signification"],
        [["Preuve attendue", "Aucune preuve acceptée ni en cours : le reliquat est retenu."],
         ["En vérification", "Une preuve déposée attend la décision de la comptabilité."],
         ["Preuve acceptée", "Reliquat justifié ; le portail montre ensuite l'étape exacte : contrôle de l'état, "
          "visa du DAF, validation du DG, fichier de paiement, versement."],
         ["Reliquat payé", "Le reliquat a été versé (lot confirmé)."],
         ["Aucun reliquat", "L'OM n'a pas de reliquat à justifier."]],
        largeurs=[4.0, 12.8])

doc.add_page_break()
h1("Annexe B — Barème officiel (FCFA / jour)")
h2("Zone INTERIEUR")
tableau(["Catégorie", "Un repas", "Deux repas", "Journée complète"],
        [["INDICE_SUP_800", "15 000", "30 000", "45 000"],
         ["INDICE_400_799", "10 000", "20 000", "35 000"],
         ["INDICE_INF_400", "8 500", "15 000", "30 000"]],
        largeurs=[4.2, 4.2, 4.2, 4.2])
h2("Zone EXT_ZONE_I")
tableau(["Catégorie", "Journée complète", "Logé+nourri", "Logé seul", "Nourri seul"],
        [["INDICE_SUP_800", "175 000", "60 000", "90 000", "120 000"],
         ["INDICE_400_799", "140 000", "50 000", "70 000", "95 000"],
         ["INDICE_INF_400", "105 000", "35 000", "55 000", "70 000"]],
        largeurs=[3.3, 3.5, 3.3, 3.3, 3.3])
h2("Zones EXT_ZONE_II et EXT_ZONE_III (taux identiques)")
tableau(["Catégorie", "Journée complète", "Logé+nourri", "Logé seul", "Nourri seul"],
        [["INDICE_SUP_800", "105 000", "35 000", "55 000", "70 000"],
         ["INDICE_400_799", "85 000", "30 000", "45 000", "60 000"],
         ["INDICE_INF_400", "65 000", "25 000", "35 000", "45 000"]],
        largeurs=[3.3, 3.5, 3.3, 3.3, 3.3])
para("Note : ces montants sont ceux du barème par défaut et peuvent être ajustés par l'ADMIN dans le "
     "module Barème. Les zones EXT_ZONE_II et EXT_ZONE_III étant identiques, modifier un taux de l'une "
     "met automatiquement l'autre à jour. Référez-vous à l'écran Barème pour les valeurs en vigueur.",
     italic=True, color=GRIS)

doc.add_page_break()
h1("Annexe C — Glossaire")
tableau(["Terme", "Définition"],
        [["SEMO", "Service émetteur des ordres de mission (hors application)."],
         ["OM", "Ordre de mission : 1 enregistrement = 1 bénéficiaire."],
         ["CAV", "Conducteur de véhicule administratif, payé selon sa propre catégorie."],
         ["Per diem", "Indemnité journalière de mission."],
         ["Avance / Reliquat", "Tranches du per diem : 70 % puis le reste par défaut (part paramétrable)."],
         ["Lot", "1 mission × 1 tranche × 1 opérateur = 1 fichier de paiement."],
         ["Lot complémentaire", "Nouveau lot pour les versements devenus payables après la confirmation d'un lot."],
         ["MSISDN", "Numéro de téléphone au format international (229 + numéro)."],
         ["Exonération", "Prise en charge par un tiers : aucun frais alloué."],
         ["Amendement (avenant)", "Ajustement des jours facturés d'un OM après paiement de l'avance ; seul le reliquat bouge."],
         ["Trop-perçu", "Reliquat négatif après amendement à la baisse ; récupéré par retenue sur salaire."],
         ["Preuve de mission", "Pièce attestant la mission (attestation V-SEMO, compte rendu, photos) ; condition du paiement du reliquat."],
         ["Portail agent", "Page publique de dépôt des preuves, sans compte (référence de l'OM + matricule)."],
         ["Numéro de dépôt", "Identifiant d'un envoi de preuves (DEP-AAAA-NNNNN), remis à l'agent."],
         ["Fiche agent d'un compte", "Rattachement d'un compte utilisateur à la fiche agent de son titulaire ; fonde les règles « non bénéficiaire »."],
         ["Exercice / année fiscale", "Période budgétaire paramétrable (année + mois de début) ; année civile par défaut."]],
        largeurs=[4.2, 12.6])

def pied_de_document():
    doc.add_paragraph()
    flag_bar()
    fin = doc.add_paragraph(); fin.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fin.add_run(f"© {date.today().year} ANaTT — Agence Nationale des Transports Terrestres — Bénin")
    r.font.size = Pt(9); r.font.color.rgb = GRIS


pied_de_document()
doc.save(SORTIE)
print("Guide généré :", SORTIE)


# #########################################################################
# GUIDE DE L'AGENT — PORTAIL DES PREUVES DE MISSION (public, sans compte)
# Source : frontend/src/views/preuves/PortailPreuveView.vue, docs/preuves-mission.md
# #########################################################################
doc = nouveau_document()
_liste_etapes = None

flag_bar()
doc.add_paragraph()
if os.path.exists(LOGO):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(LOGO, width=Cm(5))
t = doc.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = t.add_run("Guide de l'agent"); r.bold = True; r.font.size = Pt(28); r.font.color.rgb = VERT
s = doc.add_paragraph(); s.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = s.add_run("Preuves de mission — paiement du reliquat"); r.font.size = Pt(15); r.font.color.rgb = GRIS
s = doc.add_paragraph(); s.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = s.add_run("ANaTT — Agence Nationale des Transports Terrestres\nRépublique du Bénin")
r.font.size = Pt(12); r.font.color.rgb = GRIS
m = doc.add_paragraph(); m.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = m.add_run("Version 1.5.0  •  Décembre 2026"); r.bold = True; r.font.color.rgb = OR
m = doc.add_paragraph(); m.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = m.add_run("Document destiné aux agents bénéficiaires d'un ordre de mission")
r.italic = True; r.font.size = Pt(10); r.font.color.rgb = GRIS
encadre("En bref",
        "Vos frais de mission sont versés en deux fois sur votre compte Mobile Money : l'AVANCE, puis le "
        "RELIQUAT. Le reliquat n'est versé qu'après la preuve que la mission a eu lieu (attestation V-SEMO, "
        "compte rendu signé, photos), acceptée par la comptabilité. Vous déposez cette preuve vous-même sur le "
        "portail de l'ANaTT, sans compte ni mot de passe, depuis un téléphone ou un ordinateur.")
doc.add_page_break()

h1("1. Ce qu'il vous faut")
bullet("L'adresse du portail : elle figure sur votre ordre de mission, dans l'encadré « Preuve de mission — "
       "paiement du reliquat » (elle se termine par « /preuve »).")
bullet("La référence de votre ordre de mission : elle figure en haut de l'ordre de mission.")
bullet("Votre matricule : celui de votre fiche agent.")
bullet("Vos preuves : fichiers PDF, JPG ou PNG (une photo prise au téléphone convient), 5 Mo au plus chacun, "
       "5 fichiers au plus par envoi.")

h1("2. Accéder à votre ordre de mission")
etape("Ouvrez l'adresse du portail dans votre navigateur. Si vous suivez le lien de votre ordre de mission, la "
      "référence est déjà remplie.")
etape("Saisissez la « Référence de l'ordre de mission » et votre « Matricule ».")
etape("Cliquez sur « Accéder à mon ordre de mission ».")
encadre("Si l'accès est refusé",
        "Le message « Référence de l'ordre de mission ou matricule incorrect. » s'affiche quelle que soit "
        "l'erreur : c'est voulu, pour votre sécurité. Vérifiez les deux saisies (sans espace en trop). Après "
        "plusieurs essais rapprochés, le portail demande de patienter une minute (« Trop de tentatives »).")
bullet("Votre accès reste ouvert deux heures dans l'onglet du navigateur. Au-delà, identifiez-vous de nouveau.")
bullet("Sur un ordinateur partagé, cliquez toujours sur « Quitter » en fin de visite.")

h1("3. Lire votre ordre de mission")
para("Le portail affiche la référence de l'OM, votre nom, la mission (objet, destination, dates, nombre de "
     "jours) et deux cartes :")
bullet("Avance : son montant et son état (« Versée » ou « Non encore versée »).")
bullet("Reliquat : son montant et son statut (voir chapitre 6).")
para("Le portail rappelle aussi l'opérateur et la fin du numéro sur lequel le paiement sera fait. Ce numéro est "
     "celui de votre fiche agent : s'il n'est plus le bon, prévenez le service gestionnaire AVANT le paiement.")
capture("54_portail_preuve", "portail agent : ordre de mission et reliquat en vérification")

h1("4. Déposer vos preuves")
para("Pièces acceptées : attestation de mission V-SEMO, compte rendu signé, photos… se rapportant à CETTE mission.")
etape("Cliquez sur « Choisir des fichiers ou prendre une photo » (ou glissez les fichiers dans le cadre). "
      "« Retirer » enlève un fichier choisi par erreur.")
etape("Si vous les connaissez, renseignez la référence de l'attestation, la date de réalisation et le lieu "
      "(facultatif, mais cela accélère la vérification). La date doit tomber dans la période de la mission.")
etape("Cochez « Je certifie que ces documents sont authentiques et se rapportent à cette mission. »")
etape("Cliquez sur « Envoyer mes preuves ».")
para("Le portail confirme : « Preuves bien reçues — dépôt DEP-… ». Notez ce numéro de dépôt : il identifie votre "
     "envoi auprès de la comptabilité.")
encadre("Attention",
        "Le type de chaque fichier est contrôlé sur son contenu : un fichier renommé ou illisible est refusé. "
        "Une même attestation ne peut justifier qu'un seul ordre de mission. La certification engage votre "
        "responsabilité.")

h1("5. Si votre preuve est refusée")
para("Un encadré rouge « Votre preuve a été refusée — dépôt DEP-… » s'affiche en tête de page avec le motif "
     "donné par la comptabilité (par exemple : « Attestation d'une autre mission : déposez celle de la mission à "
     "Grand-Popo. »). Corrigez ce point, puis déposez une nouvelle preuve avec le formulaire juste en dessous. "
     "La liste « Mes dépôts », en bas de page, garde l'historique de vos envois, leur statut et les motifs de refus.")

h1("6. Suivre votre reliquat")
tableau(["Statut du reliquat", "Ce que cela veut dire"],
        [["Preuve attendue", "Aucune preuve acceptée : déposez votre attestation pour recevoir le reliquat."],
         ["En vérification", "Votre dépôt est en cours de vérification par la comptabilité."],
         ["Preuve acceptée", "Votre reliquat est justifié ; le portail affiche ensuite l'étape en cours."],
         ["Reliquat payé", "Le reliquat a été versé sur votre compte Mobile Money."],
         ["Aucun reliquat", "Cet ordre de mission ne comporte pas de reliquat à justifier : rien à déposer."]],
        largeurs=[4.0, 12.8])
para("Une fois la preuve acceptée, le portail montre le parcours de votre reliquat, l'étape en cours étant "
     "marquée « en cours » :")
etape("Preuve acceptée.")
etape("Contrôle de l'état des reliquats de la mission.")
etape("Visa du DAF.")
etape("Validation du DG.")
etape("Fichier de paiement (préparé puis déposé chez l'opérateur Mobile Money).")
etape("Versement.")
bullet("Le reliquat n'est mis en paiement qu'après le versement de votre avance : tant que l'avance n'est pas "
       "versée, le portail l'indique.")
bullet("« Reliquat hors de l'état signé » : votre preuve a été acceptée après l'établissement de l'état des "
       "reliquats. La comptabilité doit reprendre l'état pour vous y inscrire : rapprochez-vous d'elle.")
bullet("Reliquat justifié : aucune autre pièce n'est nécessaire. Utilisez « Ajouter une pièce » seulement si la "
       "comptabilité vous le demande.")

h1("7. Questions fréquentes")
tableau(["Question", "Réponse"],
        [["Je ne peux pas déposer moi-même.", "Remettez vos pièces à la comptabilité (papier ou e-mail) : elle "
          "les dépose pour vous au guichet. Vous suivez ensuite votre reliquat sur le portail."],
         ["Je n'ai qu'un téléphone.", "Le portail fonctionne sur téléphone : photographiez l'attestation, bien "
          "à plat et lisible, directement depuis le formulaire."],
         ["Faut-il une preuve pour l'avance ?", "Non. Seul le reliquat est soumis à la preuve de mission."],
         ["Le numéro de paiement affiché n'est plus le mien.", "Prévenez le service gestionnaire avant le "
          "paiement : le versement part sur le numéro de votre fiche agent."],
         ["Mes documents sont-ils protégés ?", "Ils sont conservés sur le serveur de l'ANaTT et consultés "
          "uniquement par le personnel habilité. Votre accès au portail est limité à votre ordre de mission."]],
        largeurs=[5.6, 11.2])

pied_de_document()
doc.save(SORTIE_AGENT)
print("Guide généré :", SORTIE_AGENT)


# #########################################################################
# FICHES RÉFLEXES PAR PROFIL (2 à 3 pages, à remettre à chaque utilisateur)
# Sources : docs/workflows-par-profil.md, navigation.ts, EtatDetailView.vue,
# PaiementGeneration.vue, docs/preuves-mission.md. Matrice par défaut.
# #########################################################################
DOSSIER_FICHES = os.path.join(ICI, "fiches-reflexes")


def fiche_reflexe(fichier, profil, role, menu, taches, vigilance, notifications, chapitres):
    """taches : [(titre, [étapes], note ou None)]."""
    global doc, _liste_etapes
    doc = nouveau_document()
    _liste_etapes = None
    flag_bar()
    if os.path.exists(LOGO):
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(LOGO, width=Cm(3.5))
    t = doc.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run(f"Fiche réflexe — {profil}"); r.bold = True; r.font.size = Pt(22); r.font.color.rgb = VERT
    s = doc.add_paragraph(); s.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = s.add_run("Gestion des ordres de mission ANaTT  •  version 1.5  •  décembre 2026")
    r.font.size = Pt(10); r.font.color.rgb = GRIS
    encadre("Votre rôle", role)
    h1("Vos écrans")
    tableau(["Menu", "Pour quoi faire"], menu, largeurs=[5.0, 11.8])
    h1("Pas à pas")
    for titre, etapes, note in taches:
        h2(titre)
        for e in etapes:
            etape(e)
        if note:
            para(note, italic=True, color=GRIS)
    h1("Points de vigilance")
    for v in vigilance:
        bullet(v)
    h1("Vous êtes prévenu (cloche et e-mail) quand…")
    for n in notifications:
        bullet(n)
    para(f"Pour aller plus loin : Guide utilisateur ANaTT, chapitres {chapitres}. Les droits décrits ici sont "
         "ceux du profil par défaut ; votre administrateur a pu les ajuster.", italic=True, color=GRIS)
    pied_de_document()
    os.makedirs(DOSSIER_FICHES, exist_ok=True)
    chemin = os.path.join(DOSSIER_FICHES, fichier)
    doc.save(chemin)
    print("Fiche générée :", chemin)


NON_BENEFICIAIRE = ("Si votre compte est rattaché à votre fiche agent, l'application refuse que vous agissiez sur un "
                    "dossier où vous êtes bénéficiaire (« Vous êtes bénéficiaire de … : … revient à une autre "
                    "personne. ») : un autre titulaire du même droit s'en charge.")
REJET_ETAT = ("Rejeter l'état", [
    "Cliquez sur « Rejeter ».",
    "Saisissez un motif précis (10 caractères au moins) : le gestionnaire le lira pour corriger.",
    "Cliquez sur « Confirmer le rejet ». Les signatures déjà apposées sont effacées ; les OM gardent leur statut "
    "et le gestionnaire est prévenu.",
], None)

fiche_reflexe(
    "Fiche-reflexe-Gestionnaire-OM.docx", "Gestionnaire OM",
    "Vous retranscrivez dans l'application les ordres de mission émis par SEMO, tenez à jour le référentiel des "
    "agents et établissez les états de paiement de chaque mission : l'état des avances, puis l'état des reliquats. "
    "Vous êtes le seul profil qui saisit les données ; vous ne signez ni ne payez.",
    [
        ["Ordres de Mission › Retranscrire", "Saisir une mission et ses bénéficiaires (participants et CAV)."],
        ["Missions", "Suivre chaque mission ; un clic ouvre son état de paiement (onglets Avances / Reliquats)."],
        ["États de paiement", "Établir, rafraîchir ou refaire un récapitulatif ; télécharger le brouillon."],
        ["Ordres de Mission", "Fiche de l'OM : « PDF de l'OM », « Historique », « Amender »."],
        ["Personnel › Nouvel agent, Import CSV", "Référentiel des agents : identité, indice ou salaire brut, "
         "téléphone et opérateur de paiement."],
        ["Paiements, Barèmes, Rapports", "Consultation."],
    ],
    [
        ("Retranscrire une mission", [
            "Ouvrez Ordres de Mission › « Retranscrire ».",
            "Étape 1 : objet, destination (la zone en est déduite), dates de départ et de retour, prise en charge "
            "par un tiers le cas échéant (exonération : aucun frais).",
            "Étape 2 : pour chaque bénéficiaire, l'agent, sa référence SEMO, son rôle (participant ou CAV), le type "
            "de prise en charge et le nombre de jours — ou la « Répartition détaillée par type de repas » — et le "
            "transport éventuel. Le per diem se calcule en direct.",
            "Étape 3 : vérifiez le récapitulatif (avance / reliquat) et enregistrez. Les OM naissent au statut IMPORTE.",
            "Transmettez à chaque agent le PDF de son OM (fiche › « PDF de l'OM ») : son encadré lui explique comment "
            "déposer sa preuve de mission pour toucher le reliquat.",
        ], None),
        ("Établir l'état des avances", [
            "Ouvrez Missions et cliquez sur la mission : l'écran de son état de paiement s'affiche, onglet Avances.",
            "Cliquez sur « Établir le récapitulatif ». L'état naît en BROUILLON et le contrôleur est prévenu.",
            "Relisez l'épreuve (« Télécharger le brouillon »). Si un OM change avant le contrôle, cliquez sur "
            "« Rafraîchir ».",
        ], None),
        ("Établir l'état des reliquats", [
            "Attendez la validation de l'état des avances par le DG : l'onglet Reliquats se déverrouille.",
            "Vérifiez que la comptabilité a accepté les preuves de mission : seuls les OM justifiés entrent dans l'état.",
            "Cliquez sur « Établir le récapitulatif ». Les OM sans preuve acceptée sont listés à part (« écarté(s) faute "
            "de preuve acceptée ») ; tant que l'état est en brouillon, chaque preuve acceptée l'y ajoute toute seule.",
        ], "Une fois l'état contrôlé, sa liste est arrêtée : un OM justifié plus tard n'y entrera qu'après un rejet "
           "de l'état et un nouveau récapitulatif."),
        ("Reprendre un état rejeté", [
            "Lisez le motif (cloche, e-mail et écran de l'état).",
            "Corrigez la cause : amendement d'un OM, fiche d'un agent…",
            "Cliquez sur « Refaire le récapitulatif » : l'état repart en brouillon vers le contrôleur.",
        ], None),
        ("Amender un OM (rallonge ou réduction)", [
            "Sur la fiche de l'OM, cliquez sur « Amender ».",
            "Saisissez le nouveau nombre de jours (un champ par type de prise en charge si l'OM en a plusieurs) et "
            "un motif d'au moins 10 caractères.",
            "Cliquez sur « Enregistrer l'amendement » : l'avance déjà engagée ne bouge pas, seul le reliquat "
            "absorbe l'écart (il peut devenir un trop-perçu).",
        ], None),
    ],
    [
        "La référence SEMO est unique, et un agent ne figure qu'une fois par mission.",
        "Le téléphone et l'opérateur de paiement viennent de la fiche agent, jamais de l'OM : tenez-la à jour avant "
        "les paiements. Un agent sans indice ni salaire brut est refusé (la catégorie en dépend).",
        "L'amendement est refusé si un état de la mission est en cours de signature (faites-le rejeter d'abord), si "
        "un fichier de paiement contenant l'OM attend son dépôt, si le reliquat est déjà payé, si un trop-perçu est "
        "déjà recouvré ou si l'état des reliquats est validé : le message dit lequel.",
        "Une mission garde la part d'avance en vigueur le jour de sa retranscription (70 % par défaut).",
    ],
    ["un état de paiement est rejeté (avec le motif) ;", "un OM est rejeté ;", "un lot de paiement est confirmé."],
    "5, 6, 7.1 et 8",
)

fiche_reflexe(
    "Fiche-reflexe-Controleur.docx", "Contrôleur",
    "Étape 1 du circuit de validation : vous contrôlez la conformité de chaque état de paiement — l'état des "
    "avances, puis l'état des reliquats — avant qu'il ne monte au DAF. Votre contrôle n'ouvre aucun paiement.",
    [
        ["États de paiement", "Votre file de travail, ouverte sur les états en brouillon qui attendent votre contrôle."],
        ["Missions, Ordres de Mission", "Vérifier les OM d'un état : fiche, PDF, historique."],
        ["Audit", "Journal des actions : qui a fait quoi, quand."],
        ["Personnel, Paiements, Barèmes, Rapports", "Consultation."],
    ],
    [
        ("Contrôler un état", [
            "Ouvrez « États de paiement » et cliquez sur l'état à contrôler.",
            "Relisez les bénéficiaires, les jours, les catégories, les montants et le total en lettres ; au besoin, "
            "« Télécharger le brouillon » ou ouvrez la fiche d'un OM.",
            "État des reliquats : vérifiez aussi le bordereau des preuves de mission (A-1, A-2…) et la liste des "
            "bénéficiaires écartés faute de preuve.",
            "Si vous disposez du numéro de registre, saisissez-le et cliquez sur « Enregistrer ».",
            "Cliquez sur « Contrôler ». L'état passe CONTRÔLÉ et le DAF est prévenu.",
        ], None),
        REJET_ETAT,
        ("Mission sans état de paiement (reprise de données)", [
            "Ouvrez la fiche de l'OM au statut IMPORTE.",
            "Cliquez sur « Valider », ou sur « Rejeter » avec un motif : ses versements en attente sont alors annulés.",
        ], "Ces boutons disparaissent dès qu'un état existe pour la mission."),
    ],
    [
        "Contrôler l'état des reliquats fige ses preuves et sa liste de bénéficiaires : un OM justifié ensuite n'y "
        "entrera qu'après un rejet de l'état. Assurez-vous avec la comptabilité que les preuves attendues sont traitées.",
        "Ayant contrôlé un état, vous ne pourrez ni le viser ni le valider (séparation des tâches).",
        NON_BENEFICIAIRE,
        "Le rejet reste possible jusqu'à la validation finale du DG.",
    ],
    ["le récapitulatif d'un état est établi ou rafraîchi (avances ou reliquats)."],
    "2.3, 7 et 12",
)

fiche_reflexe(
    "Fiche-reflexe-DAF.docx", "DAF",
    "Étape 2 du circuit : vous apposez le visa « Vu » sur l'état de paiement contrôlé. Votre visa n'ouvre aucun "
    "paiement : l'état attend encore la validation du Directeur Général.",
    [
        ["États de paiement", "Votre file de travail, ouverte sur les états contrôlés qui attendent votre visa."],
        ["Missions, Ordres de Mission", "Vérifier les OM d'un état : fiche, PDF, historique."],
        ["Audit", "Journal des actions : qui a fait quoi, quand."],
        ["Personnel, Paiements, Barèmes, Rapports", "Consultation."],
    ],
    [
        ("Viser un état", [
            "Ouvrez « États de paiement » et cliquez sur l'état contrôlé.",
            "Relisez le circuit (signature du contrôleur), les montants et le total en lettres. État des reliquats : "
            "bordereau des preuves, bénéficiaires écartés et trop-perçus (mentionnés hors total).",
            "Complétez le numéro de registre s'il manque (« Enregistrer »).",
            "Cliquez sur « Apposer le visa DAF ». L'état passe VISÉ DAF et le Directeur Général est prévenu.",
        ], None),
        REJET_ETAT,
        ("Mission sans état de paiement", [
            "Vous pouvez rejeter un OM au statut IMPORTE depuis sa fiche (« Rejeter », motif d'au moins 10 "
            "caractères) ; sa validation revient au contrôleur.",
        ], None),
    ],
    [
        "Vous ne visez pas un état que vous avez vous-même contrôlé.",
        NON_BENEFICIAIRE,
        "Aucune délégation n'est prévue : l'application étant en ligne, vous pouvez viser de n'importe où.",
    ],
    ["un état de paiement est contrôlé et attend votre visa."],
    "2.3, 7 et 12",
)

fiche_reflexe(
    "Fiche-reflexe-DG.docx", "Directeur Général",
    "Étape 3 et dernière : votre validation arrête définitivement l'état de paiement. Pour l'état des avances, "
    "elle rend les ordres de mission VALIDÉS, fige les avances et ouvre les fichiers d'avance ; pour l'état des "
    "reliquats, elle ouvre les fichiers de reliquat.",
    [
        ["États de paiement", "Votre file de travail, ouverte sur les états visés par le DAF qui attendent votre "
         "validation."],
        ["Missions, Ordres de Mission", "Vérifier les OM d'un état : fiche, PDF, historique."],
        ["Audit", "Journal des actions : qui a fait quoi, quand."],
        ["Personnel, Paiements, Barèmes, Rapports", "Consultation."],
    ],
    [
        ("Valider un état", [
            "Ouvrez « États de paiement » et cliquez sur l'état visé par le DAF.",
            "Relisez le circuit (contrôle et visa), les montants et le total en lettres.",
            "Vérifiez le numéro de registre ; saisissez-le s'il manque et cliquez sur « Enregistrer ». Il est "
            "obligatoire et unique, puis figé par la validation.",
            "Cliquez sur « Valider définitivement ». L'état passe VALIDÉ et l'agent financier est prévenu.",
        ], None),
        REJET_ETAT,
        ("Obtenir les documents signés", [
            "Sur l'écran de l'état, « Télécharger l'état » donne le PDF définitif, sans filigrane, signé.",
            "Quand les deux états (avances et reliquats) sont validés, « Télécharger l'état général » donne le "
            "document de clôture de la mission, avec ce qui a été payé et ce qui reste à payer.",
        ], None),
    ],
    [
        "La validation est définitive : rejetez plutôt en cas de doute, avec un motif.",
        "Sans numéro de registre, ou avec un numéro déjà attribué, la validation est refusée.",
        "Vous ne validez pas un état que vous avez contrôlé ou visé.",
        NON_BENEFICIAIRE,
        "Vous autorisez, l'agent financier exécute : vous ne générez ni ne confirmez les paiements.",
    ],
    ["un état de paiement est visé par le DAF et attend votre validation."],
    "2.3 et 7",
)

fiche_reflexe(
    "Fiche-reflexe-Agent-financier.docx", "Agent financier",
    "Vous exécutez les paiements autorisés par le Directeur Général : génération des fichiers MTN (.txt) et Moov "
    "(.xlsx), dépôt sur les plateformes des opérateurs, confirmation. Vous vérifiez aussi les preuves de mission "
    "qui conditionnent le reliquat, et suivez les trop-perçus. Vous ne signez aucun état.",
    [
        ["Paiements › Générer MTN / Générer Moov", "Choisir mission et tranche, générer le fichier, confirmer le paiement."],
        ["Paiements", "Liste des lots (généré, confirmé, en erreur) et re-téléchargement des fichiers."],
        ["Preuves de mission", "File de vérification des preuves déposées par les agents."],
        ["Paiements › Régularisations", "Trop-perçus à recouvrer par retenue sur salaire."],
        ["Paiements › Statuts, Historique", "Synthèse par opérateur et versements confirmés."],
    ],
    [
        ("Payer une tranche", [
            "Après l'avis « état validé », ouvrez « Générer MTN » (puis « Générer Moov »).",
            "Choisissez la mission et la tranche (avance ou reliquat) ; lisez l'aperçu des bénéficiaires et ses bandeaux.",
            "Cliquez sur « Générer le fichier.txt » (MTN) ou « Générer le fichier.xlsx » (Moov) : le fichier se "
            "télécharge et le lot passe GÉNÉRÉ.",
            "Déposez le fichier sur la plateforme de l'opérateur.",
            "Après un dépôt réussi, revenez sur l'écran et cliquez sur « Confirmer le paiement ».",
        ], "Un bénéficiaire devenu payable après la confirmation part dans un lot complémentaire : le bouton devient "
           "« Générer le lot complémentaire »."),
        ("Dépôt échoué", [
            "Cliquez sur « Marquer en erreur » : les versements redeviennent en attente.",
            "Faites corriger la fiche agent si le numéro ou l'opérateur était faux.",
            "Cliquez sur « Régénérer le fichier… », déposez-le, puis confirmez.",
        ], None),
        ("Vérifier les preuves de mission", [
            "Ouvrez « Preuves de mission », onglet « À vérifier » (dans l'ordre d'arrivée).",
            "Ouvrez une preuve : lisez le fichier et les « Contrôles automatiques » (référence jamais utilisée, date "
            "dans la période de la mission).",
            "Complétez la référence, la date et le lieu, puis cliquez sur « Accepter » — ou sur « Refuser » avec un "
            "motif que l'agent lira sur le portail.",
        ], "Pièces remises sur papier ou par e-mail : fiche de l'OM › bloc « Preuves de mission » › « Déposer au "
           "guichet ». Traitez les preuves avant l'établissement de l'état des reliquats."),
        ("Recouvrer un trop-perçu", [
            "Ouvrez « Régularisations » et cliquez sur « Document » : remettez le document de retenue à la RH.",
            "Une fois la retenue appliquée, cliquez sur « Marquer recouvré ».",
        ], None),
    ],
    [
        "Un reliquat n'est payable qu'avec une preuve acceptée, s'il figure dans l'état des reliquats signé et si "
        "l'avance du même OM est confirmée : les bandeaux de l'aperçu indiquent les bénéficiaires retenus.",
        "Ne confirmez qu'après un dépôt réussi : un lot confirmé est définitif et ses versements ne seront jamais "
        "repayés.",
        "Un lot généré non confirmé bloque l'amendement de ses OM : confirmez-le ou marquez-le en erreur sans tarder.",
        "Vous ne générez ni ne confirmez un lot où vous êtes payé, ne vérifiez pas votre propre preuve et ne "
        "constatez pas votre propre recouvrement : un collègue s'en charge.",
        "Un opérateur fermé dans les Paramètres ne peut plus être généré (bouton grisé).",
    ],
    ["un état de paiement est validé (fichiers ouverts) ;", "un OM est validé (mission sans état) ;",
     "un amendement crée un trop-perçu."],
    "2.3, 9 et 9.6",
)

fiche_reflexe(
    "Fiche-reflexe-Administrateur.docx", "Administrateur",
    "L'administrateur (ADMIN) gère les comptes, le référentiel des agents et le barème, et consulte le journal "
    "d'audit ; il supervise sans signer ni payer. Le super administrateur (SUPER_ADMIN) a en plus la main sur la "
    "matrice des droits, les signatures du circuit, les paramètres, la messagerie et les sauvegardes. Les gestes "
    "réservés au super administrateur sont signalés « (super admin) ».",
    [
        ["Utilisateurs, Nouvel utilisateur", "Créer, modifier (rôle, fiche agent), activer ou désactiver, "
         "réinitialiser le mot de passe, supprimer un compte."],
        ["Utilisateurs › Matrice des permissions", "Consulter les droits de chaque profil ; les modifier et créer des "
         "rôles (super admin)."],
        ["Utilisateurs › icône « Permissions »", "Droits individuels d'un compte : consulter ; accorder ou retirer "
         "(super admin)."],
        ["Barèmes › Configurer", "Taux journaliers du per diem."],
        ["Personnel", "Référentiel des agents."],
        ["Audit", "Journal des actions : qui a fait quoi, quand, d'où."],
        ["Signatures (super admin)", "Identité et paraphe du contrôleur, du DAF et du Directeur Général."],
        ["Paramètres, Messagerie, Sauvegardes (super admin)", "Réglages de l'application, serveur d'e-mail, "
         "sauvegarde et restauration de la base."],
    ],
    [
        ("Ouvrir un compte", [
            "Ouvrez Utilisateurs › « Nouvel utilisateur ».",
            "Saisissez le nom, le ou les prénoms, l'e-mail professionnel, le téléphone, la fonction et le rôle.",
            "Saisissez un mot de passe initial ou cliquez sur « Générer » (au moins 12 caractères, avec majuscules, "
            "minuscules, chiffres et symboles).",
            "Si la personne peut aussi partir en mission, choisissez sa « Fiche agent ».",
            "Laissez « Activer le compte immédiatement » coché et cliquez sur « Créer l'utilisateur ».",
            "Communiquez le mot de passe initial de façon sûre : l'utilisateur devra le changer à sa première connexion.",
        ], "L'application n'envoie pas les identifiants par e-mail : c'est à vous de les transmettre. La fonction "
           "saisie est imprimée sous la signature de la personne quand l'écran « Signatures » n'en donne pas."),
        ("Changer le rôle ou rattacher la fiche agent", [
            "Dans la liste des utilisateurs, cliquez sur l'icône « Modifier le rôle et la fiche agent ».",
            "Dans la fenêtre « Modifier le compte », choisissez le rôle et/ou la fiche agent, puis cliquez sur "
            "« Enregistrer ».",
        ], "Un changement de rôle déconnecte aussitôt l'utilisateur ; ses nouveaux droits valent à sa reconnexion."),
        ("Mot de passe perdu", [
            "Cliquez sur l'icône « Réinitialiser le mot de passe » du compte.",
            "Copiez le mot de passe temporaire affiché (« Copier ») : il ne sera plus montré.",
            "Communiquez-le de façon sûre. Les sessions de l'utilisateur sont fermées et il devra choisir un nouveau "
            "mot de passe à la connexion.",
        ], "L'utilisateur peut aussi se servir lui-même de « Mot de passe oublié ? » sur l'écran de connexion."),
        ("Départ ou changement de titulaire", [
            "Désactivez le compte de la personne qui part (icône « Désactiver ») plutôt que de le supprimer : son "
            "historique reste lisible et ses sessions sont fermées.",
            "Attribuez le rôle (CONTROLEUR, DAF, DG…) au nouveau titulaire et rattachez sa fiche agent.",
            "(super admin) Mettez à jour son nom, sa fonction et son paraphe dans « Signatures ».",
        ], None),
        ("Ajuster les droits (super admin)", [
            "Matrice des permissions : cochez ou décochez les droits d'un profil, puis « Enregistrer les "
            "modifications » ; « Réinitialiser … » rend au profil ses droits par défaut ; « Créer le rôle » ajoute "
            "un profil sur mesure.",
            "Pour une seule personne : icône « Permissions » du compte, accordez ou retirez un droit, puis "
            "« Enregistrer ».",
        ], "Chaque modification est tracée au journal d'audit ; elle vaut à la prochaine connexion de l'utilisateur."),
        ("Signatures du circuit (super admin)", [
            "Ouvrez « Signatures » : pour le contrôleur, le DAF et le DG, saisissez nom, prénoms et fonction, puis "
            "« Enregistrer les identités ».",
            "Cliquez sur « Téléverser la signature » pour chaque paraphe scanné (PNG ou JPEG, 500 Ko au plus).",
        ], "Ces identités sont imprimées sur les états de paiement ; un état déjà signé n'est jamais réécrit."),
        ("Sauvegarder et restaurer (super admin)", [
            "Une sauvegarde automatique a lieu chaque nuit à 02:00 ; « Nouvelle sauvegarde » en crée une sur-le-champ, "
            "à faire avant toute opération sensible.",
            "Téléchargez régulièrement une sauvegarde (icône « Télécharger ») pour en garder une copie hors du serveur.",
            "Pour restaurer : icône « Restaurer », recopiez le nom du fichier, puis « Restaurer ». Une sauvegarde de "
            "sécurité de l'état courant est prise juste avant.",
        ], "Une restauration efface tout ce qui a été saisi après la sauvegarde choisie : prévenez les utilisateurs."),
    ],
    [
        "Rattachez la fiche agent de toute personne qui peut être bénéficiaire d'une mission (signataires, agents "
        "financiers…) : sans ce lien, les règles « non bénéficiaire » ne la reconnaissent pas. Une fiche ne se "
        "rattache qu'à un seul compte.",
        "Prévoyez au moins deux titulaires pour chaque droit du circuit (contrôler, viser, valider, générer et "
        "confirmer les paiements, vérifier les preuves) : quand le titulaire est bénéficiaire, l'action revient à "
        "un autre.",
        "Un même profil ou compte ne peut pas à la fois valider l'état (DG) et générer ou confirmer les paiements : "
        "la modification est refusée et les comptes concernés sont nommés.",
        "Il reste toujours au moins un super administrateur actif ; personne ne peut désactiver ni supprimer son "
        "propre compte ; seul un super administrateur agit sur un autre super administrateur.",
        "(super admin) « Enregistrer tout » dans Paramètres applique tous les onglets à la fois : relisez-les. "
        "N'activez « Forcer HTTPS » que si l'adresse commence déjà par https://, et vérifiez que le mode "
        "maintenance est désactivé. Une nouvelle part d'avance ne vaut que pour les OM retranscrits ensuite.",
        "(super admin) La sauvegarde porte sur la base de données seulement : réglages, paraphes, PDF, fichiers de "
        "paiement et preuves de mission se sauvegardent avec le dossier « storage » du serveur (hébergement).",
    ],
    ["un lot de paiement est confirmé (ADMIN). Le super administrateur n'est jamais notifié : après un changement "
     "dans « Messagerie », vérifiez l'envoi avec « Envoyer un e-mail de test »."],
    "2, 7.4, 10, 12 et 13",
)
