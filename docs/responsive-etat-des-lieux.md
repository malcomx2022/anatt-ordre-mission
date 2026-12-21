# État des lieux — responsive de l'application de gestion (21/12/2026)

> Objet : mesurer pourquoi l'application « n'est pas du tout responsive », en trouver les causes et
> découper l'intégration en lots, **sans sortir du cadre** du projet (design system ANaTT du
> `CLAUDE.md` §4, cohérence menu ↔ routes ↔ API, tests existants).
> Aucun code applicatif n'est modifié par ce document.

---

## 1. Synthèse

| Constat | Gravité |
|---|---|
| La barre latérale est **toujours affichée** (`fixed w-64`) et le contenu **toujours décalé** de 256 px (`ml-64`) : sur un téléphone de 360 px, il reste **104 px** pour la page. | **Bloquant** — cause de ~80 % du problème |
| Aucun bouton « menu » (burger) ni tiroir : impossible de masquer la navigation. | Bloquant |
| **51** préfixes responsive (`sm:`/`md:`/`lg:`/`xl:`) sur **83** fichiers Vue ; **57 fichiers n'en ont aucun**. | Majeur |
| 12 tableaux « bruts » sans conteneur `overflow-x-auto` → ils élargissent la page entière. | Majeur |
| Actions de ligne visibles **au survol seulement** (`opacity-0 group-hover`) → invisibles sur écran tactile. | Majeur (tablette) |
| Les pages **publiques** (connexion, mot de passe oublié, **portail agent `/preuve`**, 403/404) sont déjà correctes à toutes les largeurs. | Point positif |
| Graphiques Chart.js déjà en `responsive: true, maintainAspectRatio: false`. | Point positif |

**Conclusion** : le problème est d'abord **structurel** (le gabarit `AppLayout`), pas écran par écran.
Corriger le gabarit (lot 1) rend l'application utilisable sur tablette et améliore fortement le
téléphone ; les lots suivants traitent les composants partagés puis les écrans.

---

## 2. Méthode

1. **Mesure réelle** : le SPA est servi par Vite, l'API est simulée au niveau réseau (comme
   `frontend/e2e/parcours-critique.spec.ts`), compte SUPER_ADMIN (tous les écrans du menu).
   35 routes × 4 largeurs (360 · 768 · 1024 · 1280 px). Pour chaque écran : largeur du document
   (`scrollWidth`, doit être ≤ largeur de l'écran), largeur utile du `<main>`, éléments qui
   dépassent à droite hors conteneur défilant.
   Script rejouable : `docs/audit_responsive.cjs` (captures dans `docs/ecrans/responsive/`).
2. **Analyse statique** du code (`frontend/src/views`, `frontend/src/components`) : préfixes
   responsive, grilles, tableaux, largeurs fixes, modales, actions au survol, tailles de texte.

**Limite** : l'API simulée renvoie des listes **vides** et aucun détail (`/ordres/:id`,
`/missions/:id/etat`, `/preuves/:id`…). Les tableaux remplis et les fiches détail seront
**plus larges** que mesuré ; ils sont couverts ici par l'analyse statique et devront être
revérifiés sur les données de démonstration (`docs/SCENARIO-DEMO.md`, `docs/capturer_ecrans.cjs`).

> Levée au lot 3 : `docs/audit_responsive_donnees.cjs` mesure les écrans sur l'**API réelle**
> (base seedée + scénario de démonstration rejoué), fiches détail comprises, et relève aussi le
> contenu **coupé** par une carte (`overflow-hidden`), invisible sans élargir la page (§6).

---

## 3. Mesures

### 3.1 Largeur utile du contenu (`<main>`)

| Largeur d'écran | Barre latérale | Contenu utile | Verdict |
|---|---|---|---|
| 360 px (téléphone) | 256 px | **104 px** | inutilisable |
| 768 px (tablette portrait) | 256 px | 512 px | serré, débordements |
| 1024 px (tablette paysage / petit portable) | 256 px | 768 px | correct (listes vides) |
| 1280 px (bureau) | 256 px | 1024 px | correct |

### 3.2 Débordement horizontal de la page (largeur du document > écran)

**À 360 px** — les 30 écrans connectés débordent, la page défile horizontalement :

| Écran | Largeur du document | Écran | Largeur du document |
|---|---|---|---|
| `/admin/email` | 728 px | `/rapports/mensuel` | 567 px |
| `/admin/utilisateurs` | 672 px | `/paiements/regularisations` | 568 px |
| `/admin/parametres` | 672 px | `/admin/utilisateurs/nouveau` | 555 px |
| `/agents` | 621 px | `/missions` | 545 px |
| `/admin/sauvegardes` | 592 px | `/paiements`, `/preuves` | 532 px |
| `/ordres/nouveau` | 582 px | `/agents/import`, `/taux` | 531 px |
| `/admin/signatures` | 577 px | `/ordres` | 501 px |

Tous les autres écrans connectés débordent entre 375 et 500 px. Les écrans publics (`/login`,
`/mot-de-passe-oublie`, `/preuve`, `/403`, 404) tiennent dans 360 px.

**À 768 px** — 4 écrans débordent encore, même sans données :

| Écran | Doc. | Élément fautif |
|---|---|---|
| `/admin/email` | 841 px | barre du haut : actions + puce utilisateur sans retour à la ligne (`AppTopBar`) |
| `/admin/utilisateurs` | 879 px | `<table>` sans `overflow-x-auto` (`UserManagementView.vue`) |
| `/admin/sauvegardes` | 779 px | `<table>` sans `overflow-x-auto` (`BackupView.vue`) |
| `/ordres/nouveau` | 777 px | étapes de l'assistant (`WizardStepper.vue`) |

**À 1024 et 1280 px** : aucun débordement (avec listes vides).

### 3.3 Captures à 360 px

| Écran | Capture |
|---|---|
| Ordres de mission : le titre se casse mot à mot, les filtres font 30 px de large | `docs/ecrans/responsive/360_ordres.png` |
| Tableau de bord | `docs/ecrans/responsive/360_.png` |
| Retranscription (assistant) | `docs/ecrans/responsive/360_ordres_nouveau.png` |
| Connexion (contre-exemple : correct) | `docs/ecrans/responsive/360_login.png` |

---

## 4. Causes, par couche

### 4.1 Gabarit (cause principale)

| Fichier | Problème | Correction visée |
|---|---|---|
| `components/shared/AppLayout.vue` | `<main class="ml-64">` à toutes les largeurs ; `p-6` fixe | `lg:ml-64` ; `p-4 lg:p-6` |
| `components/shared/AppSidebar.vue` | `fixed w-64` toujours visible ; aucun état ouvert/fermé | tiroir hors écran sous `lg` (glisse depuis la gauche + voile sombre), fermé au changement de route, à `Échap` et au clic sur le voile ; visible en permanence dès `lg` |
| `components/shared/AppTopBar.vue` | pas de bouton menu ; titre non tronqué ; actions de l'écran (`#header-actions`, jusqu'à 3 boutons) sans retour à la ligne ; `px-6` fixe | bouton burger `lg:hidden` (icône SVG inline, style Lucide) ; titre `truncate` ; actions en `flex-wrap`, ou repliées sous le titre en mobile ; `px-4 lg:px-6` |

La `flag-bar` (fixée en haut, `AppSidebar.vue` l. 47) reste en place : elle est déjà pleine largeur.

### 4.2 Composants partagés

| Composant | Problème | Correction visée |
|---|---|---|
| `AppTable.vue` | déjà `overflow-x-auto` | rien ; **migrer** les tableaux bruts vers lui, ou les envelopper de la même façon |
| `AppModal.vue` | pas de hauteur maximale ni de défilement interne → sur un petit écran le pied (boutons) sort de l'écran | `max-h-[calc(100dvh-2rem)] flex flex-col`, corps `overflow-y-auto` ; pied en `flex-wrap` |
| `AppPagination.vue` | `Préc.` + numéros + `Suiv.` sur une ligne de 400 px environ | numéros masqués sous `sm` (« Page 2 / 7 »), bloc en `flex-wrap` |
| `missions/WizardStepper.vue` | séparateurs `mx-4 max-w-[100px]`, déborde encore à 768 px | libellés seulement dès `md`, séparateurs `mx-2` |
| `AppTopBar.vue` (panneau notifications) | `w-[360px] max-w-[calc(100vw-2rem)]` | déjà correct |
| `AppToast.vue` | `w-[min(22rem,calc(100vw-2rem))]` | déjà correct |

### 4.3 Écrans — tableaux sans défilement horizontal (12)

Ils élargissent la page entière au lieu de défiler dans leur cadre :

- `views/admin/UserManagementView.vue`, `views/admin/BackupView.vue`
- `views/rapports/RapportMensuelView.vue` (3 tableaux)
- `views/paiements/PaiementStatutView.vue`
- `views/missions/MissionDetailView.vue` (versements de l'OM), `views/missions/MissionPdfView.vue`
- `views/taux/TauxEditView.vue`, `views/dashboard/DashboardView.vue`
- `components/preuves/EtatPreuves.vue`, `components/preuves/PreuvesOrdre.vue`

### 4.4 Écrans — grilles non adaptatives

Grilles à plusieurs colonnes **sans** variante mobile (`grid-cols-N` sans `sm:`/`lg:`) :

| Fichier | Grille |
|---|---|
| `views/admin/SettingsView.vue` | 5 × `grid-cols-2` (+ menu latéral interne `sticky top-20`) |
| `views/admin/UserManagementView.vue` | `grid-cols-4` (compteurs) |
| `views/admin/BackupView.vue` | `grid-cols-3` (compteurs) |
| `views/admin/UserCreateView.vue` | 2 × `grid-cols-2` |
| `views/admin/EmailConfigView.vue` | `grid-cols-2` |
| `views/audit/AuditDetailView.vue` | `grid-cols-3` (libellé / valeur) |
| `views/missions/MissionDetailView.vue` | 2 × `grid-cols-2` (fiche OM) |
| `views/missions/MissionPdfView.vue` | `grid-cols-2` (aperçu — acceptable, c'est un document) |
| `views/preuves/PreuveVerificationView.vue` | 2 × `grid-cols-2` |
| `views/agents/AgentDetailView.vue`, `PortailPreuveView.vue`, `QuickActions.vue` | `grid-cols-2` (acceptable en 2 colonnes courtes, à vérifier) |

Les compteurs en `grid-cols-2 lg:grid-cols-4` (tableau de bord, agents, paiements, preuves) sont
déjà adaptatifs.

### 4.5 Écrans — autres points

| Point | Fichiers | Correction visée |
|---|---|---|
| Actions de ligne **au survol seulement** (`opacity-0 group-hover:opacity-100`) : invisibles au doigt | `UserManagementView.vue` l. 297, `BackupView.vue` l. 169 | toujours visibles, masquées au repos seulement sur appareil à souris (`[@media(hover:hover)]:opacity-0`) |
| Modales « maison » (`fixed inset-0`) au lieu d'`AppModal` | `UserManagementView.vue`, `UserCreateView.vue` | migrer vers `AppModal` (hérite du correctif 4.2) |
| Champs de recherche `min-w-[240px]` | `MissionsIndexView.vue` l. 93, `EtatListView.vue` l. 129 | `w-full sm:min-w-[240px]` |
| Matrice des permissions (large par nature : profils × clés) | `RolesView.vue`, `UserPermissionsView.vue` | défilement horizontal **assumé** + première colonne collante (`sticky left-0`) |
| Barres de filtres en `flex` sans `flex-wrap` | listes (ordres, états, paiements, audit…) | `flex-wrap` ou grille `grid-cols-1 sm:grid-cols-2 lg:grid-cols-4` (modèle : `AgentListView.vue` l. 122) |
| Textes très petits : 134 × `text-[11px]`, 17 × `text-[10px]`, 4 × `text-[9px]` | toute l'app | relever le `9px`/`10px` à 11-12 px sur les contenus lus (hors badges) ; à traiter en finition |
| Zones tactiles : icônes d'action en `w-8 h-8` (32 px) | tableaux d'administration | 40 px minimum sous `lg` |

---

## 5. Plan d'intégration proposé (par lots)

Points d'arrêt : ceux de Tailwind, **sans les modifier** — `sm` 640 · `md` 768 · `lg` 1024 · `xl` 1280.
Règle : **`lg` est la frontière bureau/mobile du gabarit** (barre latérale fixe à partir de 1024 px).

| Lot | Contenu | Fichiers | Effet attendu |
|---|---|---|---|
| **0. Garde-fou** | Test Playwright « aucun débordement horizontal » sur les routes du menu, à 360 / 768 / 1280 px (API simulée, comme le parcours critique) + projet `Mobile Chrome` dans `playwright.config.ts` (déjà prévu en commentaire). Ajouté à la CI. | `frontend/e2e/responsive.spec.ts`, `playwright.config.ts` | empêche les régressions ; mesure l'avancement |
| **1. Gabarit** | Tiroir de navigation sous `lg` (état dans un composable `useSidebar`, fermé au changement de route, `Échap`, focus rendu au bouton) ; `lg:ml-64` ; marges `p-4 lg:p-6` ; barre du haut avec burger, titre tronqué, actions qui passent à la ligne. | `AppLayout`, `AppSidebar`, `AppTopBar` (+ test Vitest du tiroir) | tablette utilisable ; téléphone : contenu à pleine largeur |
| **2. Composants partagés** | `AppModal` (hauteur max, défilement), `AppPagination` (compacte), `WizardStepper`, migration des 2 modales maison vers `AppModal`. | `components/shared/*`, `components/missions/WizardStepper.vue` | toutes les fenêtres et paginations corrigées d'un coup |
| **3. Écrans métier** (par priorité) | 1) **circuit de signature** : `/etats`, fiche état (contrôleur / DAF / DG, susceptibles de signer depuis une tablette) ; 2) ordres : liste, fiche OM, retranscription ; 3) paiements : génération MTN/Moov, lots, régularisations ; 4) preuves : file et vérification ; 5) tableau de bord et rapports. Tableaux enveloppés (4.3), grilles adaptatives (4.4), filtres en `flex-wrap`. | `views/etats`, `views/missions`, `views/paiements`, `views/preuves`, `views/dashboard`, `views/rapports` | parcours quotidiens utilisables sur tablette et téléphone |
| **4. Administration** | Paramètres, utilisateurs, messagerie, sauvegardes, signatures, barème, audit ; matrice des permissions en défilement assumé. Écrans d'usage bureau : objectif « ne casse pas », pas « optimisé mobile ». | `views/admin`, `views/taux`, `views/audit`, `views/agents` | plus aucun débordement de page |
| **5. Finitions** | Tailles de texte minimales, zones tactiles 40 px, listes longues (ordres, états) en **cartes** sous `md` si le besoin est confirmé, revue sur les données de démonstration, recapture de la galerie. | transverse | confort de lecture et d'usage au doigt |

**Hors périmètre** : aucune règle métier, aucune route, aucune permission ni réponse d'API ne
change ; le menu garde les mêmes entrées et clés (verrou `src/__tests__/navigation.spec.ts`).
Le design system reste celui du §4 (vert ANaTT, Sora / DM Sans, `flag-bar`, `card-hover`,
icônes SVG inline). Le PDF de l'OM et les fichiers de paiement ne sont pas concernés.

### Critères d'acceptation (par écran)

1. Largeur du document ≤ largeur de l'écran à 360, 768, 1024 et 1280 px (seuls les tableaux et la
   matrice défilent **dans leur cadre**).
2. Navigation accessible à toutes les largeurs (tiroir sous 1024 px).
3. Aucune action réservée au survol ; boutons d'action atteignables au doigt.
4. Fenêtres modales entièrement visibles (pied compris) sur un écran de 360 × 640.
5. Suites existantes vertes : Vitest, type-check, lint, Playwright (parcours critique).

---

## 6. Avancement

| Lot | État | Détail |
|---|---|---|
| 0. Garde-fou | **Fait (21/12/2026)** | `frontend/e2e/responsive.spec.ts`, exécuté par le job CI Playwright existant (`--project=chromium`). Les largeurs sont fixées dans le test lui-même, plutôt que par un projet `Mobile Chrome` : la CI ne lance que le projet `chromium`, et le parcours critique (clics dans le menu) est écrit pour le bureau. Écrans encore en dette : liste `DETTE` du test. |
| 1. Gabarit | **Fait (21/12/2026)** | `composables/useSidebar.ts` ; `AppSidebar` en tiroir sous `lg` (voile, `Échap`, fermeture au changement d'écran, `inert` une fois fermé, focus donné au bouton « Fermer le menu » puis rendu au bouton menu) ; `AppTopBar` (bouton menu, titre tronqué, actions sur leur propre ligne sous `sm`, puce utilisateur dès `xl`) ; `AppLayout` (`lg:ml-64`, `p-4 sm:p-6`, barre tricolore déplacée ici : un enfant `fixed` d'un élément transformé se positionne par rapport à lui). Test Vitest : `src/__tests__/menu-responsive.spec.ts`. |
| 2. Composants partagés | **Fait (21/12/2026)** | `AppModal` : hauteur bornée à l'écran (`100dvh`, repli `100vh`), corps qui défile, en-tête et pied toujours visibles, pied en `flex-wrap`, `role="dialog"` nommé par son titre, fermeture à `Échap` (le clic sur le fond garde son comportement). `AppPagination` : « Préc. · 3 / 7 · Suiv. » sous `sm`, numéros dès `sm`, `aria-current`. `WizardStepper` : libellés dès `md`, rappel « Étape 2 / 3 — … » en dessous, « Complete » traduit en « Terminé ». Les 3 modales « maison » (`UserManagementView`, `UserCreateView`) gardent leur balisage — leurs tests s'y appuient — mais reçoivent la même hauteur bornée et le défilement. Test Vitest : `src/__tests__/composants-responsive.spec.ts`. |
| 3. Écrans métier | **Fait (21/12/2026)** | Mesuré sur l'**API réelle** (`docs/audit_responsive_donnees.cjs`, 31 écrans dont 7 fiches détail, à 360 / 768 / 1024 px). La mesure sur listes vides était trompeuse : le défaut principal n'élargissait pas la page, il **coupait** le contenu dans les cartes (`overflow-hidden`) — colonnes « Statut » et « Date paiement » des versements de la fiche OM, champs de génération MTN / Moov, filtres de la file des preuves. Corrections : 1) **cause commune** — 16 grilles en `sm:`/`lg:grid-cols-N` sans colonne de base prenaient la largeur de leur contenu le plus long (placeholder, nom de fichier) ; elles reçoivent `grid-cols-1` (colonne `minmax(0, 1fr)`) ; 2) `AppTable` : en-têtes sur une ligne, cellules resserrées sous `sm` ; références, montants, dates et téléphones sur une ligne (`whitespace-nowrap`) dans les listes d'ordres, de missions, d'états, de paiements et de preuves ; 3) 9 tableaux bruts dans un cadre qui défile (versements de la fiche OM, aperçu du PDF, synthèse des paiements, tableau de bord, rapport mensuel ×3, preuves de l'OM et de l'état, barème) ; 4) fiche OM (badges et actions passent à la ligne), journal de l'OM (détails JSON coupés au caractère), fiche état (onglets Avances / Reliquats sur toute la largeur, « Télécharger l'état général » en dessous, saisie du numéro qui passe à la ligne), filtres segmentés des preuves (défilent dans leur cadre), recherches des missions et des états (pleine largeur en mobile). Au passage, trois écrans du lot 4 profitent de la même cause commune (`AgentForm`, `AgentDetailView`, `SignaturesView`) et le tableau des sauvegardes (`BackupView`), relevé par le nouveau contrôle, défile dans son cadre. **Résultat** : 0 défaut sur 31 écrans × 3 largeurs (avant : 8 à 360 px). **Verrou** : `e2e/responsive.spec.ts` sert la fiche d'un OM amendé, son journal et un état signé avec des réponses relevées sur l'API réelle (`e2e/donnees-detail.ts`) et signale tout texte coupé ; rétablir l'ancienne fiche OM le fait échouer. |
| 4. Administration | **Fait (21/12/2026)** | Mesure sur l'API réelle étendue à l'administration et au personnel (`docs/audit_responsive_donnees.cjs` : 43 écrans). **Utilisateurs** : compteurs en 2 colonnes sous `lg`, filtres qui passent à la ligne (recherche, rôle et statut pleine largeur en mobile), tableau dans un cadre qui défile, actions de ligne **visibles au doigt** (masquées au repos seulement sur un appareil à souris : `[@media(hover:hover)]:opacity-0`, et visibles au clavier via `focus-within`), boutons d'action de 40 px sous `lg`. **Sauvegardes** : mêmes actions de ligne, compteurs en une colonne sous `sm`. **Paramètres** : le menu des sections devient un bandeau horizontal qui défile sous `lg`, les 5 grilles passent en une colonne sous `sm`. **Messagerie**, **création d'utilisateur** : grilles en une colonne sous `sm`. **Matrice des permissions** : défilement horizontal assumé, colonne « Permission » collante (`sticky left-0`) et nom des modules qui reste lisible. **Résultat** : liste `DETTE` vide ; 0 défaut sur 43 écrans × 360 / 768 / 1024 px. **Verrou** : `e2e/responsive.spec.ts` sert un compte dans la liste des utilisateurs et vérifie, sur un écran tactile, que ses actions sont visibles et mesurent au moins 40 px ; l'ancien écran le fait échouer (débordement, colonnes coupées, actions invisibles). L'écran *Détail d'audit* garde sa grille libellé / valeur en 3 colonnes (1/3 – 2/3), lisible à 360 px. |
| 5. Finitions | **Fait (21/12/2026)** | Mesuré sur l'API réelle en **écran tactile** (390 et 768 px, 43 écrans connectés, tiroir du menu, écrans publics et portail `/preuve` après identification). **Texte** : plancher de 11 px, la taille des badges de la charte (CLAUDE.md §4) ; 21 textes de 9 et 10 px relevés (sections et rôle du menu, compteur et heure des notifications, clés de permission, puces de droits, avatars du journal, badges « complémentaire », « Av. / Rel. » des missions). **Cibles tactiles** de 40 × 40 px sous `lg` (`min-h-10 lg:min-h-0`, ou `w-10 h-10 lg:w-8 lg:h-8` pour les boutons-icônes) : pagination, `AppButton` taille `sm`, filtres segmentés (missions, états, régularisations, preuves), onglets Avances / Reliquats, actions de ligne des agents, « Télécharger » des lots, « Document », « Ouvrir » / « Imprimer » d'une preuve, « Quitter » du portail, connexion (œil du mot de passe, désormais nommé pour les lecteurs d'écran, « Se souvenir », « Mot de passe oublié » — accent rétabli). Les cases de la **matrice des permissions** et des **droits par utilisateur** sont enveloppées d'un libellé de 40 px, et reçoivent un nom accessible (permission — profil). **Défaut trouvé en passant** : dans la création d'utilisateur, trois `col-span-2` sans préfixe (carte « Lecteur », champs « Fonction » et « Fiche agent ») créaient une colonne implicite dans une grille à une colonne : en mobile, les cartes de rôle se **superposaient** (colonne de 0 px) et le formulaire se partageait en 59 / 203 px — dont une part introduite au lot 4 ; corrigé en `sm:col-span-2`. Les dates d'une période ne se coupent plus en leur milieu (fiche OM, récapitulatif de retranscription, aperçu PDF). **Cartes sous `md`** : besoin **non confirmé** — sur données réelles, les listes défilent dans leur cadre, la référence en première colonne, sans contenu coupé ; pas de second rendu à maintenir. **Galerie** : recapturée (49 écrans) en bureau **et** sur téléphone tactile (`docs/ecrans/mobile/`, pages `docs/NN_*.html` en deux vues) ; deux pages montraient jusque-là l'écran d'erreur 500 (« Nouvel utilisateur », « Matrice des permissions ») — la capture refuse désormais un écran servi en erreur. **Verrou** : `e2e/responsive.spec.ts` signale à présent un texte sous 11 px, une cible sous 40 px (sous 1024 px) et une grille aux colonnes inégales (colonne implicite) ; rétablir l'ancienne pagination ou l'ancienne création d'utilisateur le fait échouer. |

**Mesures après le lot 1** (même méthode, listes vides) :

| Largeur | Contenu utile | Écrans qui débordent |
|---|---|---|
| 360 px | 360 px (au lieu de 104) | **2** (au lieu de 30) : `/admin/utilisateurs` (tableau sans défilement), `/admin/parametres` (grilles `grid-cols-2`) |
| 768 px | 768 px (au lieu de 512) | **0** (au lieu de 4) |
| 1024 px | 768 px (menu fixe) | 0 |
| 1280 px | 1024 px | 0 (bureau inchangé) |

Les fiches détail et les tableaux remplis restent à vérifier avec données (lot 3).

---

## 7. Rejouer la mesure

```bash
cd frontend && npm ci && npm run dev
```

```bash
cd docs && node audit_responsive.cjs /tmp/audit-responsive
```

Le script écrit `mesures.json` (une ligne par écran × largeur : `docW`, `mainW`, éléments fautifs)
et les captures à 360 px dans le dossier indiqué (par défaut `docs/ecrans/responsive/`).

**Sur données réelles** (lot 3) — prérequis dans l'en-tête du script (base seedée,
`DemoCircuitSeeder`, `scripts/recette/rejeu-scenario.cjs`, API sur 8000, SPA sur 5173) :

```bash
CAPTURES=/tmp/responsive node docs/audit_responsive_donnees.cjs 360,768,1024
```

Code de sortie 1 s'il reste un écran qui déborde, coupe son contenu ou porte une grille à colonne implicite ; captures des écrans en défaut
dans `CAPTURES`. L'API limitant à 60 requêtes par minute, un écran servi en erreur est rejoué après une pause.
