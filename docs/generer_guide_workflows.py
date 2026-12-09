# -*- coding: utf-8 -*-
"""
Génère le GUIDE UTILISATEUR PAR PROFIL (workflows illustrés pas à pas) :
    docs/Guide-Utilisateur-Workflows-ANaTT.docx  (+ .pdf si LibreOffice est disponible)

Complément du guide général (generer_guide_utilisateur.py, organisé par module) : celui-ci
est organisé par GROUPE D'UTILISATEURS et suit chaque workflow de bout en bout, avec les
captures de l'application réelle produites par docs/capturer_workflows.cjs
(docs/ecrans/workflows/*.jpg). Sur les captures, les repères rouges numérotés désignent,
dans l'ordre, les zones sur lesquelles l'utilisateur agit ; les étapes du texte y renvoient.

Usage :
    node docs/capturer_workflows.cjs        # captures (base fraîchement seedée, cf. en-tête du script)
    python docs/generer_guide_workflows.py  # document
Dépendances : python-docx, Pillow ; LibreOffice (soffice) facultatif pour le PDF.

Le contenu suit l'implémentation (matrice par défaut de config/profils.php, circuits de
docs/circuits-validation.md, preuves de docs/preuves-mission.md, amendement de
docs/amendement-om.md). À régénérer après toute évolution fonctionnelle.
"""
import json
import os
import shutil
import subprocess

from docx import Document
from docx.enum.section import WD_ORIENT  # noqa: F401  (conservé pour une variante paysage)
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

ICI = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(ICI, "logoannat.png")
CAPTURES = os.path.join(ICI, "ecrans", "workflows")
SORTIE = os.path.join(ICI, "Guide-Utilisateur-Workflows-ANaTT.docx")
EDITION = "Édition du 9 décembre 2026"

VERT = RGBColor(0x1D, 0x9E, 0x4F)
VERT_FONCE = RGBColor(0x0A, 0x3D, 0x1F)
OR = RGBColor(0xB8, 0x89, 0x1A)
ROUGE = RGBColor(0xCE, 0x11, 0x26)
GRIS = RGBColor(0x4B, 0x55, 0x63)
BLANC = RGBColor(0xFF, 0xFF, 0xFF)

LARGEUR_MAX = 16.0   # cm
HAUTEUR_MAX = 20.5   # cm : une capture tient toujours sur une page

with open(os.path.join(CAPTURES, "index.json"), encoding="utf-8") as f:
    TITRES = {c["id"]: c["titre"] for c in json.load(f)["captures"]}

# ─────────────────────────────────────────────────────────────── Mise en forme

doc = Document()
_n = doc.styles["Normal"]
_n.font.name = "Calibri"
_n.font.size = Pt(10.5)
_n.paragraph_format.space_after = Pt(5)
for i, taille in [(1, 18), (2, 14), (3, 12)]:
    s = doc.styles[f"Heading {i}"]
    s.font.name = "Calibri"
    s.font.size = Pt(taille)
    s.font.bold = True
    s.font.color.rgb = VERT if i == 1 else (VERT_FONCE if i == 2 else OR)
    s.paragraph_format.keep_with_next = True
for sec in doc.sections:
    sec.top_margin = sec.bottom_margin = Cm(2)
    sec.left_margin = sec.right_margin = Cm(2.2)

numero_figure = 0
numero_etape = 0
sommaire = []          # (niveau, titre) — sommaire statique (lisible aussi en PDF)


def shade(cell, hexa):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hexa)
    tcPr.append(shd)


def texte_cellule(cell, texte, bold=False, color=None, size=9.5, align=None):
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(1)
    if align:
        p.alignment = align
    _riche(p, texte, size=size, bold=bold, color=color)


def _riche(p, texte, size=None, bold=False, color=None, italic=False):
    """Écrit `texte` en interprétant **gras** (paires d'astérisques)."""
    morceaux = texte.split("**")
    for i, m in enumerate(morceaux):
        if not m:
            continue
        r = p.add_run(m)
        r.bold = bold or (i % 2 == 1)
        r.italic = italic
        if size:
            r.font.size = Pt(size)
        if color is not None:
            r.font.color.rgb = color


def barre_tricolore():
    t = doc.add_table(rows=1, cols=3)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for c, coul in zip(t.rows[0].cells, ["1D9E4F", "D4A843", "CE1126"]):
        shade(c, coul)
        c.paragraphs[0].paragraph_format.space_after = Pt(0)
        c.paragraphs[0].add_run(" ").font.size = Pt(2)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def saut_page():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def h1(t, nouvelle_page=True):
    global numero_etape
    if nouvelle_page:
        saut_page()
    doc.add_heading(t, level=1)
    sommaire.append((1, t))
    numero_etape = 0


def h2(t):
    global numero_etape
    doc.add_heading(t, level=2)
    sommaire.append((2, t))
    numero_etape = 0


def h3(t):
    global numero_etape
    doc.add_heading(t, level=3)
    numero_etape = 0


def para(t, italic=False, color=None, size=None):
    p = doc.add_paragraph()
    _riche(p, t, italic=italic, color=color, size=size)
    return p


def puce(t):
    p = doc.add_paragraph(style="List Bullet")
    _riche(p, t)
    p.paragraph_format.space_after = Pt(2)


PASTILLES = "①②③④⑤⑥⑦⑧⑨⑩"


def r(n):
    """Renvoi au repère n de la capture : ①, ②…"""
    return PASTILLES[n - 1]


def etape(t):
    """Étape numérotée d'une procédure (la numérotation repart à chaque titre)."""
    global numero_etape
    numero_etape += 1
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.9)
    p.paragraph_format.first_line_indent = Cm(-0.9)
    p.paragraph_format.space_after = Pt(3)
    n = p.add_run(f"{numero_etape}.\t")
    n.bold = True
    n.font.color.rgb = VERT
    _riche(p, t)


def encadre(titre, t, couleur="EDFAF2", bord=VERT):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = tbl.rows[0].cells[0]
    shade(c, couleur)
    p = c.paragraphs[0]
    r1 = p.add_run(titre + "  ")
    r1.bold = True
    r1.font.color.rgb = bord
    r1.font.size = Pt(10)
    _riche(p, t, size=10)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def attention(t):
    encadre("Attention.", t, "FDECEE", ROUGE)


def conseil(t):
    encadre("Bon à savoir.", t, "FBF3E0", OR)


def figure(cle, legende=None):
    """Capture réelle, dimensionnée pour tenir sur une page, avec sa légende numérotée."""
    global numero_figure
    chemin = os.path.join(CAPTURES, f"{cle}.jpg")
    if not os.path.exists(chemin):
        print(f"  capture absente : {cle}.jpg")
        return
    with Image.open(chemin) as im:
        w, h = im.size
    largeur = LARGEUR_MAX
    if largeur * h / w > HAUTEUR_MAX:
        largeur = HAUTEUR_MAX * w / h
    numero_figure += 1
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(chemin, width=Cm(largeur))
    leg = doc.add_paragraph()
    leg.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = leg.add_run(f"Figure {numero_figure} — {legende or TITRES.get(cle, cle)}")
    run.italic = True
    run.font.size = Pt(9)
    run.font.color.rgb = GRIS


def tableau(entetes, lignes, largeurs=None, taille=9.5):
    t = doc.add_table(rows=1, cols=len(entetes))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.style = "Table Grid"
    for j, e in enumerate(entetes):
        c = t.rows[0].cells[j]
        shade(c, "1D9E4F")
        texte_cellule(c, e, bold=True, color=BLANC, size=taille)
    for k, ligne in enumerate(lignes):
        cells = t.add_row().cells
        for j, val in enumerate(ligne):
            texte_cellule(cells[j], str(val), size=taille)
            if k % 2 == 1:
                shade(cells[j], "F4FBF7")
    if largeurs:
        t.autofit = False
        for j, w in enumerate(largeurs):
            t.columns[j].width = Cm(w)
        for row in t.rows:
            for j, w in enumerate(largeurs):
                row.cells[j].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t


def fiche_profil(role, menu, ecran, notifie):
    """Encart d'ouverture d'un chapitre de profil."""
    tableau(["", ""], [
        ["Votre rôle", role],
        ["Votre menu", menu],
        ["Votre écran de travail", ecran],
        ["Vous êtes prévenu quand…", notifie],
    ], largeurs=[4.2, 12.4])


def pied_de_page():
    for sec in doc.sections:
        p = sec.footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r1 = p.add_run("ANaTT — Guide utilisateur par profil · page ")
        r1.font.size = Pt(8)
        r1.font.color.rgb = GRIS
        run = p.add_run()
        for typ, txt in (("begin", None), (None, "PAGE"), ("end", None)):
            if typ:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), typ)
            else:
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = txt
            run._r.append(el)
        run.font.size = Pt(8)


# =====================================================================
# PAGE DE GARDE
# =====================================================================
barre_tricolore()
if os.path.exists(LOGO):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(LOGO, width=Cm(7))
for _ in range(2):
    doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
t = p.add_run("GUIDE UTILISATEUR")
t.bold = True
t.font.size = Pt(28)
t.font.color.rgb = VERT
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
t = p.add_run("Les workflows de l'application, pas à pas, par groupe d'utilisateurs")
t.font.size = Pt(15)
t.font.color.rgb = VERT_FONCE
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
t = p.add_run("Suivi des ordres de mission SEMO et génération des fichiers de paiement Mobile Money (MTN, Moov)")
t.font.size = Pt(11)
t.italic = True
t.font.color.rgb = GRIS
for _ in range(3):
    doc.add_paragraph()
tableau(["Profils couverts", "Chapitre"], [
    ["Tous les utilisateurs — connexion, menu, notifications", "4"],
    ["Gestionnaire des ordres de mission", "5"],
    ["Contrôleur · DAF · Directeur Général (circuit de signature)", "6 · 7 · 8"],
    ["Agent financier (paiements, preuves, régularisations)", "9"],
    ["Agent bénéficiaire — portail des preuves, sans compte", "10"],
    ["Lecteur", "11"],
    ["Administrateur · Super administrateur", "12 · 13"],
], largeurs=[12, 3])
for _ in range(2):
    doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
t = p.add_run(f"Agence Nationale des Transports Terrestres — République du Bénin\nApplication version 1.0.0 · {EDITION}")
t.font.size = Pt(10)
t.font.color.rgb = GRIS
barre_tricolore()

# Le sommaire est inséré ici après rédaction (il dépend des titres).
saut_page()
p_sommaire = doc.add_paragraph()

# =====================================================================
# 1. LIRE CE GUIDE
# =====================================================================
h1("1. Comment lire ce guide")
para("Ce guide décrit, pour chaque groupe d'utilisateurs, **les tâches qu'il accomplit dans l'application, "
     "dans l'ordre où il les accomplit**. Chaque workflow est illustré par des captures de l'application "
     "réelle, prises en déroulant un cas complet : la mission « **Contrôle des auto-écoles du Nord** » à "
     "Natitingou, du 14 au 16 décembre 2026, avec trois bénéficiaires.")
h2("1.1 Les repères des captures")
para("Sur les captures, les zones sur lesquelles vous agissez sont **encadrées en rouge et numérotées**. "
     "Dans le texte, le symbole " + r(1) + ", " + r(2) + "… renvoie au repère de même numéro de la figure qui suit. "
     "Les repères sont dans l'ordre où vous les utilisez.")
tableau(["Dans le texte", "Signification"], [
    ["**1.** Cliquez sur…", "Étape à réaliser, dans l'ordre"],
    [r(1) + " " + r(2) + " " + r(3), "Renvoi au repère numéroté de la capture"],
    ["Bon à savoir.", "Information utile, astuce, comportement automatique de l'application"],
    ["Attention.", "Règle de gestion à respecter, action irréversible, refus possible"],
], largeurs=[5, 11.6])
h2("1.2 Quel chapitre lire ?")
para("Lisez d'abord le **chapitre 4** (commun à tous), puis le chapitre de votre profil. Le **chapitre 3** "
     "donne la vue d'ensemble : qui intervient, à quel moment, et sur quel écran. Les annexes rassemblent "
     "les statuts, les messages de refus les plus fréquents et le glossaire.")
tableau(["Vous êtes…", "Votre profil dans l'application", "Lisez"], [
    ["Agent de la cellule qui reçoit les OM de SEMO", "Gestionnaire OM", "4, 5"],
    ["Contrôleur de gestion", "Contrôleur", "4, 6"],
    ["Directeur de l'Administration et des Finances", "DAF", "4, 7"],
    ["Directeur Général", "DG", "4, 8"],
    ["Comptable / agent chargé des paiements", "Agent financier", "4, 9"],
    ["Agent parti en mission (bénéficiaire)", "Aucun compte : portail public", "10"],
    ["Auditeur, chargé d'études, consultation", "Lecteur", "4, 11"],
    ["Administrateur fonctionnel", "Administrateur", "4, 12"],
    ["Responsable informatique", "Super administrateur", "4, 12, 13"],
], largeurs=[6.4, 5.6, 4.6])

# =====================================================================
# 2. L'APPLICATION EN BREF
# =====================================================================
h1("2. L'application en bref")
h2("2.1 Ce que fait l'application — et ce qu'elle ne fait pas")
para("L'application suit les **ordres de mission (OM) émis par SEMO** et **produit les fichiers de paiement** "
     "Mobile Money du per diem des agents.")
tableau(["L'application…", "L'application ne…"], [
    ["**retranscrit** les OM émis par SEMO (une mission regroupe N OM, un par bénéficiaire)",
     "**crée pas** les ordres de mission : c'est SEMO qui les émet"],
    ["**calcule** le per diem selon le barème ANaTT (catégorie × zone × type de prise en charge × jours)",
     "**paie pas** : les virements se font sur les plateformes MTN et Moov"],
    ["fait **signer** les états de paiement (contrôle → visa DAF → validation DG)",
     "**appelle aucune API** SEMO ni opérateur"],
    ["**génère** les fichiers à déposer : MTN (.txt), Moov (.xlsx)",
     "**réimporte pas** les fichiers résultats des opérateurs"],
    ["enregistre la **confirmation manuelle** du paiement, une fois le dépôt réussi", ""],
], largeurs=[8.3, 8.3])
h2("2.2 Les règles à connaître")
puce("**1 OM SEMO = 1 bénéficiaire.** Une **mission** regroupe les OM de ses participants et de son conducteur "
     "(CAV). Le CAV est payé selon **sa** propre catégorie.")
puce("**Référence SEMO unique** : un même OM ne peut pas être retranscrit deux fois.")
puce("**Téléphone et opérateur** viennent de la **fiche de l'agent** (référentiel), jamais de l'OM.")
puce("**Per diem** = taux journalier × nombre de jours (règle des 12 h). Il est versé en deux **tranches** : "
     "l'**avance** (70 % par défaut) puis le **reliquat** (30 %).")
puce("Chaque tranche a son **état de paiement**, signé par trois personnes : **contrôleur → DAF → DG**. "
     "Tant que le DG n'a pas validé l'état d'une tranche, rien de cette tranche ne peut être payé.")
puce("Le **reliquat** n'est payable que si l'agent a déposé une **preuve de mission** acceptée "
     "(attestation, compte rendu…) et que son avance est payée.")
puce("Un versement **confirmé** n'entre plus jamais dans un fichier : c'est la garantie **anti-double-paiement**.")
puce("Un OM peut être **amendé** (rallonge ou réduction des jours) après paiement de l'avance : seul le "
     "reliquat absorbe l'écart. Un reliquat négatif est un **trop-perçu**, récupéré par retenue sur salaire.")

# =====================================================================
# 3. LE PARCOURS D'UNE MISSION
# =====================================================================
h1("3. Le parcours d'une mission, de bout en bout")
para("Le tableau suit la mission de démonstration de ce guide. La colonne « Workflow » renvoie à la section "
     "qui le détaille.")
tableau(["#", "Étape", "Qui", "Résultat", "Workflow"], [
    ["1", "SEMO émet les OM (hors application)", "SEMO", "OM papier / PDF", "—"],
    ["2", "Retranscription de la mission et de ses bénéficiaires", "Gestionnaire OM", "3 OM « Importé », per diem calculé", "5.3"],
    ["3", "Récapitulatif de l'état des **avances**", "Gestionnaire OM", "État « Brouillon »", "5.5"],
    ["4", "Numéro de registre et contrôle de conformité", "Contrôleur", "État « Contrôlé »", "6.2"],
    ["5", "Visa « Vu »", "DAF", "État « Visa DAF »", "7.2"],
    ["6", "Validation finale", "DG", "État « Validé », OM « Validé », avance ouverte", "8.2"],
    ["7", "Fichiers de l'avance MTN / Moov, dépôt, confirmation", "Agent financier", "Lots « Confirmé »", "9.2 · 9.3"],
    ["8", "Dépôt de la preuve de mission", "Agent bénéficiaire", "Preuve « À vérifier »", "10"],
    ["9", "Vérification des preuves", "Agent financier", "Preuve « Acceptée » ou « Refusée »", "9.5"],
    ["10", "(au besoin) Amendement d'un OM", "Gestionnaire OM", "Reliquat ajusté, trop-perçu éventuel", "5.7"],
    ["11", "Récapitulatif de l'état des **reliquats**", "Gestionnaire OM", "État « Brouillon » (OM justifiés)", "5.8"],
    ["12", "Contrôle → visa → validation de l'état des reliquats", "Contrôleur, DAF, DG", "État « Validé », reliquat ouvert", "6 · 7 · 8"],
    ["13", "Fichiers du reliquat, dépôt, confirmation", "Agent financier", "OM « Soldé »", "9.6"],
    ["14", "Régularisation d'un trop-perçu (retenue RH)", "Agent financier", "Versement « Recouvré »", "9.7"],
], largeurs=[0.8, 5.6, 3.0, 4.6, 2.0], taille=9)
conseil("À chaque étape, la personne qui doit agir ensuite reçoit une **notification** (cloche en haut à droite "
        "et e-mail). Personne n'a besoin de relancer : il suffit d'ouvrir la notification.")
h2("3.1 Qui peut faire quoi (matrice par défaut)")
para("La matrice ci-dessous est celle livrée avec l'application. Le super administrateur peut l'adapter "
     "(chapitre 13) ; votre menu n'affiche que ce que vos droits ouvrent.")
O, N = "✔", "—"
tableau(["Action", "Gest. OM", "Contrôl.", "DAF", "DG", "Agent fin.", "Admin", "Lecteur"], [
    ["Consulter missions, OM, états, rapports", O, O, O, O, O, O, O],
    ["Gérer le référentiel des agents", O, N, N, N, N, O, N],
    ["Retranscrire, récapituler, amender", O, N, N, N, N, N, N],
    ["Numéroter un état", N, O, O, O, N, N, N],
    ["Contrôler un état (étape 1)", N, O, N, N, N, N, N],
    ["Viser un état (étape 2)", N, N, O, N, N, N, N],
    ["Valider un état (étape 3)", N, N, N, O, N, N, N],
    ["Rejeter un état ou un OM", N, O, O, O, N, N, N],
    ["Générer / confirmer les paiements", N, N, N, N, O, N, N],
    ["Vérifier les preuves de mission", N, N, N, N, O, N, N],
    ["Consulter les paiements", O, O, O, O, O, O, N],
    ["Modifier le barème", N, N, N, N, N, O, N],
    ["Consulter le journal d'audit", N, O, O, O, N, O, N],
    ["Gérer les utilisateurs", N, N, N, N, N, O, N],
], largeurs=[5.6, 1.5, 1.5, 1.3, 1.3, 1.6, 1.4, 1.4], taille=8.5)
para("Le **super administrateur** a tous les droits ; il est seul à gérer la matrice des permissions, les "
     "paramètres système, les signatures, la messagerie et les sauvegardes.", italic=True)

# =====================================================================
# 4. PREMIERS PAS (TOUS)
# =====================================================================
h1("4. Premiers pas — pour tous les utilisateurs")
h2("4.1 Se connecter")
etape("Ouvrez l'adresse de l'application dans votre navigateur (Chrome, Edge ou Firefox récents).")
etape(f"Saisissez votre **adresse e-mail** professionnelle {r(1)} et votre **mot de passe** {r(2)}.")
etape(f"Cliquez sur **Se connecter** {r(3)}. Vous arrivez sur votre tableau de bord.")
figure("c02_connexion_saisie")
attention("Après plusieurs mots de passe erronés en moins d'une minute, la connexion est refusée une minute. "
          "Patientez avant de réessayer.")
h2("4.2 Première connexion : changer le mot de passe")
para("Un compte créé par l'administrateur porte un **mot de passe initial**. À la première connexion, "
     "l'application exige de le remplacer avant d'ouvrir quoi que ce soit.")
etape(f"Saisissez le mot de passe reçu dans **Mot de passe actuel** {r(1)}.")
etape("Choisissez un nouveau mot de passe : 12 caractères au moins, avec majuscules, minuscules, chiffres et symboles ; "
      "confirmez-le.")
etape(f"Cliquez sur **Mettre à jour le mot de passe** {r(2)}.")
figure("c04_premiere_connexion")
h2("4.3 Mot de passe oublié")
etape("Sur l'écran de connexion, cliquez sur **Mot de passe oublié ?**.")
etape(f"Saisissez votre adresse e-mail {r(1)} puis cliquez sur **Envoyer le lien** {r(2)}.")
etape("Ouvrez l'e-mail reçu et suivez le lien : choisissez votre nouveau mot de passe et confirmez-le.")
figure("c03_mot_de_passe_oublie")
h2("4.4 Votre espace de travail")
para("Tous les écrans partagent la même disposition :")
puce("**À gauche, le menu** : il ne montre que les écrans que vos droits ouvrent. Les sections sont Principal, "
     "Gestion, Finances, Analyses et Système. Votre nom et votre profil figurent en bas, avec le bouton de déconnexion.")
puce("**En haut, la barre de titre** : le titre de l'écran, ses actions principales, la **cloche des notifications** "
     "et votre nom.")
puce("**Au centre, le contenu** de l'écran.")
para("Le chapitre de chaque profil montre son espace et son menu. Exemple de l'espace du gestionnaire :")
figure("e03_espace_gestionnaire")
h2("4.5 Les notifications")
para("La cloche indique le nombre de notifications non lues. Chaque notification signale qu'une action vous attend "
     "(un état à contrôler, à viser, à valider, des fichiers ouverts…) ou vous informe (rejet, lot confirmé).")
etape(f"Cliquez sur la **cloche** {r(1)} pour dérouler la liste.")
etape("Cliquez sur une notification : l'écran concerné s'ouvre. **Tout marquer comme lu** vide le compteur.")
figure("c05_notifications")
conseil("Les mêmes notifications partent par **e-mail**. Si un e-mail n'arrive pas, la notification reste "
        "toujours disponible dans la cloche : une panne de messagerie ne bloque jamais une signature.")
h2("4.6 Mon profil")
para("L'écran **Mon profil** (adresse de l'application suivie de **/mon-profil**) présente votre identité, votre profil "
     "et la **liste de vos permissions** : c'est là que vous vérifiez ce que vos droits vous ouvrent.")
figure("c06_mon_profil", "Mon profil : identité et permissions")
conseil("Pour changer votre mot de passe, utilisez **Mot de passe oublié ?** sur l'écran de connexion (§ 4.3), "
        "ou demandez une réinitialisation à l'administrateur.")
h2("4.7 Accès refusé, session expirée, maintenance")
puce("**Accès interdit (403)** : l'écran demandé ne fait pas partie de vos droits. Le bas de l'écran indique "
     "la permission requise. Revenez à l'accueil ou demandez le droit à l'administrateur.")
puce("**Session expirée** : au-delà de la durée de session (8 heures par défaut) ou si l'administrateur modifie "
     "votre compte, vous revenez à l'écran de connexion. Reconnectez-vous.")
puce("**Maintenance** : pendant une mise à jour, un écran d'attente s'affiche puis revient seul à votre page.")
puce("**Erreur serveur** : un incident passager ouvre un écran d'erreur ; **Réessayer** vous ramène à la page demandée.")
figure("l02_acces_refuse")

# =====================================================================
# 5. GESTIONNAIRE OM
# =====================================================================
h1("5. Gestionnaire des ordres de mission")
fiche_profil(
    "Retranscrire dans l'application les ordres de mission émis par SEMO, tenir le référentiel des agents, "
    "établir les récapitulatifs des états de paiement et amender un OM lorsque la mission change. "
    "C'est le seul profil qui saisit de la donnée métier.",
    "Tableau de bord · Personnel · Missions · Ordres de mission (Retranscrire) · États de paiement · "
    "Paiements (consultation) · Barèmes · Rapports",
    "Ordres de mission › Retranscrire, puis Missions",
    "un état ou un OM est **rejeté** (avec le motif) ; un **lot de paiement est confirmé**.")
h2("5.1 Votre espace")
figure("e03_espace_gestionnaire")
h2("5.2 Tenir le référentiel des agents")
para("Un agent doit exister dans le référentiel avant de figurer sur un OM : son **téléphone**, son **opérateur** "
     "et sa **catégorie** servent au calcul et au paiement.")
h3("Rechercher un agent")
etape(f"Menu **Personnel**. Tapez un nom, un matricule ou un IFU dans la recherche {r(1)} ; affinez avec les "
      "filtres catégorie, opérateur et statut.")
etape(f"Pour ajouter un agent, cliquez sur **Nouvel agent** {r(2)} (ou **+ Ajouter** en haut) ; pour un lot d'agents, "
      f"sur **Import CSV** {r(3)} (ou **Importer Excel**).")
figure("g01_agents_liste")
h3("Créer un agent")
etape("Renseignez le nom, les prénoms, le matricule (unique) et, si vous l'avez, l'IFU et le grade.")
etape(f"Saisissez l'**indice** {r(1)} **ou** le salaire brut : la **catégorie** se déduit automatiquement "
      "(Indice ≥ 800, Indice 400-799, Indice < 400).")
etape(f"Saisissez le **téléphone** à 10 chiffres commençant par 01 {r(2)} : l'opérateur (MTN ou Moov) est "
      "proposé d'après le numéro, et un numéro incohérent avec l'opérateur est refusé.")
etape(f"Cliquez sur **Créer l'agent** {r(3)}. La fiche de l'agent s'ouvre.")
figure("g02_agent_creation")
figure("g03_agent_fiche")
attention("Sans indice ni salaire brut, la création est refusée : « L'indice ou le salaire brut est requis pour "
          "déterminer la catégorie. »")
h3("Importer des agents")
etape("Menu **Personnel › Import CSV**. Préparez le fichier avec les colonnes indiquées (nom, prénoms, matricule, "
      "ifu, grade, indice, salaire_brut, catégorie, téléphone, opérateur).")
etape("Choisissez le fichier (.csv, .xlsx), vérifiez l'aperçu puis lancez l'import.")
etape("Lisez le **rapport** : chaque ligne refusée est listée avec son motif. En cas d'erreur, rien n'est importé "
      "(retour arrière complet) : corrigez le fichier et relancez.")
figure("g04_agents_import")
conseil("Pour **modifier** un agent (changement de numéro, d'opérateur, de grade), ouvrez sa fiche puis **Modifier**. "
        "Les nouveaux fichiers de paiement reprennent automatiquement les coordonnées à jour.")

h2("5.3 Retranscrire une mission SEMO")
para("L'assistant de retranscription transforme une mission SEMO en **autant d'OM que de bénéficiaires**. "
     "Il compte trois étapes : contexte, bénéficiaires, récapitulatif.")
h3("Étape 1 — Le contexte de la mission")
etape("Menu **Ordres de mission › Retranscrire** (ou **Retranscrire une mission** sur l'écran Missions).")
etape(f"Saisissez l'**objet** de la mission {r(1)} et la destination.")
etape(f"Choisissez la **zone** du barème {r(2)} : Intérieur (Bénin), Extérieur Zone I, II ou III.")
etape(f"Saisissez les dates de **départ** {r(3)} et de **retour** {r(4)} ; la durée s'affiche en bas du cadre.")
etape("Complétez l'imputation budgétaire et les observations. Cochez **Prise en charge par un tiers** si un organisme "
      "extérieur couvre les frais : la mission est alors exonérée (aucun montant).")
etape(f"Cliquez sur **Suivant** {r(5)}.")
figure("g05_wizard_etape1")
attention("Une date de retour antérieure au départ est signalée sous le champ et bloque le passage à l'étape suivante.")
h3("Étape 2 — Les bénéficiaires")
etape("Pour chaque bénéficiaire de la mission, cliquez sur le champ **Bénéficiaire (agent)** et tapez le nom ou le "
      f"matricule {r(1)} ; choisissez l'agent dans la liste {r(2)}.")
figure("g06_wizard_recherche_agent")
etape(f"Ajoutez autant de cartes que de bénéficiaires avec **+ Ajouter un bénéficiaire** {r(1)}.")
etape(f"Sur chaque carte : l'agent choisi {r(2)}, la **référence SEMO** de son OM {r(3)}, le **rôle** "
      "(Participant ou CAV — conducteur), la catégorie (reprise de SEMO, préremplie depuis la fiche) et le "
      "**type de prise en charge**.")
etape("Laissez **Nombre de jours** vide pour retenir la durée de la mission, ou saisissez le nombre de jours facturés. "
      "Cochez **Répartition détaillée** si l'agent a des types différents selon les jours.")
etape(f"Vérifiez le **total** calculé en bas de chaque carte (per diem, avance, reliquat), puis cliquez sur **Suivant** {r(4)}.")
figure("g07_wizard_etape2")
conseil("Le per diem se calcule **en temps réel** : par exemple GANDONOU Estelle, Indice ≥ 800, journée complète "
        "à l'intérieur : 3 j × 45 000 = **135 000 FCFA**, soit 94 500 d'avance et 40 500 de reliquat. "
        "Le téléphone et l'opérateur affichés viennent de la fiche de l'agent.")
attention("Une référence SEMO déjà utilisée, ou un même agent présent deux fois dans la mission, est signalé en rouge : "
          "un même agent ne figure qu'une fois par mission.")
h3("Étape 3 — Le récapitulatif")
etape(f"Contrôlez le tableau des bénéficiaires et le **total de la mission** {r(1)}.")
etape(f"Cliquez sur **Enregistrer la mission** {r(2)}. **← Précédent** permet de corriger avant d'enregistrer.")
figure("g08_wizard_etape3")
etape("Le message de confirmation indique le nombre d'OM créés. Leurs versements (avance, reliquat) sont créés "
      "« En attente ». Cliquez sur **Voir les ordres de mission**.")
figure("g09_wizard_succes")

h2("5.4 Suivre les missions et les ordres de mission")
para("L'écran **Missions** liste chaque mission avec ses OM, son montant et l'avancement de ses **deux états** "
     f"(avances, reliquats). Cliquez sur une mission {r(1)} pour ouvrir ses états de paiement.")
figure("g10_missions_liste")
para("L'écran **Ordres de mission** liste les OM un par un : filtrez par statut, zone, opérateur, période ; "
     "cliquez sur une référence pour ouvrir la fiche.")
figure("g11_ordres_liste")
para("La **fiche d'un OM** réunit la mission, le bénéficiaire et son indemnité, l'avancement de l'état des avances, "
     "les **versements** (avance et reliquat, leur statut) et les **preuves de mission**. Les liens du haut ouvrent "
     "l'historique et le PDF de l'OM.")
figure("g12_ordre_fiche")

h2("5.5 Établir le récapitulatif de l'état des avances")
para("Les OM retranscrits ne se paient pas un par un : ils sont présentés au circuit de signature dans un "
     "**état de paiement** de la mission. Le gestionnaire l'établit.")
etape("Ouvrez la mission (écran **Missions**) : l'onglet **Avances** est sélectionné.")
etape(f"Cliquez sur **Établir le récapitulatif des avances** {r(1)}.")
figure("g13_etat_sans_recap")
etape(f"L'état est créé en **Brouillon** : vérifiez les montants et la liste des bénéficiaires. "
      f"**Télécharger le brouillon** {r(1)} produit un PDF filigrané « brouillon », sans valeur de paiement.")
figure("g14_etat_brouillon")
conseil("Le contrôleur est **notifié** dès l'établissement du récapitulatif. Tant que l'état n'est pas contrôlé, "
        "**Rafraîchir** le recalcule (après une correction, par exemple).")

h2("5.6 Traiter un état rejeté")
para("Un contrôleur, le DAF ou le DG peut **rejeter** l'état avec un motif. Vous êtes notifié ; l'état affiche "
     "« Rejeté » et le motif.")
etape("Lisez le motif, corrigez ce qui doit l'être (fiche agent, OM à amender…).")
etape(f"Cliquez sur **Refaire le récapitulatif** {r(1)} : un nouveau brouillon repart au contrôle.")
figure("g15_etat_rejete")

h2("5.7 Amender un ordre de mission (avenant)")
para("Quand une mission est **rallongée ou écourtée** après coup, on amende les jours facturés de l'OM. "
     "Une fois l'avance payée, elle est **figée** : seul le **reliquat** absorbe l'écart, et peut devenir négatif "
     "(trop-perçu).")
etape("Ouvrez la fiche de l'OM et cliquez sur **Amender**.")
etape(f"Saisissez le **nouveau nombre de jours** {r(1)} (ou les jours par type, en répartition détaillée).")
etape(f"Saisissez le **motif** {r(2)}, 10 caractères au moins.")
etape(f"Cliquez sur **Enregistrer l'amendement** {r(3)}.")
figure("g16_amendement_modale")
para("Dans l'exemple, TOSSOU Marc rentre après une journée au lieu de trois : son total passe de 105 000 à 35 000 FCFA. "
     "Son avance de 73 500 FCFA étant déjà payée, le reliquat devient **−38 500 FCFA** : un **trop-perçu**, transmis "
     "à l'agent financier pour une retenue sur salaire (§ 9.7). Le journal des amendements apparaît en bas de la fiche.")
figure("g17_ordre_amende")
attention("L'amendement est refusé si : l'OM est rejeté ou annulé ; un état de la mission est **en cours de signature** "
          "(contrôlé ou visé — faites-le rejeter d'abord) ; l'état des reliquats est validé ; le reliquat est déjà payé ; "
          "un trop-perçu de l'OM a déjà été recouvré ; un fichier de paiement de l'OM attend son dépôt. Dans ces cas, "
          "un avenant formel hors application est nécessaire.")

h2("5.8 Établir le récapitulatif de l'état des reliquats")
para("L'état des reliquats ne peut être établi **qu'après la validation de l'état des avances** par le DG.")
etape(f"Sur la mission, cliquez sur l'onglet **Reliquats** {r(1)}, puis sur **Établir le récapitulatif des reliquats** {r(2)}.")
figure("g18_reliquats_a_etablir")
etape("Le brouillon ne retient que les OM **justifiés** (preuve de mission acceptée, avance payée). Les autres sont listés "
      "comme **écartés**, avec leur motif ; les **trop-perçus** sont rappelés en tête, hors total.")
etape("Les preuves acceptées sont jointes en bordereau (A-1, A-2…) ; **Imprimer l'état + preuves** produit le dossier complet.")
figure("g19_reliquats_brouillon")
conseil("Tant que l'état des reliquats est en brouillon, il se **recale de lui-même** à chaque preuve acceptée. "
        "Dès qu'il est contrôlé, ses preuves sont figées : une preuve acceptée ensuite partira dans un lot complémentaire.")

h2("5.9 PDF et historique d'un OM")
para("Le **PDF de l'OM** (lien **PDF de l'OM** sur la fiche) reprend les signatures de l'état des avances qui le couvre. "
     "**Imprimer** ou **Télécharger PDF** depuis l'aperçu.")
figure("g20_ordre_pdf")
para("L'**historique** retrace chaque action sur l'OM : retranscription, validation, amendement, avec l'auteur et la date.")
figure("g21_ordre_historique")

# =====================================================================
# 6. CONTRÔLEUR
# =====================================================================
h1("6. Contrôleur — étape 1 du circuit")
fiche_profil(
    "Contrôler la conformité de l'état de paiement (bénéficiaires, montants, pièces) avant qu'il ne monte à la "
    "direction ; attribuer le numéro de registre ; rejeter avec un motif si besoin.",
    "Tableau de bord · Personnel · Missions · Ordres de mission · États de paiement · Paiements (consultation) · "
    "Barèmes · Rapports · Audit",
    "États de paiement (la file s'ouvre sur les brouillons)",
    "un **récapitulatif** est établi ou rafraîchi (avances ou reliquats).")
h2("6.1 Votre espace")
figure("e04_espace_controleur")
h2("6.2 Numéroter et contrôler un état")
etape("Ouvrez la notification, ou le menu **États de paiement** : la file liste les états **Brouillon** qui attendent votre "
      f"contrôle. Cliquez sur la ligne {r(1)}.")
figure("k01_file_etats")
etape("Vérifiez les montants, la liste des bénéficiaires et, au besoin, le brouillon PDF (**Télécharger le brouillon**).")
etape(f"Saisissez le **numéro de registre** de l'état {r(1)} (ex. 0142/ANaTT/DAF/C-SFC) et cliquez sur **Enregistrer** {r(2)}. "
      "Le numéro peut aussi être saisi par le DAF ou le DG ; il est **exigé avant la validation finale**.")
etape(f"Cliquez sur **Contrôler** {r(3)}. En cas d'anomalie, cliquez plutôt sur **Rejeter** {r(4)} (§ 6.3).")
figure("k02_etat_a_controler")
etape("L'état passe « Contrôlé » ; votre signature (nom, date, code de vérification) apparaît dans le **Circuit de validation**. "
      "Le DAF est notifié.")
figure("k03_etat_controle")
h2("6.3 Rejeter un état")
etape(f"Sur l'état, cliquez sur **Rejeter**, saisissez le **motif** {r(1)} (10 caractères au moins), précis et actionnable.")
etape(f"Cliquez sur **Confirmer le rejet** {r(2)}.")
figure("k04_rejet_modale")
para("Le rejet efface les signatures déjà apposées et renvoie l'état au gestionnaire, notifié avec le motif. "
     "Les OM gardent leur statut ; le gestionnaire refait le récapitulatif après correction (§ 5.6).")
attention("**Séparation des tâches** : la personne qui a contrôlé un état ne peut pas le viser ni le valider. "
          "Et nul ne contrôle un état dont il est lui-même bénéficiaire.")
conseil("Pour une **mission sans état** (reprise de données), la fiche de l'OM propose de valider ou rejeter l'OM "
        "directement. En production, la validation OM par OM est fermée : seul le rejet reste possible.")

# =====================================================================
# 7. DAF
# =====================================================================
h1("7. Directeur de l'Administration et des Finances — étape 2")
fiche_profil(
    "Apposer le visa « Vu » sur l'état de paiement contrôlé, ou le rejeter avec un motif. Le visa ne rend rien "
    "payable : l'état attend encore la validation du DG.",
    "Tableau de bord · Personnel · Missions · Ordres de mission · États de paiement · Paiements (consultation) · "
    "Barèmes · Rapports · Audit",
    "États de paiement (la file s'ouvre sur les états contrôlés)",
    "un état est **contrôlé**.")
h2("7.1 Votre espace")
figure("e05_espace_daf")
h2("7.2 Viser un état")
etape("Ouvrez la notification ou la file **États de paiement**, puis l'état « Contrôlé ».")
etape("Vérifiez le montant, la signature du contrôleur et le numéro de registre (vous pouvez le saisir s'il manque).")
etape(f"Cliquez sur **Apposer le visa DAF** {r(1)} ; en cas d'anomalie, **Rejeter** {r(2)} avec un motif (même fenêtre qu'au § 6.3).")
figure("d01_etat_a_viser")
etape("L'état passe « Visa DAF » ; le DG est notifié.")
figure("d02_etat_vise")
attention("Vous ne pouvez pas viser un état que vous avez vous-même contrôlé, ni un état dont vous êtes bénéficiaire.")

# =====================================================================
# 8. DG
# =====================================================================
h1("8. Directeur Général — étape 3, la validation finale")
fiche_profil(
    "Valider définitivement l'état de paiement. C'est votre validation qui verrouille l'état, fait passer les OM à "
    "« Validé » (état des avances) et **ouvre les fichiers de paiement** de la tranche.",
    "Tableau de bord · Personnel · Missions · Ordres de mission · États de paiement · Paiements (consultation) · "
    "Barèmes · Rapports · Audit",
    "États de paiement (la file s'ouvre sur les états visés par le DAF)",
    "un état est **visé par le DAF**.")
h2("8.1 Votre espace")
figure("e06_espace_dg")
h2("8.2 Valider définitivement un état")
etape("Ouvrez la notification ou la file **États de paiement**, puis l'état « Visa DAF ».")
etape("Vérifiez le montant, les deux signatures précédentes et le **numéro de registre** (sans numéro, le bouton de "
      "validation reste grisé : saisissez-le d'abord).")
etape(f"Cliquez sur **Valider définitivement** {r(1)} — ou **Rejeter** {r(2)} avec un motif.")
figure("dg01_etat_a_valider")
etape(f"Relisez le résumé (tranche, numéro, nombre de bénéficiaires, montant) et confirmez par **Valider** {r(1)}.")
figure("dg02_validation_modale")
etape(f"L'état est « Validé » et verrouillé. Le cadre **Fichiers de paiement** confirme l'ouverture de la tranche ; "
      f"l'agent financier est notifié. **Télécharger l'état** {r(1)} produit l'état signé, avec les trois signatures, "
      "les paraphes et les codes de vérification.")
figure("dg03_etat_valide")
attention("La validation est **définitive**. Vous ne pouvez pas valider un état que vous avez contrôlé ou visé, "
          "ni un état dont vous êtes bénéficiaire.")
conseil("Le même circuit (contrôle → visa → validation) se rejoue pour l'**état des reliquats**, établi après la "
        "validation de l'état des avances. Chaque état porte son propre numéro de registre. Une fois les deux états "
        "validés, l'**état général** consolidé de la mission est disponible.")

# =====================================================================
# 9. AGENT FINANCIER
# =====================================================================
h1("9. Agent financier — paiements, preuves et régularisations")
fiche_profil(
    "Exécuter les paiements autorisés : générer les fichiers MTN (.txt) et Moov (.xlsx), les déposer sur les "
    "plateformes des opérateurs, confirmer les paiements réussis ; vérifier les preuves de mission ; traiter les "
    "trop-perçus. Vous ne signez aucun état : l'ordonnateur et le payeur restent séparés.",
    "Tableau de bord · Personnel · Missions · Ordres de mission · États de paiement · Paiements (Générer MTN, "
    "Générer Moov, Statuts, Régularisations, Historique, Réconciliation) · Preuves de mission · Barèmes · Rapports",
    "Paiements › Générer MTN / Générer Moov ; Preuves de mission",
    "un **état est validé** (fichiers ouverts) ; un amendement crée un **trop-perçu**.")
h2("9.1 Votre espace")
figure("e07_espace_financier")
h2("9.2 Générer, déposer et confirmer un fichier MTN")
para("Un fichier = **une mission × une tranche × un opérateur**. Seuls y entrent les bénéficiaires dont l'état de la tranche "
     "est validé et dont le versement n'a jamais été confirmé.")
etape(f"Menu **Paiements › Générer MTN**. Cliquez dans **Mission** {r(1)}, tapez un mot de l'objet ou de la destination "
      f"et choisissez la mission. Choisissez la **tranche** {r(2)} (Avance ou Reliquat).")
figure("f01_mtn_vide")
etape(f"Contrôlez l'**aperçu des bénéficiaires** (référence, nom, téléphone, montant, total), puis cliquez sur "
      f"**Générer le fichier.txt** {r(1)}. Le fichier se télécharge.")
figure("f02_mtn_apercu")
etape("Déposez le fichier sur la **plateforme MTN** (hors application) et attendez le résultat du virement.")
etape(f"Dépôt réussi : cliquez sur **Confirmer le paiement** {r(2)}. Dépôt échoué : cliquez sur **Marquer en erreur** {r(1)} (§ 9.3).")
figure("f03_mtn_genere")
etape(f"Relisez le résumé et confirmez {r(1)}. Les versements passent « Confirmé », horodatés.")
figure("f04_confirmation_modale")
figure("f05_mtn_confirme")
attention("Ne confirmez **qu'après** le dépôt réussi : une fois confirmés, ces versements ne pourront plus jamais "
          "entrer dans un fichier (anti-double-paiement). Tant que le lot n'est pas confirmé, vous pouvez le régénérer.")
conseil("Au-delà de 50 bénéficiaires, le fichier se prépare en arrière-plan : l'écran affiche la progression puis "
        "propose le téléchargement. Si un bénéficiaire devient payable après la confirmation d'un lot, l'écran propose "
        "**Générer le lot complémentaire** (fichier « …_COMPL2 »).")
h2("9.3 Fichier Moov et lot en erreur")
para("Menu **Paiements › Générer Moov** : même déroulé, le fichier est un classeur **.xlsx** au format Moov.")
para(f"Si le dépôt échoue (numéro rejeté, plateforme indisponible), cliquez sur **Marquer en erreur** : le lot passe "
     f"« Erreur », ses versements reviennent « En attente » avec les coordonnées **actuelles** de l'agent. Corrigez au besoin "
     f"la fiche de l'agent (gestionnaire), puis cliquez sur **Régénérer le fichier** {r(1)} et reprenez le dépôt.")
figure("f06_moov_erreur")
h2("9.4 Suivre les lots")
para("Menu **Paiements** : la liste des lots (mission, tranche, opérateur, lignes, montant, statut) se filtre par "
     "opérateur, tranche et statut. **Télécharger** récupère à nouveau le fichier d'un lot.")
figure("f07_lots")
h2("9.5 Vérifier les preuves de mission")
para("Le **reliquat** d'un agent n'est payable qu'avec au moins une **preuve de mission acceptée**. Les agents déposent "
     "leurs preuves eux-mêmes sur le portail public (chapitre 10) ; vous pouvez aussi en déposer au guichet depuis la "
     "fiche de l'OM.")
etape("Menu **Preuves de mission** : les compteurs (à vérifier, acceptées, refusées, OM sans preuve) et la file. "
      "Cliquez sur un dépôt **À vérifier**.")
figure("f08_preuves_file")
etape("Examinez le document (aperçu, **Ouvrir**, **Imprimer**) et les **contrôles automatiques** (référence jamais "
      "utilisée, date dans la période de mission).")
etape(f"Complétez ou corrigez la **référence** {r(1)}, la **date de réalisation** {r(2)} et le lieu.")
etape(f"Cliquez sur **Accepter** {r(3)} si la pièce justifie la mission, sinon sur **Refuser** {r(4)}.")
figure("f09_preuve_verification")
etape("Une fois la preuve acceptée, l'écran enchaîne sur la preuve suivante de la file.")
figure("f10_preuve_acceptee")
etape(f"Pour refuser : saisissez un **motif** clair {r(1)} — il est affiché à l'agent sur le portail — puis **Refuser** {r(2)}.")
figure("f11_preuve_refus")
attention("Vous ne pouvez pas accepter, refuser ni supprimer la preuve de **votre propre** OM. Une preuve jointe à un "
          "état des reliquats contrôlé est figée : elle ne peut plus être refusée ni supprimée.")
h2("9.6 Payer le reliquat")
etape("Une fois l'**état des reliquats** validé par le DG (notification), ouvrez **Générer MTN** ou **Générer Moov**, "
      f"choisissez la mission et la tranche **Reliquat** {r(1)}.")
etape("L'aperçu ne retient que les OM payables. Un bandeau signale les reliquats **retenus faute de preuve acceptée** "
      "ou écartés de l'état signé, avec le lien **Voir les preuves de mission**.")
etape(f"Générez le fichier {r(2)}, déposez-le, puis confirmez comme au § 9.2. L'OM dont tous les versements sont réglés "
      "passe « **Soldé** ».")
figure("f12_mtn_reliquat_apercu")
h2("9.7 Régulariser un trop-perçu")
para("Un **trop-perçu** naît quand un OM est réduit après le paiement de l'avance (§ 5.7). Il ne passe jamais par "
     "Mobile Money : il est récupéré par **retenue sur salaire**, appliquée par la RH hors application.")
etape("Menu **Paiements › Régularisations** : la liste des trop-perçus « À recouvrer » et le total restant.")
etape(f"Cliquez sur **Document** {r(1)} : le PDF « document de retenue sur salaire » est à remettre à la RH.")
etape(f"Quand la RH confirme la retenue, cliquez sur **Marquer recouvré** {r(2)}.")
figure("f13_regularisations")
figure("f14_regularisation_recouvree")
attention("Vous ne pouvez pas constater le recouvrement de votre propre trop-perçu. Le constat solde l'OM si plus rien "
          "ne reste à régler.")
h2("9.8 Statuts, historique et réconciliation")
para("**Statuts** : synthèse des versements par opérateur et par statut (nombre, montant).")
figure("f15_statuts")
para("**Historique** : les versements confirmés, filtrables par période de paiement, avec le total.")
figure("f16_historique")
para("**Réconciliation** : rappel du modèle de confirmation manuelle. L'application ne réimporte aucun fichier "
     "résultat d'opérateur : c'est votre confirmation qui fait foi.")
figure("f17_reconciliation")

# =====================================================================
# 10. AGENT BÉNÉFICIAIRE (PORTAIL)
# =====================================================================
h1("10. Agent bénéficiaire — déposer ses preuves de mission (portail, sans compte)")
para("Tout agent parti en mission peut, **sans compte**, déposer ses preuves de mission et suivre le paiement de son "
     "reliquat sur le **portail public** : adresse de l'application suivie de **/preuve**.")
h2("10.1 S'identifier")
etape(f"Saisissez la **référence de votre ordre de mission** {r(1)} (en haut de votre OM SEMO).")
etape(f"Saisissez votre **matricule** {r(2)}.")
etape(f"Cliquez sur **Accéder à mon ordre de mission** {r(3)}.")
figure("p01_portail_identification")
para("Vous voyez votre mission, votre **avance** et votre **reliquat**, avec l'étape exacte du paiement du reliquat "
     "(preuve attendue, en vérification, en signature, payé…).")
figure("p02_portail_ordre")
h2("10.2 Déposer une preuve")
etape(f"Cliquez sur **Choisir des fichiers ou prendre une photo** : jusqu'à 5 fichiers PDF, JPG ou PNG de 5 Mo au plus {r(1)}.")
etape(f"Renseignez, si vous les avez, la **référence de l'attestation** {r(2)}, la date et le lieu de réalisation.")
etape(f"Cochez la **certification** {r(3)} : vous attestez que les documents sont authentiques et se rapportent à cette mission.")
etape(f"Cliquez sur **Envoyer mes preuves** {r(4)}.")
figure("p03_portail_depot")
etape("Notez le **numéro de dépôt** affiché. Le dépôt apparaît dans **Mes dépôts**, « À vérifier ».")
figure("p04_portail_depose")
h2("10.3 Si votre preuve est refusée")
para("Revenez sur le portail : le dépôt refusé affiche le **motif** de la comptabilité. Corrigez et déposez une "
     "nouvelle preuve, dans le même cadre.")
figure("p05_portail_refus")
conseil("Pour des raisons de sécurité, l'accès au portail dure 2 heures et le nombre d'essais d'identification est "
        "limité (10 par minute). Votre téléphone n'est jamais modifiable ici : en cas de changement, adressez-vous "
        "au gestionnaire.")

# =====================================================================
# 11. LECTEUR
# =====================================================================
h1("11. Lecteur — consultation et rapports")
fiche_profil(
    "Consulter l'activité sans rien modifier : tableau de bord, missions, ordres de mission, états de paiement, rapports.",
    "Tableau de bord · Missions · Ordres de mission · États de paiement · Rapports",
    "Tableau de bord, Rapports",
    "—")
h2("11.1 Votre espace")
figure("e08_espace_lecteur")
h2("11.2 Les rapports (tous les profils)")
para("Les rapports sont alimentés par les **versements confirmés**. Ils sont accessibles à tous les profils.")
puce("**Tableau de bord analytique** : versements confirmés du mois, montant payé, paiements par opérateur, et accès aux états.")
figure("r01_rapports")
puce("**État mensuel** : choisissez le mois en haut à droite ; synthèse par opérateur, par tranche et par statut.")
figure("r02_rapport_mensuel")
puce("**États par dimension** : par agent, opérateur, zone ou imputation budgétaire, sur une période ; boutons **Excel** et **PDF**.")
figure("r03_rapport_agents")
puce("**Trop-perçus** : montants à recouvrer et recouvrés.")
figure("r04_trop_percus")
h3("Exporter un état")
etape(f"Menu **Rapports › Export**. Choisissez la **dimension** {r(1)}, le format (Excel ou PDF) et la période.")
etape(f"Cliquez sur **Générer & télécharger** {r(2)}.")
figure("r05_export")
attention("Au-delà de 10 exports par minute, l'export est refusé une minute. Une période inversée est bloquée avant l'envoi.")

# =====================================================================
# 12. ADMINISTRATEUR
# =====================================================================
h1("12. Administrateur")
fiche_profil(
    "Gérer les comptes utilisateurs (hors super administrateurs), le référentiel des agents et le barème ; superviser "
    "par le journal d'audit. L'administrateur ne signe pas et n'exécute aucun paiement.",
    "Tableau de bord · Personnel · Missions · Ordres de mission · États de paiement · Paiements (consultation) · "
    "Barèmes · Rapports · Audit · Utilisateurs (Nouvel utilisateur, Matrice des permissions en lecture)",
    "Utilisateurs",
    "un **lot de paiement est confirmé**.")
h2("12.1 Votre espace")
figure("e02_espace_admin")
h2("12.2 Créer un compte utilisateur")
etape(f"Menu **Utilisateurs**, puis **Nouvel utilisateur** {r(1)}.")
figure("a01_utilisateurs")
etape(f"Renseignez le nom, le prénom, l'**e-mail professionnel** {r(1)}, le téléphone et la fonction (imprimée sous la "
      "signature des signataires).")
etape("Si la personne est aussi un agent bénéficiaire, rattachez sa **fiche agent** : elle ne pourra alors ni signer ni "
      "payer un état ou un lot où elle figure.")
etape(f"Choisissez le **rôle** {r(2)} ; les badges rappellent ce qu'il ouvre.")
etape(f"Saisissez le **mot de passe initial** {r(3)} (ou **Générer**) : 12 caractères au moins, avec majuscules, minuscules, "
      "chiffres et symboles. Communiquez-le de façon sûre ; il devra être changé à la première connexion (§ 4.2).")
etape(f"Cliquez sur **Créer l'utilisateur** {r(4)}.")
figure("a02_utilisateur_creation")
figure("a03_utilisateur_cree")
h2("12.3 Modifier, désactiver, réinitialiser un compte")
para(f"Dans la liste des utilisateurs (figure précédente), la colonne **Actions** propose : **Modifier le rôle et la fiche "
     f"agent** (repère {r(2)}), **Réinitialiser le mot de passe** (repère {r(3)} ; un mot de passe temporaire s'affiche, à "
     "transmettre), **Permissions** (droits individuels, § 13.3), **Activer / Désactiver** et **Supprimer**.")
figure("a04_utilisateur_modifier")
attention("Changer le rôle, désactiver ou réinitialiser un compte **révoque ses sessions** : la personne est déconnectée. "
          "Nul ne modifie son propre profil ni sa propre fiche agent. Les comptes super administrateur ne sont gérables "
          "que par un super administrateur.")
h2("12.4 Tenir le barème du per diem")
para("Menu **Barèmes** : les taux journaliers (FCFA) par catégorie et type de prise en charge, un onglet par zone. "
     "Les zones Extérieur II et III ont des taux identiques.")
figure("a05_bareme")
etape("Cliquez sur **Modifier le barème**, choisissez l'onglet de la zone.")
etape("Modifiez les taux journaliers puis cliquez sur **Enregistrer les modifications**.")
figure("a06_bareme_modifier")
attention("Un nouveau taux s'applique aux **prochaines** retranscriptions ; les OM déjà retranscrits gardent leur montant.")
h2("12.5 Le journal d'audit")
para("Menu **Audit** : chaque action sensible (connexion, retranscription, signature, génération, confirmation, "
     "modification de droits…) est tracée avec son auteur, sa date, l'entité touchée et l'adresse IP. Filtrez par action, "
     "par entité et par période ; **Détail** ouvre l'action.")
figure("a07_audit")
figure("a08_audit_detail")

# =====================================================================
# 13. SUPER ADMINISTRATEUR
# =====================================================================
h1("13. Super administrateur")
fiche_profil(
    "Accès total. Seul à gérer les autres super administrateurs, la matrice des permissions, les paramètres système, "
    "les signataires, la messagerie et les sauvegardes. Il existe toujours au moins un super administrateur actif.",
    "Tout le menu, dont Système › Utilisateurs, Signatures, Paramètres (Messagerie, Sauvegardes)",
    "Paramètres",
    "— (le super administrateur n'est jamais notifié : vérifiez l'e-mail de test après un changement de messagerie).")
h2("13.1 Votre espace")
figure("e01_espace_superadmin")
h2("13.2 La matrice des permissions")
para("Menu **Utilisateurs › Matrice des permissions** : une colonne par rôle, une ligne par permission. "
     "Cochez ou décochez, puis **Enregistrer** ; **Réinitialiser** ramène un rôle à sa configuration d'origine. "
     "Vous pouvez aussi **créer un rôle personnalisé**.")
figure("s01_matrice_roles")
attention("Garde-fous : le rôle super administrateur n'est pas éditable ; un profil qui valide les états (DG) ne peut pas "
          "aussi générer ou confirmer les paiements (séparation ordonnateur / payeur). Chaque modification est auditée.")
h2("13.3 Les droits individuels")
para("Depuis la liste des utilisateurs, **Permissions** ouvre les droits d'un compte : vous pouvez lui **accorder** une "
     "permission en plus de son profil ou lui en **retirer** une. La colonne « Effectif » montre le résultat.")
figure("s02_permissions_utilisateur")
h2("13.4 Les paramètres système")
para("Menu **Paramètres** — tous les réglages sont appliqués par le serveur, pour tous les utilisateurs :")
tableau(["Onglet", "Réglages"], [
    ["Général", "Nom de l'application, **exercice** (année et mois de début), **part de l'avance** (70 % par défaut)"],
    ["Paiements", "Opérateurs MTN et Moov ouverts ou fermés (un opérateur fermé ne peut plus être généré)"],
    ["Notifications", "Activation de chacun des 7 types de notification"],
    ["Sécurité", "Durée de session, tentatives de connexion par minute, HTTPS forcé, journal des connexions échouées"],
    ["Maintenance", "Mode maintenance : écran d'attente pour tous, sauf vous"],
], largeurs=[3.2, 13.4])
figure("s03_parametres")
attention("Changer la **part de l'avance** ne modifie que les OM retranscrits ensuite. N'activez **HTTPS forcé** "
          "qu'une fois le certificat en place.")
h2("13.5 Les signatures")
para("Menu **Signatures** : nom, prénom et fonction des titulaires des trois postes (contrôleur, DAF, DG) et leur "
     "**paraphe** (image PNG ou JPEG, 500 Ko au plus). Le paraphe est archivé dans l'état au moment de chaque signature : "
     "un changement de titulaire ne réécrit pas un document déjà signé.")
figure("s04_signatures")
h2("13.6 La messagerie")
para("Menu **Paramètres › Messagerie** : serveur SMTP, port, chiffrement, identifiants et expéditeur. Laissés vides, "
     "les réglages du serveur d'hébergement s'appliquent. **Envoyer un e-mail de test** vérifie la configuration. "
     "Les modèles des 7 notifications et leurs destinataires sont listés en dessous.")
figure("s05_messagerie")
h2("13.7 Les sauvegardes")
para("Menu **Paramètres › Sauvegardes** : une sauvegarde automatique est prise chaque nuit à 02:00. "
     "**Nouvelle sauvegarde** en prend une immédiatement ; chaque ligne se télécharge, se restaure ou se supprime.")
figure("s06_sauvegardes")
attention("Une **restauration** remplace toute la base : elle se confirme en recopiant le nom du fichier, et une "
          "sauvegarde de sécurité de l'état courant est prise juste avant. Les fichiers (paraphes, PDF, fichiers de "
          "paiement, réglages) ne sont pas dans la sauvegarde de la base : ils se sauvegardent avec le dossier de stockage.")

# =====================================================================
# ANNEXES
# =====================================================================
h1("Annexe A — Les statuts")
h3("Ordre de mission")
tableau(["Statut", "Signification"], [
    ["Importé", "Retranscrit depuis SEMO, en attente de la validation de l'état des avances"],
    ["Validé", "Couvert par un état des avances validé : l'avance est payable"],
    ["Soldé", "Tous les versements non nuls sont réglés (confirmés ou recouvrés)"],
    ["Rejeté", "Rejeté avec un motif ; ses versements en attente sont annulés"],
    ["Annulé", "Retiré du circuit"],
], largeurs=[3.2, 13.4])
h3("État de paiement (par tranche)")
tableau(["Statut", "Signification", "Action suivante"], [
    ["Brouillon", "Récapitulatif établi par le gestionnaire", "Contrôle (contrôleur)"],
    ["Contrôlé", "Conformité vérifiée", "Visa (DAF)"],
    ["Visa DAF", "« Vu » apposé", "Validation (DG)"],
    ["Validé", "Verrouillé ; fichiers de la tranche ouverts", "Paiement (agent financier)"],
    ["Rejeté", "Renvoyé avec un motif, signatures effacées", "Refaire le récapitulatif (gestionnaire)"],
], largeurs=[2.8, 7.4, 6.4])
h3("Versement")
tableau(["Statut", "Signification"], [
    ["En attente", "Pas encore dans un fichier"],
    ["Généré", "Dans un fichier en attente de dépôt"],
    ["Confirmé", "Payé — n'entrera plus jamais dans un fichier"],
    ["Annulé", "Versement d'un OM rejeté"],
    ["À recouvrer", "Trop-perçu après amendement, à retenir sur salaire"],
    ["Recouvré", "Retenue constatée"],
], largeurs=[3.2, 13.4])
h3("Lot de paiement et preuve de mission")
tableau(["Objet", "Statuts"], [
    ["Lot", "**Généré** (fichier produit) → **Confirmé** (dépôt réussi) ou **Erreur** (dépôt échoué, régénération possible)"],
    ["Preuve", "**À vérifier** (déposée) → **Acceptée** (le reliquat devient payable) ou **Refusée** (motif affiché à l'agent)"],
], largeurs=[3.2, 13.4])

h1("Annexe B — Messages de refus fréquents")
tableau(["Message (extrait)", "Cause", "Que faire"], [
    ["L'indice ou le salaire brut est requis…", "Agent créé sans indice ni salaire", "Saisir l'un ou l'autre"],
    ["La date de retour doit être postérieure…", "Dates de mission inversées", "Corriger les dates"],
    ["Référence SEMO déjà utilisée", "OM déjà retranscrit", "Vérifier l'OM existant (anti-doublon)"],
    ["Agent déjà présent dans cette mission", "Même agent sur deux cartes", "Retirer la carte en double"],
    ["L'état des avances doit être validé…", "Récapitulatif des reliquats trop tôt", "Attendre la validation du DG"],
    ["Renseignez le numéro de l'état…", "Validation finale sans numéro", "Saisir le numéro de registre"],
    ["Vous avez contrôlé cet état…", "Séparation des tâches", "Une autre personne doit signer"],
    ["…dont vous êtes bénéficiaire", "Signataire ou payeur bénéficiaire", "Faire signer / payer par un collègue"],
    ["Opérateur fermé", "MTN ou Moov désactivé dans les paramètres", "Voir le super administrateur"],
    ["Amendement refusé : état en cours de signature", "État contrôlé ou visé", "Faire rejeter l'état, amender, refaire le récapitulatif"],
    ["Amendement refusé : fichier en attente de dépôt", "Lot « Généré » pour l'OM", "Confirmer le lot ou le marquer en erreur"],
    ["Trop de tentatives…", "Limite de connexions ou d'exports", "Patienter une minute"],
], largeurs=[5.6, 5.2, 5.8], taille=9)

h1("Annexe C — Glossaire")
tableau(["Terme", "Définition"], [
    ["SEMO", "Système qui émet les ordres de mission ; l'application en retranscrit les OM"],
    ["OM", "Ordre de mission : un bénéficiaire, une mission"],
    ["Mission", "Événement qui regroupe les OM de ses participants et de son conducteur"],
    ["CAV", "Conducteur de véhicule administratif, bénéficiaire à part entière"],
    ["Per diem", "Indemnité journalière : taux du barème × nombre de jours"],
    ["Catégorie d'indice", "Indice ≥ 800 · Indice 400-799 · Indice < 400 (ou selon le salaire brut)"],
    ["Zone", "Intérieur (Bénin), Extérieur Zone I, II, III (II et III aux mêmes taux)"],
    ["Avance / Reliquat", "Les deux tranches du per diem : 70 % / 30 % par défaut"],
    ["État de paiement", "Document signé d'une tranche d'une mission (avances ou reliquats)"],
    ["Récapitulatif", "Établissement de l'état, qui fige la liste des bénéficiaires et les montants"],
    ["Lot", "Un fichier de paiement : une mission × une tranche × un opérateur"],
    ["Lot complémentaire", "Fichier de séquence suivante, pour un versement devenu payable après une confirmation"],
    ["Preuve de mission", "Attestation, compte rendu ou photo qui justifie la mission et conditionne le reliquat"],
    ["Amendement", "Avenant qui modifie les jours facturés d'un OM"],
    ["Trop-perçu", "Reliquat négatif après amendement, récupéré par retenue sur salaire"],
    ["Code de vérification", "Empreinte des montants signés, imprimée sur les documents (contrôle d'intégrité interne)"],
], largeurs=[3.8, 12.8])
para("")
barre_tricolore()
para(f"Agence Nationale des Transports Terrestres — {EDITION}. Captures réalisées sur les données de démonstration de "
     "l'application ; les noms, numéros et montants sont fictifs.", italic=True, color=GRIS, size=9)

# =====================================================================
# SOMMAIRE (inséré à sa place, après la page de garde)
# =====================================================================
def _paragraphe_sommaire(niveau, titre):
    p = OxmlElement("w:p")
    pPr = OxmlElement("w:pPr")
    ind = OxmlElement("w:ind")
    ind.set(qn("w:left"), "0" if niveau == 1 else "567")
    pPr.append(ind)
    sp = OxmlElement("w:spacing")
    sp.set(qn("w:after"), "40" if niveau == 2 else "80")
    sp.set(qn("w:before"), "120" if niveau == 1 else "0")
    pPr.append(sp)
    p.append(pPr)
    rr = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    if niveau == 1:
        b = OxmlElement("w:b")
        rPr.append(b)
        c = OxmlElement("w:color")
        c.set(qn("w:val"), "0A3D1F")
        rPr.append(c)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "22" if niveau == 1 else "19")
    rPr.append(sz)
    rr.append(rPr)
    tt = OxmlElement("w:t")
    tt.set(qn("xml:space"), "preserve")
    tt.text = titre
    rr.append(tt)
    p.append(rr)
    return p


ancre = p_sommaire._p
titre = _paragraphe_sommaire(1, "Sommaire")
ancre.addprevious(titre)
for niveau, t in sommaire:
    ancre.addprevious(_paragraphe_sommaire(niveau, t))

pied_de_page()
doc.core_properties.title = "Guide utilisateur par profil — ANaTT"
doc.core_properties.subject = "Workflows de l'application de suivi des ordres de mission et de paiement"
doc.core_properties.author = "ANaTT"
doc.save(SORTIE)
print(f"✓ {SORTIE}  ({numero_figure} figures)")

# PDF (facultatif)
soffice = shutil.which("soffice") or shutil.which("libreoffice")
if soffice and os.environ.get("SANS_PDF") != "1":
    subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", ICI, SORTIE],
                   check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pdf = SORTIE.replace(".docx", ".pdf")
    if os.path.exists(pdf):
        print(f"✓ {pdf}")
